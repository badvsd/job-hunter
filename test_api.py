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
