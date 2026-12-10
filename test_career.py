"""Offline regression checks; all state belongs to a temporary directory."""
import asyncio
import os
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import AsyncMock, patch

_TEMP = tempfile.TemporaryDirectory(prefix="jonathan-test-")
os.environ["DATA_DIR"] = _TEMP.name

from shared_engine.career import career_plan, extract_languages, interview_guide
from shared_engine.resume_service import improve_resume
from shared_engine.engine import build_resume_variant, verify_resume_facts
from variant_a_personal.bot_personal import PersonalDB


class CareerTests(unittest.TestCase):
    def test_new_profile_does_not_inherit_python_from_old_schema(self):
        import sqlite3
        db = Path(_TEMP.name) / "legacy.db"
        with closing(sqlite3.connect(db)) as conn:
            conn.execute("CREATE TABLE profile (user_id INTEGER PRIMARY KEY, resume_text TEXT DEFAULT '', search_query TEXT DEFAULT 'Python разработчик', city TEXT DEFAULT 'Москва', min_salary INTEGER DEFAULT 0, tone TEXT DEFAULT 'natural', tg_channels TEXT DEFAULT '', autopilot INTEGER DEFAULT 0)")
            conn.execute("INSERT INTO profile (user_id) VALUES (4354)")
            conn.execute("INSERT INTO profile (user_id, search_query) VALUES (4355, 'Бухгалтер')")
            conn.commit()
        profiles = PersonalDB(db)
        self.assertEqual(profiles.get_profile(4354)["search_query"], "")
        self.assertEqual(profiles.get_profile(4355)["search_query"], "Бухгалтер")
        self.assertEqual(profiles.get_profile(4356)["search_query"], "")

    def test_languages_are_explicit_and_negation_is_preserved(self):
        langs = extract_languages("Учитель. Русский — родной. Английский B2. Немецкий не знаю.")
        self.assertEqual({x["code"] for x in langs}, {"ru", "en"})
        self.assertEqual(next(x for x in langs if x["code"] == "en")["level"], "B2")
        self.assertEqual(extract_languages("Java, Python, English company"), [])

    def test_country_and_language_routes_and_diaspora_are_separate(self):
        plan = career_plan("Бухгалтер. Русский — родной. Немецкий B1.", "abroad", ["de"])
        self.assertIn("StepStone", [x["name"] for x in plan["sources"]])
        self.assertIn("freelancermap", [x["name"] for x in plan["sources"]])
        self.assertTrue(plan["communities"])
        self.assertTrue(all(x["verification"] == "search_link" for x in plan["communities"]))
        self.assertFalse(any(x["name"] == "HH.ru" for x in plan["sources"]))

    def test_domestic_does_not_silently_expand_geography(self):
        plan = career_plan("Юрист. Русский — родной. Английский C1.", "russia", [])
        self.assertTrue(all("ru" in x["countries"] for x in plan["sources"]))
        self.assertTrue(plan["international_offer"])
        self.assertEqual(career_plan("Юрист. Русский — родной.", "russia", [], False)["alternatives"], [])

    def test_transferable_options_cite_actual_evidence(self):
        plan = career_plan("Учитель. Подготовка учебных материалов, обучение взрослых.", "russia", [])
        self.assertTrue(plan["alternatives"])
        for option in plan["alternatives"]:
            self.assertIn(option["evidence"], plan["resume_evidence"])
            self.assertEqual(option["status"], "hypothesis")
        self.assertEqual(career_plan("Опыт не указан.", "russia", [])["alternatives"], [])

    def test_interview_guide_has_boundaries_and_no_guarantee(self):
        guide = interview_guide("Учитель", "обучение клиентов")
        self.assertTrue(guide["questions"])
        self.assertTrue(guide["boundaries"])


class ResumeTests(unittest.IsolatedAsyncioTestCase):
    async def test_local_variants_do_not_invent_development_experience(self):
        base = "Учитель математики. 3 года преподавания в школе. Проверка заданий."
        for focus in ("ats", "numbers", "stack", "team", "product"):
            built = await build_resume_variant(base, focus=focus, use_llm=False)
            self.assertIn(base, built["content"])
            self.assertNotIn("продакшен", built["content"])
            self.assertNotIn("Инженер-практик", built["content"])

    def test_vacancy_does_not_authorize_inventing_skills(self):
        report = verify_resume_facts("Учитель, 3 года опыта", "Учитель: Kubernetes, Rust, Docker", "Нужны Kubernetes, Rust, Docker")
        self.assertFalse(report["ok"])
        self.assertTrue(report["requires_review"])

    async def test_translation_requires_explicit_consent(self):
        with patch("shared_engine.resume_service.llm.ask", new_callable=AsyncMock) as ask:
            with self.assertRaises(ValueError):
                await improve_resume("Учитель математики, 3 года опыта.", operation="translate", target_language="en")
            ask.assert_not_called()

    async def test_offline_translation_never_claims_success(self):
        with patch("shared_engine.resume_service.llm.ask", new_callable=AsyncMock, return_value=None):
            result = await improve_resume("Учитель математики, 3 года опыта.", operation="translate", target_language="en", consent=True)
        self.assertFalse(result["generated"])
        self.assertEqual(result["resume"], "")
        self.assertEqual(result["status"], "provider_unavailable")

    async def test_adaptation_with_invented_number_is_blocked(self):
        raw = "=== РЕЗЮМЕ ===\nУчитель, 99 лет опыта.\n=== ЧТО ИЗМЕНИЛ ===\nТекст.\n=== ЧТО УТОЧНИТЬ ===\nДаты."
        with patch("shared_engine.resume_service.llm.ask", new_callable=AsyncMock, return_value=raw):
            result = await improve_resume("Учитель математики, 3 года опыта в школе.", vacancy_text="Учитель математики", operation="adapt", consent=True)
        self.assertFalse(result["generated"])
        self.assertEqual(result["status"], "review_failed")


if __name__ == "__main__":
    unittest.main()
