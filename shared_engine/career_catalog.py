"""Curated search destinations, not a claim of live ingestion or account eligibility."""
from urllib.parse import quote

# country: name, working languages, ordinary boards, freelance boards, local channels
COUNTRIES = {
    "ru": ("Россия", ("ru",), (("HH.ru", "hh.ru/search/vacancy?text={q}"), ("Работа России", "trudvsem.ru/vacancy/search?_title={q}"), ("Авито Работа", "www.avito.ru/rossiya/vakansii?q={q}"), ("SuperJob", "www.superjob.ru/vacancy/search/?keywords={q}")), (("FL.ru", "www.fl.ru/projects/?kind=1&search={q}"), ("Kwork", "kwork.ru/projects"), ("YouDo", "youdo.com/tasks-all")), ("Telegram", "VK")),
    "gb": ("Великобритания", ("en",), (("Reed", "www.reed.co.uk/jobs/{q}-jobs"), ("Totaljobs", "www.totaljobs.com/jobs/{q}"), ("CV-Library", "www.cv-library.co.uk/search-jobs?keywords={q}")), (("PeoplePerHour", "www.peopleperhour.com/freelance-jobs?keyword={q}"),), ("Facebook", "WhatsApp")),
    "de": ("Германия", ("de", "en"), (("StepStone", "www.stepstone.de/jobs/{q}"), ("Bundesagentur", "www.arbeitsagentur.de/jobsuche/suche?was={q}"), ("XING", "www.xing.com/jobs/search?keywords={q}")), (("freelancermap", "www.freelancermap.de/projektboerse.html"), ("Malt", "www.malt.de")), ("Facebook", "Telegram", "WhatsApp")),
    "fr": ("Франция", ("fr",), (("France Travail", "candidat.francetravail.fr/offres/recherche?motsCles={q}"), ("Indeed France", "fr.indeed.com/jobs?q={q}")), (("Malt France", "www.malt.fr"),), ("Facebook", "WhatsApp")),
    "es": ("Испания", ("es",), (("InfoJobs", "www.infojobs.net/jobsearch/search-results/list.xhtml?keyword={q}"), ("Indeed España", "es.indeed.com/jobs?q={q}")), (("Workana", "www.workana.com/jobs?query={q}"), ("Malt España", "www.malt.es")), ("Facebook", "WhatsApp", "Telegram")),
    "pt": ("Португалия", ("pt",), (("Net-Empregos", "www.net-empregos.com"), ("Indeed Portugal", "pt.indeed.com/jobs?q={q}")), (("Workana", "www.workana.com/jobs?query={q}"),), ("Facebook", "WhatsApp")),
    "br": ("Бразилия", ("pt",), (("Indeed Brasil", "br.indeed.com/jobs?q={q}"),), (("99Freelas", "www.99freelas.com.br/projects?q={q}"), ("Workana", "www.workana.com/jobs?query={q}")), ("WhatsApp", "Facebook")),
    "us": ("США", ("en",), (("Indeed", "www.indeed.com/jobs?q={q}"), ("ZipRecruiter", "www.ziprecruiter.com/jobs-search?search={q}"), ("USAJOBS", "www.usajobs.gov/Search/Results?k={q}")), (), ("Facebook", "LinkedIn", "Discord")),
    "ca": ("Канада", ("en", "fr"), (("Job Bank", "www.jobbank.gc.ca/jobsearch/jobsearch?searchstring={q}"), ("Indeed Canada", "ca.indeed.com/jobs?q={q}")), (), ("Facebook", "WhatsApp")),
    "il": ("Израиль", ("he", "ru", "en"), (("AllJobs", "www.alljobs.co.il"), ("Drushim", "www.drushim.co.il")), (), ("Facebook", "Telegram", "WhatsApp")),
    "ge": ("Грузия", ("ka", "ru", "en"), (("HR.ge", "www.hr.ge"), ("Jobs.ge", "jobs.ge")), (), ("Telegram", "Facebook")),
    "am": ("Армения", ("hy", "ru", "en"), (("Staff.am", "staff.am/en/jobs"), ("Job.am", "job.am/en/jobs")), (), ("Telegram", "Facebook")),
    "rs": ("Сербия", ("sr", "en", "ru"), (("Infostud", "poslovi.infostud.com/oglasi-za-posao"), ("HelloWorld", "www.helloworld.rs/oglasi-za-posao/")), (), ("Telegram", "Facebook")),
    "ae": ("ОАЭ", ("en", "ar"), (("Bayt", "www.bayt.com/en/uae/jobs/{q}-jobs/"), ("GulfTalent", "www.gulftalent.com/uae/jobs"), ("Naukrigulf", "www.naukrigulf.com/jobs-in-uae")), (), ("LinkedIn", "WhatsApp", "Telegram")),
    "kz": ("Казахстан", ("kk", "ru"), (("HH.kz", "hh.kz/search/vacancy?text={q}"), ("Enbek", "www.enbek.kz/ru/vac/prof")), (), ("Telegram", "WhatsApp")),
    "tr": ("Турция", ("tr", "en"), (("Kariyer.net", "www.kariyer.net/is-ilanlari"), ("Eleman.net", "www.eleman.net/is-ilanlari")), (("Bionluk", "bionluk.com"),), ("Facebook", "Telegram", "WhatsApp")),
    "pl": ("Польша", ("pl", "en"), (("Pracuj", "www.pracuj.pl/praca/{q};kw"), ("Just Join IT", "justjoin.it")), (("Useme", "useme.com/en/jobs/"),), ("Facebook", "Telegram")),
    "in": ("Индия", ("en", "hi"), (("Naukri", "www.naukri.com/{q}-jobs"), ("Indeed India", "in.indeed.com/jobs?q={q}")), (), ("LinkedIn", "Telegram", "WhatsApp")),
    "cn": ("Китай", ("zh",), (("BOSS直聘", "www.zhipin.com"), ("51job", "www.51job.com"), ("Zhaopin", "www.zhaopin.com")), (("ZBJ", "www.zbj.com"),), ("WeChat",)),
    "jp": ("Япония", ("ja", "en"), (("Daijob", "www.daijob.com/en"), ("GaijinPot", "jobs.gaijinpot.com")), (("CrowdWorks", "crowdworks.jp"),), ("LINE", "LinkedIn", "Facebook")),
}

GLOBAL_BOARDS = (
    ("LinkedIn", "www.linkedin.com/jobs/search/?keywords={q}", "employment"),
    ("We Work Remotely", "weworkremotely.com/remote-jobs/search?term={q}", "employment"),
    ("RemoteOK", "remoteok.com/remote-{q}-jobs", "employment"),
    ("Remotive", "remotive.com/remote-jobs/search?search={q}", "employment"),
    ("Himalayas", "himalayas.app/jobs?query={q}", "employment"),
    ("Upwork", "www.upwork.com/nx/search/jobs/?q={q}", "freelance"),
    ("Freelancer", "www.freelancer.com/jobs/?keyword={q}", "freelance"),
    ("Fiverr", "www.fiverr.com", "freelance_profile"),
    ("Contra", "contra.com/opportunities", "freelance"),
    ("Guru", "www.guru.com/d/jobs/q/{q}/", "freelance"),
    ("Toptal", "www.toptal.com/talent/apply", "screened_network"),
)


def source(name, path, query, countries, languages, kind):
    return {
        "name": name, "url": "https://" + path.format(q=quote(query, safe="")),
        "countries": list(countries), "languages": list(languages), "kind": kind,
        "access": "search_link", "verification": "curated_unverified",
        "note": "Ссылка поиска или входная страница. Найм, регистрация и доступность из вашей страны требуют проверки.",
    }


SERVICES = (
    {"id": "international", "name": "Международный поиск", "includes": ["Подбор местных площадок", "Сверка требований языка и права на работу"], "status": "preview", "paid": True},
    {"id": "translation", "name": "Перевод и подготовка резюме", "includes": ["Перевод выбранным ИИ", "Редактура и проверка кандидатом"], "status": "available_with_configured_ai", "paid": True},
    {"id": "registration", "name": "Сопровождение регистрации", "includes": ["Чек-лист профиля", "Черновики ответов", "Пошаговые подсказки"], "status": "assisted_only", "paid": True},
    {"id": "local_bot", "name": "Личный помощник по локальным каналам", "includes": ["Страна и выбранные источники", "Публичные Telegram-ленты", "Настройки уведомлений"], "status": "configuration_preview", "paid": True},
)
