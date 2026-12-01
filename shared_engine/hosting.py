"""Architecture fit, not a benchmark or a verified quotation."""
_HOSTS = (
    ("Railway", "railway.com", "PaaS", "Подключить Volume к /data", "Удобен для текущего проекта; проверить платный always-on и память Chromium"),
    ("Timeweb Cloud", "timeweb.cloud", "VPS / Apps", "Диск VPS или отдельное хранилище Apps", "Уточнить доступность внешних job API и постоянного диска Apps"),
    ("Hetzner Cloud", "www.hetzner.com/cloud", "VPS", "Диск VM и резервные копии", "Подходит для Docker; проверить возможность регистрации и оплаты"),
    ("Amvera", "amvera.ru", "PaaS", "Постоянное хранилище по тарифу", "Проверить команды запуска, лимит RAM и путь монтирования"),
    ("Selectel", "selectel.ru", "VPS / Cloud", "Диск VM", "Больше контроля; администрирование и резервные копии на владельце"),
    ("Render", "render.com", "PaaS", "Persistent Disk на подходящем тарифе", "Для polling нужен платный сервис без сна"),
    ("Fly.io", "fly.io", "VM / Docker", "Fly Volume", "Отключить auto-stop для polling; одна реплика SQLite"),
    ("DigitalOcean", "www.digitalocean.com", "VPS / App Platform", "Диск Droplet; App Platform проверять отдельно", "Для текущего SQLite проще Droplet"),
    ("Vultr", "www.vultr.com", "VPS", "Диск VM", "Docker на VM; проверить регион, бэкапы, оплату"),
    ("OVHcloud", "www.ovhcloud.com", "VPS", "Диск VM", "Удобен для always-on; требуется администрирование"),
    ("Scaleway", "www.scaleway.com", "Cloud VM", "Block Storage", "VM удобнее serverless для Chromium и polling"),
    ("Linode / Akamai", "www.linode.com", "VPS", "Диск VM / Block Storage", "Предсказуемый always-on; настройка ОС и TLS вручную"),
    ("Yandex Cloud", "yandex.cloud", "Cloud VM", "Постоянный диск VM", "Compute VM для бота; serverless требует отдельной архитектуры"),
    ("VK Cloud", "cloud.vk.com", "Cloud VM", "Диск VM", "Проверить стоимость VM, IP, трафика и диска вместе"),
    ("Beget", "beget.com", "VPS", "Диск VPS", "Нужен VPS с root; обычный shared-хостинг не подходит"),
    ("REG.RU", "www.reg.ru", "VPS", "Диск VPS", "Выбирать VPS; проверить реальный объём RAM"),
    ("FirstVDS", "firstvds.ru", "VPS", "Диск VPS", "Бюджетный always-on; самостоятельно обновлять ОС"),
    ("VDSina", "vdsina.ru", "VPS", "Диск VPS", "Проверить регион и задержку до внешних API"),
    ("AWS Lightsail", "aws.amazon.com/lightsail", "VPS", "Диск instance / snapshots", "Упростить расходы через фиксированный bundle"),
    ("Google Compute Engine", "cloud.google.com/compute", "Cloud VM", "Persistent Disk", "Гибкая VM; контролировать бюджет, IP и исходящий трафик"),
)


def hosting_options():
    return {
        "basis": "Предварительное ранжирование по пригодности архитектуре, без замеров надёжности и актуальных коммерческих предложений.",
        "requirements": ["Одна always-on реплика для polling", "Постоянный /data + резервные копии SQLite", "Docker и Chromium при использовании автопилота", "Память подбирать нагрузочным тестом; начать проверку с 2 ГБ", "HTTPS, секреты в переменных окружения, отключённый гостевой режим"],
        "items": [{"rank": i + 1, "name": name, "url": "https://" + domain, "deployment": kind,
                   "storage": disk, "note": note, "price": None, "price_status": "Проверить калькулятор выбранного региона и тарифа"}
                  for i, (name, domain, kind, disk, note) in enumerate(_HOSTS)],
    }
