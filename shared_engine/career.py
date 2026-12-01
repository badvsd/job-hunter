"""Explainable opt-in career exploration. Suggestions are hypotheses, not aptitude tests."""
import re
from urllib.parse import quote

from .career_catalog import COUNTRIES, GLOBAL_BOARDS, SERVICES, source

LANGUAGES = {
    "ru": "русский|russian", "en": "английский|english", "de": "немецкий|german|deutsch",
    "fr": "французский|french|français", "es": "испанский|spanish|español",
    "pt": "португальский|portuguese|português", "zh": "китайский|chinese|mandarin",
    "ja": "японский|japanese", "tr": "турецкий|turkish", "pl": "польский|polish",
    "he": "иврит|hebrew", "ar": "арабский|arabic", "hi": "хинди|hindi",
}
_LEVEL = re.compile(r"\b([ABC][12])\b|родной|native|fluent|свободн\w*|базов\w*|intermediate|advanced|beginner", re.I)


def extract_languages(resume):
    found = []
    for segment in re.split(r"[\n.;,]", resume):
        if re.search(r"не (?:знаю|владею)|не изучал|do not speak|no knowledge", segment, re.I):
            continue
        for code, names in LANGUAGES.items():
            match = re.search(r"\b(?:" + names + r")\b", segment, re.I)
            level = _LEVEL.search(segment)
            # Bare company names and programming-language lists are not language evidence.
            if match and (level or re.search(r"язык|languages?\s*:", segment, re.I)):
                item = {"code": code, "level": level.group(0).upper() if level else "не указан", "evidence": segment.strip()}
                if code not in {x["code"] for x in found}:
                    found.append(item)
    return found


_TRANSFERS = (
    (r"обучени[ея]|преподавани[ея]|учебных материалов", "Методист / специалист по обучению", "Подготовьте небольшой учебный модуль и проверьте интерес к разработке программ."),
    (r"договор\w*|претензи\w*|правов\w*", "Договорной менеджер / специалист по compliance", "Сверьте местное право, требования к лицензии и навыки управления договорами."),
    (r"отч[её]тност\w*|бюджетирован\w*|финансов\w* анализ\w*", "Операционный / финансовый аналитик", "Проверьте требования к таблицам, аналитике и учёту в выбранной стране."),
    (r"работ[аы] с клиент\w*|переговор\w*|поддержк\w* клиент\w*", "Customer support / сопровождение клиентов", "Проверьте рабочий язык, продукт и желаемый формат общения."),
    (r"логистик\w*|складск\w*|поставк\w*", "Координатор закупок / операций", "Сравните реальные задачи, требования к документам и системам учёта."),
    (r"редактирован\w*|копирайтинг|написани[ея] текст\w*", "Редактор / технический писатель", "Соберите образец инструкции и уточните требования к предметной области."),
)


def transferable_options(resume):
    options = []
    for pattern, title, next_step in _TRANSFERS:
        evidence = re.search(pattern, resume, re.I)
        if evidence:
            options.append({"title": title, "evidence": evidence.group(0), "status": "hypothesis", "next_step": next_step,
                            "basis": "Локальное сопоставление навыков; не научная оценка индивидуальных способностей."})
    return options[:3]


def community_links(country, role):
    name, _, _, _, messengers = COUNTRIES[country]
    query = f"русскоязычные работа {name} {role}".strip()
    q = quote(query, safe="")
    entries = [
        ("Facebook: поиск групп", "https://www.facebook.com/search/groups/?q=" + q),
        ("X: объявления", "https://x.com/search?q=" + q + "&f=live"),
        ("Reddit: поиск постов", "https://www.reddit.com/search/?q=" + q + "&sort=new"),
        ("Discord: поиск серверов", "https://disboard.org/search?keyword=" + quote(role or "работа", safe="")),
    ]
    entries += [(f"{app}: найти публичные источники", "https://www.google.com/search?q=" + quote(f'{app} {query}', safe="")) for app in messengers]
    return [{"name": title, "url": url, "country": country, "verification": "search_link", "kind": "discovery"} for title, url in entries]


def career_plan(resume, region="russia", countries=None, alternatives_enabled=True, role=""):
    if region not in ("russia", "abroad"):
        raise ValueError("Выберите Россия или вне России")
    selected = list(dict.fromkeys(countries or []))
    if any(c not in COUNTRIES or (region == "abroad" and c == "ru") for c in selected):
        raise ValueError("Неизвестная или неподходящая страна")
    languages = extract_languages(resume)
    codes = {x["code"] for x in languages}
    query = role.strip()
    targets = ["ru"] if region == "russia" else selected
    sources = []
    for country in targets:
        _, langs, boards, freelance, _ = COUNTRIES[country]
        for kind, group in (("employment", boards), ("freelance", freelance)):
            sources += [source(name, path, query, (country,), langs, kind) for name, path in group]
    # Offer global routes only after explicit selection of the international branch.
    if region == "abroad" and codes - {"ru"}:
        sources += [source(name, path, query, ("global",), ("en",), kind) for name, path, kind in GLOBAL_BOARDS]
    options = transferable_options(resume) if alternatives_enabled and resume.strip() else []
    return {
        "region": region, "countries": targets, "languages": languages,
        "sources": sources, "communities": [link for c in targets for link in community_links(c, query)],
        "alternatives": options, "resume_evidence": [x["evidence"] for x in options],
        "international_offer": bool(codes - {"ru"}), "needs_country": region == "abroad" and not selected,
        "notice": "Язык, уровень, доступность сервиса, оплата, виза и право на работу проверяются отдельно. Ссылки не равны найденным вакансиям.",
        "services": [dict(x) for x in SERVICES],
        "more_methods": ["Карьерные страницы работодателей и уведомления", "Рекомендации бывших коллег с их согласия", "Профильные ассоциации и ярмарки вакансий", "Стажировки, возвращение в профессию, программы переобучения", "Государственные службы занятости страны", "Портфолио и собственное предложение услуги", "Частичная занятость и проектная работа", "Повторный контакт через 5–7 рабочих дней"],
    }


def interview_guide(role="", vacancy=""):
    return {
        "role": role or "Выбранная профессия", "vacancy_context": vacancy[:2000],
        "preparation": ["Выделите 3–5 требований вакансии и подберите реальные примеры", "Подготовьте рассказ о себе на 60–90 секунд: задачи → действия → подтверждённый результат", "Отрепетируйте по схеме STAR: ситуация, задача, действия, результат", "Запишите приемлемые условия и вопросы работодателю"],
        "questions": ["Расскажите о задаче, близкой к этой роли. Что вы сделали лично?", "Как вы действовали, когда не хватало времени или информации?", "Какой рабочий конфликт удалось разрешить?", "Как проверяете качество результата?", "Какие условия помогут вам выполнять эту работу?"],
        "scorecard": {"1": "Пока нет конкретного примера", "2": "Пример есть, личный вклад неясен", "3": "Понятны действия и результат", "4": "Есть доказательства результата и выводы"},
        "self_presentation": "Я решал(а) [задачу]. Мой вклад — [действия]. Результат — [реальный факт]. В вашей роли это полезно для [требование].",
        "boundaries": [
            "Предпочту обсудить профессиональные задачи. Как этот личный вопрос связан с работой?",
            "Готов(а) выполнить тестовое на согласованный объём. Давайте уточним срок и критерии; большой рабочий проект предлагаю оплатить.",
            "Мои ожидания — [сумма] с учётом [объём ответственности]. Какой бюджет у позиции?",
            "Уточните график, оплату переработок, условия договора и испытательного срока.",
            "Мне нужно время изучить предложение. Вернусь с решением [дата].",
        ],
        "self_help": ["Перед встречей сделайте короткую паузу, проверьте связь и положите рядом заметки", "Можно попросить повторить вопрос и взять время на ответ", "После встречи запишите факты отдельно от тревожных предположений и выберите один следующий шаг"],
        "notice": "Тренировка и самопомощь; не диагноз и не гарантия найма. Правила интервью и трудовое право зависят от страны.",
    }
