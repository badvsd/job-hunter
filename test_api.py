"""API tests using temporary databases, synthetic resumes and no external services."""
import asyncio
import os
import tempfile
import time
import unittest
from unittest.mock import AsyncMock, patch

_DATA = tempfile.TemporaryDirectory(prefix="jonathan-api-")
os.environ["DATA_DIR"] = _DATA.name
os.environ["MINIAPP_DEV_FALLBACK"] = "1"

import httpx
from webapp.server import app
from shared_engine import Vacancy
from shared_engine.miniapp import make_session, verify_session


class APITests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")

    async def asyncTearDown(self):
        await self.client.aclose()

    async def test_empty_profile_stays_empty(self):
        state = (await self.client.get("/api/state?user_id=930001")).json()
        self.assertEqual(state["personal"]["resume_text"], "")
        self.assertEqual(state["personal"]["search_query"], "")
        self.assertEqual((await self.client.post("/api/search", json={"user_id":930001})).status_code, 400)

    async def test_single_source_search_can_return_one_hundred_vacancies(self):
        for source, function in (("hh", "search_hh"), ("tg", "search_telegram_channels"), ("tv", "search_trudvsem")):
            with self.subTest(source=source):
                async def results(*args, **kwargs):
                    return [Vacancy(id=str(i), platform=source, title=f"Бухгалтер {i}",
                                    company="Тест", salary="", description="Тест", url=f"https://example.test/{i}")
                            for i in range(kwargs["limit"])]

                with patch(f"webapp.server.{function}", new_callable=AsyncMock, side_effect=results) as search:
                    response = await self.client.post("/api/search", json={"user_id":930010,"query":"Бухгалтер","source":source})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["count"], 100)
                self.assertEqual(len(response.json()["items"]), 100)
                self.assertEqual(search.call_args.kwargs["limit"], 100)

    async def test_multi_source_search_keeps_results_for_multiple_pages(self):
        items = [Vacancy(id=str(i), platform="Тест", title=f"Учитель {i}",
                         company="Тест", salary="", description="Тест", url=f"https://example.test/{i}")
                 for i in range(205)]
        with patch("webapp.server.search_all_platforms", new_callable=AsyncMock, return_value=items):
            response = await self.client.post("/api/search", json={"user_id":930011,"query":"Учитель"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 205)
        self.assertEqual(len(response.json()["items"]), 205)

    async def test_search_still_requires_auth_and_checks_quota(self):
        with patch.dict(os.environ, {"MINIAPP_DEV_FALLBACK":"0","PERSONAL_BOT_TOKEN":"123456:TEST_ONLY"}):
            with patch("webapp.server.search_hh", new_callable=AsyncMock) as search:
                response = await self.client.post("/api/search", json={"query":"Учитель","source":"hh"})
                self.assertEqual(response.status_code, 401)
                search.assert_not_called()
        with patch("webapp.server.saas_db.check_and_consume_quota", return_value=(False, "Лимит")) as quota:
            with patch("webapp.server.search_hh", new_callable=AsyncMock) as search:
                response = await self.client.post("/api/search", json={"user_id":930012,"mode":"saas","query":"Учитель","source":"hh"})
                self.assertTrue(response.json()["quota_exceeded"])
                quota.assert_called_once_with(930012, "search")
                search.assert_not_called()

    async def test_country_routing_and_saved_preferences(self):
        response = await self.client.post("/api/career/plan", json={"user_id":930002,"resume_text":"Учитель. Английский B2.","region":"abroad","countries":["gb"],"role":"teacher"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("Reed", [s["name"] for s in response.json()["sources"]])
        state = (await self.client.get("/api/state?user_id=930002")).json()
        self.assertIn('"gb"', state["personal"]["career_preferences"])
        bad = await self.client.post("/api/career/plan", json={"countries":["invented"]})
        self.assertEqual(bad.status_code, 400)

    async def test_ai_consent_and_offline_result(self):
        payload = {"resume_text":"Учитель математики. 3 года преподавания в школе.","user_id":930003,"operation":"translate","target_language":"en"}
        self.assertEqual((await self.client.post("/api/resume/improve",json=payload)).status_code, 400)
        with patch("shared_engine.resume_service.llm.ask", new_callable=AsyncMock, return_value=None):
            result = await self.client.post("/api/resume/improve",json={**payload,"consent":True})
        self.assertEqual(result.json()["status"], "provider_unavailable")

    async def test_import_pdf_and_invalid_file(self):
        import pymupdf
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72,72), "Accountant with 3 years of experience. English B2.")
        data = doc.tobytes()
        doc.close()
        response = await self.client.post("/api/resume/import",content=data)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Accountant", response.json()["text"])
        self.assertFalse(response.json()["saved"])
        self.assertEqual((await self.client.post("/api/resume/import",content=b"not a pdf")).status_code, 400)

    async def test_session_auth_for_new_endpoints(self):
        with patch.dict(os.environ, {"MINIAPP_DEV_FALLBACK":"0","PERSONAL_BOT_TOKEN":"123456:TEST_ONLY"}):
            self.assertEqual((await self.client.post("/api/career/plan",json={"user_id":930004})).status_code,401)
            token=make_session(930004,int(time.time()))
            valid=await self.client.post("/api/career/plan",json={"user_id":930004},headers={"X-Session":token})
            self.assertEqual(valid.status_code,200)
            self.assertFalse(verify_session(930005,token))

    async def test_interview_hosting_and_public_pages(self):
        for url in ("/","/openapi.json","/api/health","/api/career/catalog","/api/hosting/top"):
            self.assertEqual((await self.client.get(url)).status_code,200)
        self.assertEqual(len((await self.client.get("/api/hosting/top")).json()["items"]),20)
        result=await self.client.post("/api/interview/guide",json={"role":"teacher"})
        self.assertTrue(result.json()["boundaries"])


if __name__ == "__main__":
    unittest.main()
