"""Optional career commands for either Telegram bot; no Telegram traffic on import."""
import html

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from .career import career_plan, interview_guide
from .resume_service import TARGET_LANGUAGES, improve_resume


def create_career_bot(get_profile, consume_ai=None):
    router = Router(name="career-assistant")

    @router.message(Command("career"))
    async def career(message: Message, command: CommandObject):
        profile = get_profile(message.from_user.id)
        country = (command.args or "ru").strip().lower()
        try:
            plan = career_plan(profile.get("resume_text") or "", "russia" if country == "ru" else "abroad",
                               [] if country == "ru" else [country], role=profile.get("search_query") or "")
        except ValueError:
            await message.answer("Укажите код страны: /career de, gb, fr, us, ca, il, ge, am, rs, ae, kz, tr, pl, in, cn, jp, es, pt, br или ru.")
            return
        lines = ["<b>Площадки для вашего направления</b>", html.escape(plan["notice"])]
        lines += [f'<a href="{html.escape(s["url"], quote=True)}">{html.escape(s["name"])}</a>' for s in plan["sources"][:14]]
        lines += [f'Возможное направление: {html.escape(s["title"])}. Основание: «{html.escape(s["evidence"])}».' for s in plan["alternatives"]]
        lines.append("Группы диаспор и отключение смежных направлений доступны в Mini App → Резюме. /interview — подготовка; /improve — редактура; /translate en — перевод.")
        await message.answer("\n\n".join(lines)[:3900], disable_web_page_preview=True)

    @router.message(Command("interview"))
    async def interview(message: Message):
        guide = interview_guide(get_profile(message.from_user.id).get("search_query") or "")
        text = "Подготовка:\n" + "\n".join(guide["preparation"]) + "\n\nСамопрезентация:\n" + guide["self_presentation"]
        text += "\n\nЛичные границы:\n" + "\n".join(guide["boundaries"]) + "\n\n" + guide["notice"]
        await message.answer(html.escape(text))

    @router.message(Command("improve", "translate"))
    async def request_edit(message: Message, command: CommandObject):
        operation = "translate" if command.command == "translate" else "improve"
        language = (command.args or "en").strip().lower() if operation == "translate" else "ru"
        if language not in TARGET_LANGUAGES:
            await message.answer("Языки: " + ", ".join(TARGET_LANGUAGES))
            return
        await message.answer("Резюме будет передано настроенным провайдерам ИИ. Контакты скрываются; другие личные сведения удалите из резюме заранее. Исходник сохранится. Разрешаете?",
                             reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Разрешаю подготовить черновик", callback_data=f"career-edit:{operation}:{language}")]]))

    @router.callback_query(F.data.startswith("career-edit:"))
    async def edit(call: CallbackQuery):
        _, operation, language = call.data.split(":")
        profile = get_profile(call.from_user.id)
        if len((profile.get("resume_text") or "").strip()) < 25:
            await call.answer("Сначала загрузите резюме через /resume", show_alert=True)
            return
        if consume_ai:
            allowed, reason = consume_ai(call.from_user.id, "ai")
            if not allowed:
                await call.answer(reason[:180], show_alert=True)
                return
        await call.answer("Готовлю черновик")
        try:
            result = await improve_resume(profile["resume_text"], operation=operation, target_language=language, consent=True)
            text = result["notice"] + "\n\n" + (result.get("resume") or "")
            for offset in range(0, len(text), 3500):
                await call.message.answer(html.escape(text[offset:offset + 3500]))
        except ValueError as exc:
            await call.message.answer(html.escape(str(exc)))

    return router
