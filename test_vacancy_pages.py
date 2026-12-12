"""Browser regression checks with synthetic vacancies and no external requests."""
import unittest
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parent


class VacancyPagesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch(headless=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()

    def setUp(self):
        self.context = self.browser.new_context(viewport={"width":390,"height":844})
        self.page = self.context.new_page()
        self.page.set_default_timeout(2500)
        self.errors = []
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.searches = []
        self.checks = []
        self.items = [
            {"id":str(i),"title":f"Бухгалтер {i}","company":f"Компания {i}",
             "platform":"Тест","url":f"https://example.test/vacancy/{i}",
             "description":f"Описание вакансии {i}","trust_score":90}
            for i in range(1, 206)
        ]
        self.search_error = None
        self.quota_exceeded = False
        self.pending_search = None
        self.hold_search = False
        self.page.route("**/*", self.route)
        self.page.goto("http://jonathan.test/#deck")
        expect(self.page.locator("#profQuery")).to_have_value("")

    def tearDown(self):
        self.context.close()
        self.assertEqual(self.errors, [])

    def route(self, route):
        path = urlsplit(route.request.url).path
        if path == "/":
            route.fulfill(path=str(ROOT / "webapp/static/index.html"), content_type="text/html")
        elif path.endswith(".js"):
            route.fulfill(body="", content_type="application/javascript")
        elif path == "/api/auth/telegram":
            route.fulfill(json={"ok":True,"auth":{"user_id":10001},"state":self.state()})
        elif path == "/api/state":
            route.fulfill(json=self.state())
        elif path == "/api/search":
            self.searches.append(route.request.post_data_json)
            if self.hold_search:
                self.pending_search = route
            else:
                self.finish_search(route)
        elif path == "/api/scam-check":
            self.checks.append(route.request.post_data_json)
            route.fulfill(json={"ok":True,"report":{"score":90,"flags":[],"links":[]}})
        else:
            route.fulfill(json={"ok":True,"networks":[],"items":[]})

    def state(self):
        return {"ok":True,"personal":{"search_query":"","resume_text":""},
                "saas":{"user":{},"plan_info":{},"plans":{}}}

    def finish_search(self, route):
        if self.quota_exceeded:
            route.fulfill(json={"ok":False,"error":"Дневной лимит исчерпан"})
        elif self.search_error:
            route.fulfill(status=400, json={"detail":self.search_error})
        else:
            route.fulfill(json={"ok":True,"items":self.items,"count":len(self.items)})

    def search(self):
        self.page.locator("#qInput").fill("Бухгалтер")
        with self.page.expect_response("**/api/search"):
            self.page.locator("#qGo").click()

    def assert_page(self, first, last, count):
        expect(self.page.locator("#deck .vac")).to_have_count(count)
        expect(self.page.locator("#deck .vac-title").first).to_have_text(f"Бухгалтер {first}")
        expect(self.page.locator("#deck .vac-title").last).to_have_text(f"Бухгалтер {last}")

    def test_profession_hint_is_neutral(self):
        expect(self.page.locator("#profQuery")).to_have_attribute("placeholder", "Укажите профессию")
        expect(self.page.locator("#qInput")).to_have_value("")

    def test_sizes_boundaries_and_card_actions(self):
        self.search()
        self.assert_page(1, 20, 20)
        expect(self.page.locator("#deckPrev")).to_be_disabled()
        for size in (50, 100, 1):
            self.page.get_by_label("Вакансий на странице").select_option(str(size))
            self.assert_page(1, size, size)
        self.page.get_by_label("Вакансий на странице").select_option("100")
        self.page.locator("#deckNext").click()
        self.assert_page(101, 200, 100)
        expect(self.page.locator("#deckCount")).to_contain_text("101–200 из 205")
        self.page.locator("#deck .vac").nth(1).get_by_role("button", name="Проверить", exact=True).click()
        self.assertIn("Бухгалтер 102", self.checks[-1]["target"])
        self.page.get_by_role("button", name="Вакансии", exact=True).click()
        self.page.locator("#deckNextBottom").click()
        self.assert_page(201, 205, 5)
        expect(self.page.locator("#deckNext")).to_be_disabled()
        expect(self.page.locator("#deckNextBottom")).to_be_disabled()
        self.page.locator("#deckPrevBottom").click()
        self.assert_page(101, 200, 100)
        self.page.get_by_label("Вакансий на странице").select_option("20")
        self.assert_page(1, 20, 20)
        self.assertEqual(len(self.searches), 1, "Paging must not consume more searches")
        ids = self.page.locator("[id]").evaluate_all("els => els.map(el => el.id)")
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))

    def test_new_search_resets_page_and_short_or_empty_results(self):
        self.search()
        self.page.get_by_label("Вакансий на странице").select_option("100")
        self.page.locator("#deckNext").click()
        self.items = self.items[:3]
        self.search()
        self.assert_page(1, 3, 3)
        expect(self.page.locator("#deckPrev")).to_be_disabled()
        expect(self.page.locator("#deckNext")).to_be_disabled()
        self.items = []
        self.search()
        expect(self.page.locator("#deck .vac")).to_have_count(0)
        expect(self.page.locator("#deckCount")).to_have_text("ничего не найдено")
        expect(self.page.locator("#deckNext")).to_be_disabled()
        expect(self.page.locator("#deckBatchBar")).to_be_hidden()

    def test_loading_and_errors_cannot_restore_old_cards(self):
        self.search()
        self.hold_search = True
        self.page.locator("#qGo").click()
        expect(self.page.locator("#deckPrev")).to_be_disabled()
        expect(self.page.locator("#deckNext")).to_be_disabled()
        expect(self.page.get_by_label("Вакансий на странице")).to_be_disabled()
        expect(self.page.locator("#qGo")).to_be_disabled()
        self.page.locator("#qInput").press("Enter")
        self.assertEqual(len(self.searches), 2)
        self.assertIsNotNone(self.pending_search)
        self.search_error = "Тестовая ошибка поиска"
        self.finish_search(self.pending_search)
        expect(self.page.locator("#deck")).to_contain_text(self.search_error)
        expect(self.page.get_by_label("Вакансий на странице")).to_be_enabled()
        expect(self.page.locator("#qGo")).to_be_enabled()
        self.page.get_by_label("Вакансий на странице").select_option("100")
        expect(self.page.locator("#deck .vac")).to_have_count(0)
        expect(self.page.locator("#deckNext")).to_be_disabled()

    def test_quota_error_clears_old_results(self):
        self.search()
        self.quota_exceeded = True
        self.search()
        expect(self.page.locator("#deck")).to_contain_text("Дневной лимит исчерпан")
        self.page.get_by_label("Вакансий на странице").select_option("100")
        expect(self.page.locator("#deck .vac")).to_have_count(0)
        expect(self.page.locator("#deckNext")).to_be_disabled()
        expect(self.page.locator("#deckNavBottom")).to_be_hidden()
        expect(self.page.locator("#deckBatchBar")).to_be_hidden()

    def test_page_size_is_saved_and_invalid_preference_uses_default(self):
        self.page.get_by_label("Вакансий на странице").select_option("100")
        self.page.reload()
        expect(self.page.get_by_label("Вакансий на странице")).to_have_value("100")
        self.search()
        self.assert_page(1, 100, 100)
        self.page.evaluate("localStorage.setItem('gull-page-size', '1000')")
        self.page.reload()
        expect(self.page.get_by_label("Вакансий на странице")).to_have_value("20")
        self.search()
        self.assert_page(1, 20, 20)

    def test_desktop_dark_theme_keeps_all_page_controls_usable(self):
        self.page.set_viewport_size({"width":1280,"height":900})
        self.page.get_by_role("button", name="Сменить тему").click()
        self.search()
        self.page.get_by_label("Вакансий на странице").select_option("100")
        self.assert_page(1, 100, 100)
        self.page.locator("#deckNextBottom").click()
        self.assert_page(101, 200, 100)
        expect(self.page.locator("#deckPrev")).to_be_enabled()
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))

    def test_hung_search_releases_controls_after_timeout(self):
        self.page.clock.install()
        self.hold_search = True
        self.page.locator("#qInput").fill("Бухгалтер")
        self.page.evaluate("document.querySelector('#qGo').click()")
        expect(self.page.locator("#qGo")).to_be_disabled()
        expect(self.page.get_by_label("Вакансий на странице")).to_be_disabled()
        self.assertEqual(len(self.searches), 1)
        self.page.clock.fast_forward(60001)
        self.page.clock.resume()
        expect(self.page.locator("#qGo")).to_be_enabled()
        expect(self.page.get_by_label("Вакансий на странице")).to_be_enabled()
        expect(self.page.locator("#deck")).to_contain_text("слишком много времени")
        expect(self.page.locator("#deck .vac")).to_have_count(0)
        expect(self.page.locator("#deckNavBottom")).to_be_hidden()
        expect(self.page.locator("#deckBatchBar")).to_be_hidden()
        expect(self.page.locator("#deckNext")).to_be_disabled()
        self.hold_search = False
        self.search()
        self.assert_page(1, 20, 20)
        self.assertEqual(len(self.searches), 2)
        if self.pending_search:
            self.pending_search.abort()


if __name__ == "__main__":
    unittest.main()
