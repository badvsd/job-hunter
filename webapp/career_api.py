"""Career routes shared by the website and Telegram Mini App."""
import json
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from shared_engine.career import career_plan, interview_guide
from shared_engine.career_catalog import COUNTRIES, SERVICES
from shared_engine.engine import extract_text_from_pdf_bytes, llm
from shared_engine.hosting import hosting_options
from shared_engine.resume_service import improve_resume


class CareerRequest(BaseModel):
    user_id: int = Field(default=10001, gt=0)
    mode: Literal["personal", "saas"] = "personal"
    resume_text: str = Field(default="", max_length=40000)
    role: str = Field(default="", max_length=160)
    region: Literal["russia", "abroad"] = "russia"
    countries: list[str] = Field(default_factory=list, max_length=20)
    alternatives_enabled: bool = True


class ImproveRequest(BaseModel):
    user_id: int = Field(default=10001, gt=0)
    mode: Literal["personal", "saas"] = "personal"
    resume_text: str = Field(default="", max_length=40000)
    vacancy_text: str = Field(default="", max_length=16000)
    operation: Literal["improve", "adapt", "translate", "audit"] = "improve"
    target_language: str = Field(default="ru", max_length=5)
    consent: bool = False


class InterviewRequest(BaseModel):
    user_id: int = Field(default=10001, gt=0)
    role: str = Field(default="", max_length=160)
    vacancy_text: str = Field(default="", max_length=16000)


def create_career_router(personal_db, saas_db, ensure_user):
    router = APIRouter()

    @router.get("/api/career/catalog")
    async def catalog():
        return {"countries": [{"code": code, "name": value[0]} for code, value in COUNTRIES.items()], "services": SERVICES}

    @router.get("/api/ai/status")
    async def ai_status(request: Request, user_id: int = 10001):
        ensure_user(request, user_id)
        return {"configured_routes": [{"name": x["name"], "model": x["model"]} for x in llm.upstreams], "live_verified": False}

    @router.post("/api/career/plan")
    async def plan(req: CareerRequest, request: Request):
        ensure_user(request, req.user_id)
        profile = personal_db.get_profile(req.user_id)
        resume = req.resume_text or profile.get("resume_text") or ""
        try:
            result = career_plan(resume, req.region, req.countries, req.alternatives_enabled, req.role or profile.get("search_query") or "")
        except ValueError as exc:
            raise HTTPException(400, detail=str(exc)) from exc
        personal_db.update_field(req.user_id, "career_preferences", json.dumps({
            "region": req.region, "countries": req.countries, "alternatives_enabled": req.alternatives_enabled,
        }, ensure_ascii=False))
        return {"ok": True, **result}

    @router.post("/api/resume/improve")
    async def improve(req: ImproveRequest, request: Request):
        ensure_user(request, req.user_id)
        resume = req.resume_text or personal_db.get_profile(req.user_id).get("resume_text") or ""
        if not req.consent or len(resume.strip()) < 25:
            raise HTTPException(400, detail="Загрузите резюме и подтвердите передачу текста ИИ")
        if req.mode == "saas":
            ok, message = saas_db.check_and_consume_quota(req.user_id, "ai")
            if not ok:
                raise HTTPException(429, detail=message)
        try:
            return {"ok": True, **await improve_resume(resume, req.vacancy_text, req.operation, req.target_language, req.consent)}
        except ValueError as exc:
            raise HTTPException(400, detail=str(exc)) from exc

    @router.post("/api/resume/import")
    async def import_pdf(request: Request, user_id: int = 10001):
        ensure_user(request, user_id)
        content = bytearray()
        async for chunk in request.stream():
            if len(content) + len(chunk) > 4 * 1024 * 1024:
                raise HTTPException(413, detail="PDF должен быть меньше 4 МБ")
            content.extend(chunk)
        if not content.startswith(b"%PDF-"):
            raise HTTPException(400, detail="Нужен PDF-файл")
        text = extract_text_from_pdf_bytes(bytes(content))
        if len(text.strip()) < 25:
            raise HTTPException(422, detail="В PDF нет доступного текста. Для скана нужен OCR; вставьте текст вручную.")
        if len(text) > 40000:
            raise HTTPException(413, detail="Слишком длинное резюме")
        return {"ok": True, "text": text, "saved": False}

    @router.post("/api/interview/guide")
    async def interview(req: InterviewRequest, request: Request):
        ensure_user(request, req.user_id)
        return {"ok": True, **interview_guide(req.role, req.vacancy_text)}

    @router.get("/api/hosting/top")
    async def hosting():
        return hosting_options()

    return router
