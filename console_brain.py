"""
Rule-based «мозг» ChatGR 0.9.5 — пакет A: советчик (advice, экзамен, конфликт).
Без нейросетей. Не трогает XP/игры напрямую.
"""
from __future__ import annotations

import random
import re
from typing import Any

# --- сущности сессии (обновляются снаружи) ---
EMPTY_ENTITIES: dict[str, Any] = {
    "mood": None,
    "mentioned_game": None,
    "mentioned_tank": None,
    "mentioned_topic_label": None,
    "last_user_snippet": None,
    "boredom": False,
    "favorite_color": None,   # любимый цвет
    "platform": None,         # пк / телефон / ps / xbox…
    "school_subject": None,   # математика, русский…
    "city": None,             # город
    "weather": None,          # дождь / солнечно…
}

entities: dict[str, Any] = dict(EMPTY_ENTITIES)

COLORS = (
    "красный", "синий", "зелёный", "зеленый", "жёлтый", "желтый", "чёрный", "черный",
    "белый", "розовый", "фиолетовый", "оранжевый", "серый", "голубой", "бирюзовый",
)
PLATFORMS = {
    "пк": "ПК", "комп": "ПК", "компьютер": "ПК", "pc": "ПК", "windows": "ПК",
    "телефон": "телефон", "андроид": "Android", "android": "Android", "ios": "iOS",
    "айфон": "iOS", "playstation": "PlayStation", "пс5": "PlayStation", "пс4": "PlayStation",
    "ps5": "PlayStation", "ps4": "PlayStation", "xbox": "Xbox", "switch": "Switch",
    "свитч": "Switch", "нинтendo": "Switch",
}
SCHOOL_SUBJECTS = (
    "математика", "матан", "алгебра", "геометрия", "русский", "литература",
    "английский", "история", "физика", "химия", "биология", "информатика",
    "география", "обществознание", "физкультура", "обж",
)
WEATHER_WORDS = {
    "дождь": "дождь", "дождливо": "дождь", "снег": "снег", "снежно": "снег",
    "солнце": "солнечно", "солнечно": "солнечно", "жара": "жарко", "жарко": "жарко",
    "холодно": "холодно", "мороз": "холодно", "ветер": "ветрено", "облачно": "облачно",
    "пасмурно": "пасмурно",
}

RECENT_DIALOG: list[dict[str, str]] = []  # {role, text, topic?}
RECENT_MAX = 8

# Не повторять тот же вопрос цепочки подряд
_last_chain_q: dict[str, str] = {}
# Короткие «да/ок» подряд → предложить сменить тему
short_reply_streak: int = 0
SHORT_STREAK_LIMIT = 3

# Идеи тем для умного fallback
SUGGEST_TOPICS = (
    "космос", "игра", "майнкрафт", "школа", "код", "музыка",
    "фильм", "животные", "еда", "футбол", "технологии",
)

# Цепочки уточняющих вопросов по теме (для «продолжи») — 0.9.0 расширено
TOPIC_CHAINS: dict[str, list[str]] = {
    "космос": [
        "Какая планета тебе интереснее — Марс, Юпитер или Земля?",
        "А про чёрные дыры или про МКС рассказать?",
        "Хочешь факт про Луну или про ракеты?",
        "Верю в инопланетян или пока скептик?",
    ],
    "игра": [
        "Это одиночная игра или онлайн с друзьями?",
        "Жанр какой — шутер, RPG, стратегия, песочница?",
        "Есть игра, в которую заходишь каждый день?",
        "ПК, консоль или телефон — где чаще?",
    ],
    "майнкрафт": [
        "Ты больше в выживании или в креативе?",
        "Строишь базы, исследуешь или PvP?",
        "Играешь на сервере или в одиночке?",
        "Моды / датапаки пользуешь?",
    ],
    "школа": [
        "Какой предмет самый лёгкий, а какой бесит?",
        "Друзья в классе есть, с кем тусить?",
        "Домашка сейчас жмёт или отдых?",
        "Каникулы уже близко или далеко?",
    ],
    "код": [
        "Пишешь на Python или смотришь в сторону других языков?",
        "Делаешь бота, игру или что-то своё?",
        "Застрял на ошибке или просто болтаем про код?",
        "Учишься по роликам, книгам или пробуешь сам?",
    ],
    "война": [
        "Тебя больше техника, люди или даты/сражения?",
        "Вторая мировая или другие войны?",
        "Документалки смотришь или книги?",
    ],
    "танк": [
        "Реальные танки или из игр (War Thunder, WoT)?",
        "Есть любимая модель — Т-34, Тигр, Шерман?",
        "Броня, орудие или скорость — что важнее?",
    ],
    "фильм": [
        "Что смотрел недавно — и зашло?",
        "Больше блокбастеры или что-то спокойное?",
        "Кинотеатр или дома на диване?",
    ],
    "сериалы": [
        "Сейчас на чём залип — жанр какой?",
        "Сезон один смотришь или пересматриваешь старое?",
        "Нетфликс / ютуб / другое?",
    ],
    "музыка": [
        "Кого слушаешь на повторе?",
        "Живые концерты любишь или наушники дома?",
        "Сам играешь на чём-нибудь?",
    ],
    "еда": [
        "Сладкое, острое или сытное?",
        "Готовишь сам или заказываешь?",
        "Есть блюдо «как у бабушки»?",
    ],
    "животные": [
        "Кот, собака или кто-то ещё?",
        "Дома есть питомец?",
        "Дикие животные или домашние — что интереснее?",
    ],
    "футбол": [
        "За какую команду болеешь?",
        "Сам играешь или только смотришь?",
        "Лига чемпионов или свой двор?",
    ],
    "технологии": [
        "Телефоны, ПК или гаджеты-игрушки?",
        "Ждёшь какой-то новый девайс?",
        "Android или iPhone — святое?",
    ],
    "компьютер": [
        "Собирал ПК сам или готовый?",
        "Игры, учёба или монтаж — на что тянет?",
        "Видеокарта мечты какая?",
    ],
    "ютуб": [
        "Кого смотришь чаще всего?",
        "Геймплей, скетчи или обучение?",
        "Сам думал вести канал?",
    ],
    "мемы": [
        "Какой мем сейчас в голове?",
        "Старые мемы или свежие?",
        "Telegram / TikTok / YouTube — откуда мемы?",
    ],
    "путешествия": [
        "Куда бы рванул, если можно куда угодно?",
        "Горы, море или город?",
        "Уже куда-то ездил — запомнилось?",
    ],
    "природа": [
        "Лес, море или горы ближе?",
        "Любишь гулять или больше из окна?",
        "Погода сейчас помогает или мешает?",
    ],
    "погода": [
        "У вас сейчас тепло или куртка нужна?",
        "Любишь дождь или бесишься?",
        "Зима / лето — что твоё?",
    ],
    "друзья": [
        "Сколько близких друзей — много или мало, но верных?",
        "Онлайн-друзья или только офлайн?",
        "Часто видитесь?",
    ],
    "семья": [
        "Братья/сёстры есть?",
        "Дома шумно или спокойно?",
        "Кто больше всего поддерживает?",
    ],
    "сон": [
        "Во сколько обычно ложишься?",
        "Высыпаешься в будни?",
        "Сны запоминаешь?",
    ],
    "наука": [
        "Физика, биология или космос-наука?",
        "Опыты любишь или теорию?",
        "Есть научный канал, который смотришь?",
    ],
    "история": [
        "Какая эпоха цепляет?",
        "Люди, войны или изобретения?",
        "Динозавры считаются? (шутка, но можно)",
    ],
    "рисование": [
        "Цифра или бумага?",
        "Аниме-стиль, реализм или своё?",
        "Рисуешь для себя или на заказ/школу?",
    ],
    "книга": [
        "Что читаешь сейчас?",
        "Фантастика, детективы или нон-фикшн?",
        "Бумажная книга или электронка?",
    ],
    "спорт": [
        "Сам занимаешься или только смотришь?",
        "Командный спорт или соло?",
        "Есть цель — форма, результат, кайф?",
    ],
    "машины": [
        "Есть мечта-тачка?",
        "Электро или бензин?",
        "Игры про тачки или реальный мир?",
    ],
    "хобби": [
        "Главное хобби сейчас какое?",
        "Давно этим занимаешься?",
        "Хочешь новое хобби попробовать?",
    ],
    "выходные": [
        "Планы на выходные есть?",
        "Дома или на улицу?",
        "С друзьями или в соло-режиме?",
    ],
}

MODE_CONTINUE_PREFIX: dict[str, list[str]] = {
    "обычный": [
        "Ок, копнём глубже.",
        "Продолжаем нить разговора.",
    ],
    "весёлый": [
        "УРА, продолжаем!!!",
        "Огонь, давай ещё слой!!!",
    ],
    "мемный": [
        "Ну ок, лови continuation.",
        "Vibe accepted. Дальше:",
    ],
    "сарказм": [
        "Ладно, раз уж настаиваешь.",
        "Ох, подробности. Держи.",
    ],
}

MODE_STYLE_WRAP: dict[str, tuple[str, str]] = {
    # (prefix chance text, suffix chance text) — optional flair
    "весёлый": ("", " 🔥"),
    "мемный": ("", " 💀"),
    "сарказм": ("", ""),
    "обычный": ("", ""),
}


def push_dialog(role: str, text: str, topic: str | None = None) -> None:
    RECENT_DIALOG.append({"role": role, "text": (text or "")[:200], "topic": topic or ""})
    if len(RECENT_DIALOG) > RECENT_MAX:
        del RECENT_DIALOG[: len(RECENT_DIALOG) - RECENT_MAX]


def recent_user_texts(n: int = 6) -> list[str]:
    return [d["text"] for d in RECENT_DIALOG if d.get("role") == "user"][-n:]


def reset_session_memory() -> None:
    """Сброс памяти сессии (сущности + recent). Профиль JSON не трогает."""
    global short_reply_streak
    RECENT_DIALOG.clear()
    entities.clear()
    entities.update(EMPTY_ENTITIES)
    _last_chain_q.clear()
    short_reply_streak = 0


def is_memory_command(user_input: str) -> bool:
    return user_input in (
        "память", "что ты помнишь", "что помнишь", "покажи память",
        "что ты запомнил", "что запомнил", "моя память", "entities",
    )


def is_forget_command(user_input: str) -> bool:
    return user_input in (
        "забудь контекст", "забудь память", "сброс контекста", "сброс памяти",
        "очистить память", "очисти память", "забудь всё что я сказал",
        "forget context", "reset memory",
    )


def is_advice_command(user_input: str) -> bool:
    """«что посоветуешь» / совет по теме."""
    text = (user_input or "").lower().strip()
    if text in (
        "что посоветуешь", "посоветуй", "совет", "что посоветовать",
        "что выбрать", "не знаю что делать", "подскажи", "дай совет",
        "advice",
    ):
        return True
    if any(p in text for p in ("что посоветуешь", "посоветуй что", "дай совет", "что посоветовать")):
        return True
    return False


# Советы по темам (rule-based)
TOPIC_ADVICE: dict[str, list[str]] = {
    "космос": [
        "Совет: начни с простого — Луна и Марс, потом чёрные дыры. Не пытайся «выучить весь космос» за раз.",
        "Если интересно: посмотри фото с James Webb или карту Солнечной системы — визуал запоминается лучше текста.",
    ],
    "игра": [
        "Совет: если застрял — смени жанр на вечер. Иногда «лёгкая» игра спасает лучше, чем ещё один сложный рейд.",
        "Не гонись только за мету: выбери то, от чего реально кайфуешь 20+ минут.",
    ],
    "майнкрафт": [
        "Совет: поставь одну маленькую цель (дом 5×5, ферма) — так мир не превращается в хаос.",
        "Если скучно в соло — лёгкий сервер или кооператив с другом часто возвращает интерес.",
    ],
    "школа": [
        "Совет: разбей домашку на 2–3 куска с паузами. Мозг любит короткие победы.",
        "Сложный предмет — сначала 15 минут «самое противное», потом награда (игра/музыка).",
    ],
    "код": [
        "Совет: ошибка — это карта. Читай traceback снизу вверх; часто баг в 1–2 строках, которые ты только что трогал.",
        "Не переписывай всё: минимальный пример, где баг повторяется — и чини его.",
    ],
    "музыка": [
        "Совет: собери плейлист «настроение сейчас» на 5 треков — быстрее, чем искать «идеальную» песню.",
        "Если выгорание — смени жанр на день, не удаляй любимое.",
    ],
    "фильм": [
        "Совет: если не знаешь что смотреть — 90–110 минут, не сериал на 3 сезона. Легче начать.",
        "Комедия после тяжёлого дня часто работает лучше «шедевра на 3 часа».",
    ],
    "сериалы": [
        "Совет: один сезон за раз, не пять вкладок. Иначе сюжет плывёт.",
        "Если залип — поставь лимит «2 серии» и выйди на прогулку. Сериал никуда не денется.",
    ],
    "сон": [
        "Совет: за час до сна убери яркий экран или хотя бы приглуши. Сон важнее «ещё одного ролика».",
        "Ложись в примерно одно время — даже в выходные, если можешь.",
    ],
    "спорт": [
        "Совет: 20 минут движения лучше, чем идеальный план, который не начнёшь.",
        "Не сравнивай себя с блогерами — сравни с собой вчера.",
    ],
    "друзья": [
        "Совет: лучше одно честное «как ты?» чем десять мемов без смысла. Но мемы тоже ок, если так принято.",
        "Если поссорились — пауза, потом «я не про то, чтобы победить, а чтобы понять».",
    ],
    "еда": [
        "Совет: если лень готовить — простое + белок (яйца, творог, бутер с нормальной начинкой) лучше, чем только сладкое.",
        "Вода. Скучно, но работает.",
    ],
    "погода": [
        "Совет: под {weather} одежда решает больше, чем настроение. Слойность — твой друг.",
        "В {city} при {weather} иногда лучше тёплый чай и тема полегче, чем геройствовать на улице.",
    ],
    "путешествия": [
        "Совет: список «3 must» на поездку лучше, чем 30 пунктов. Остальное — бонус.",
        "Если далеко не уехать — мини-прогулка в новом районе уже «маленькое путешествие».",
    ],
    "технологии": [
        "Совет: не обновляй всё сразу. Одно устройство / одно приложение — проще откатить.",
        "Бэкап перед важным обновлением — скучно, но спасает нервы.",
    ],
}

DEFAULT_ADVICE = [
    "Совет общий: выбери одно маленькое действие на 10 минут — тема, игра или отдых. Потом решим дальше.",
    "Если не знаешь с чего начать — «космос», «игра», «музыка» или «викторина». Я подстроюсь.",
    "Совет: скажи, что давит (школа, код, скука) — дам более точный tip. Или «память» — посмотрю, что уже знаю о тебе.",
]


def give_advice(
    last_topic: str | None,
    topic_names: dict,
    character: str = "обычный",
) -> str:
    """Совет по last_topic + entities (город/погода/игра)."""
    topic = last_topic
    lines = ["── Совет ──", ""]

    if topic and topic in TOPIC_ADVICE:
        tip = random.choice(TOPIC_ADVICE[topic])
        # шаблоны city/weather
        tip = tip.replace("{weather}", str(entities.get("weather") or "такой погоде"))
        tip = tip.replace("{city}", str(entities.get("city") or "твоём городе"))
        label = topic_names.get(topic, topic)
        lines.append(f"Раз мы про «{label}»:")
        lines.append(tip)
    else:
        lines.append(random.choice(DEFAULT_ADVICE))

    # персональные штрихи из entities
    extras = []
    if entities.get("mentioned_game"):
        extras.append(f"Игра, которую ты называл: {entities['mentioned_game']} — можно углубиться в неё.")
    if entities.get("school_subject"):
        extras.append(f"Предмет «{entities['school_subject']}»: 15 минут фокуса, потом перерыв.")
    if entities.get("weather") and entities.get("city"):
        extras.append(
            f"У вас в {entities['city']} сейчас {entities['weather']} — "
            f"учти это, если планируешь выходить."
        )
    elif entities.get("weather"):
        extras.append(f"Погода: {entities['weather']}. Одежда и планы — под это.")
    if entities.get("platform"):
        extras.append(f"Платформа {entities['platform']}: могу говорить в этом контексте.")

    if extras:
        lines.append("")
        lines.append("С учётом того, что помню:")
        for e in extras[:3]:
            lines.append(f"  • {e}")

    if character == "весёлый":
        lines.append("")
        lines.append("Ты справишься — я верю! 💪")
    elif character == "сарказм":
        lines.append("")
        lines.append("Не благодари. Просто попробуй один пункт.")
    elif character == "мемный":
        lines.append("")
        lines.append("Короче: сделал — красава. Не сделал — тоже жизнь.")

    lines.append("")
    lines.append("Ещё: «продолжи» по теме, «память», или просто напиши новую тему.")
    return "\n".join(lines)


def format_memory_text(
    name: str | None,
    last_topic: str | None,
    topic_names: dict,
    profile: dict | None = None,
    character: str = "обычный",
) -> str:
    """Текст команды «что ты помнишь» / «память»."""
    profile = profile or {}
    lines = ["── Что я помню (сессия) ──", ""]
    if name:
        lines.append(f"Имя: {name}")
    else:
        lines.append("Имя: — (напиши «меня зовут …»)")
    lines.append(f"Режим: {character}")
    if last_topic:
        lines.append(f"Последняя тема: {topic_names.get(last_topic, last_topic)}")
    else:
        lines.append("Последняя тема: —")

    lines.append("")
    lines.append("Сущности из разговора:")
    labels = (
        ("mood", "Настроение"),
        ("boredom", "Скука"),
        ("mentioned_game", "Игра"),
        ("mentioned_tank", "Танк"),
        ("favorite_color", "Цвет"),
        ("platform", "Платформа"),
        ("school_subject", "Предмет (школа)"),
        ("city", "Город"),
        ("weather", "Погода"),
        ("mentioned_topic_label", "Метка темы"),
        ("last_user_snippet", "Последняя фраза"),
    )
    any_ent = False
    for key, title in labels:
        val = entities.get(key)
        if key == "boredom":
            if val:
                lines.append(f"  • {title}: да")
                any_ent = True
            continue
        if val:
            lines.append(f"  • {title}: {val}")
            any_ent = True
    if not any_ent:
        lines.append("  (пока пусто — расскажи про игру, цвет, город…)")

    lines.append("")
    lines.append("Из анкеты (профиль):")
    soft = (
        ("favorite_game", "Любимая игра"),
        ("hobby", "Хобби"),
        ("favorite_color", "Цвет в профиле"),
        ("game_platform", "Платформа в профиле"),
        ("age", "Возраст"),
    )
    any_prof = False
    for key, title in soft:
        val = profile.get(key)
        if val:
            lines.append(f"  • {title}: {val}")
            any_prof = True
    if not any_prof:
        lines.append("  (пусто — «анкета»)")

    users = recent_user_texts(5)
    lines.append("")
    lines.append(f"Последние реплики ({len(RECENT_DIALOG)} в буфере):")
    if users:
        for u in users:
            lines.append(f"  · {u[:70]}")
    else:
        lines.append("  (пока нет)")

    lines.append("")
    lines.append("«забудь контекст» — сбросить память сессии (профиль не трогает).")
    return "\n".join(lines)


def extract_entities(user_input: str, words: list[str], profile: dict | None = None) -> dict[str, Any]:
    """Достаёт простые сущности из фразы (rule-based). Сохраняет старые, если новых нет."""
    text = (user_input or "").lower()
    profile = profile or {}
    out = dict(entities)

    out["last_user_snippet"] = text[:80]

    # скука
    if any(x in text for x in ("скучно", "скука", "нечего делать", "уныло", "тоска")):
        out["boredom"] = True
    elif any(x in text for x in ("не скучно", "уже не скучно", "весело")):
        out["boredom"] = False

    # настроение
    for m in ("ужасно", "плохо", "грустно", "нормально", "норм", "хорошо", "отлично", "супер"):
        if m in words or m in text:
            out["mood"] = m
            break

    # игра
    m = re.search(
        r"(?:играю в|люблю игру|любимая игра|обожаю(?:\s+игру)?)\s+([a-zа-яё0-9_\-]{2,30})",
        text,
    )
    if m:
        out["mentioned_game"] = m.group(1).strip()[:40]
    elif profile.get("favorite_game") and not out.get("mentioned_game"):
        out["mentioned_game"] = str(profile["favorite_game"])[:40]

    # танки
    for tank in ("т-34", "т34", "тигр", "шерман", "panther", "пантера", "абрамс"):
        if tank in text.replace(" ", ""):
            out["mentioned_tank"] = tank
            break

    # цвет: «любимый цвет синий» / «цвет — зелёный»
    m = re.search(
        r"(?:любимый\s+цвет|мой\s+цвет|цвет\s*[:—\-]?)\s*([a-zа-яё]{3,20})",
        text,
    )
    if m:
        out["favorite_color"] = m.group(1).strip()
    else:
        for c in COLORS:
            if c in words or f"цвет {c}" in text:
                out["favorite_color"] = c
                break
    if not out.get("favorite_color") and profile.get("favorite_color"):
        out["favorite_color"] = str(profile["favorite_color"])[:30]

    # платформа
    for key, label in PLATFORMS.items():
        if key in text or key in words:
            out["platform"] = label
            break
    if not out.get("platform") and profile.get("game_platform"):
        out["platform"] = str(profile["game_platform"])[:30]

    # школьный предмет
    m = re.search(
        r"(?:предмет|урок|по\s+предмету)\s+([a-zа-яё]{3,20})",
        text,
    )
    if m and m.group(1) in SCHOOL_SUBJECTS:
        out["school_subject"] = m.group(1)
    else:
        for subj in SCHOOL_SUBJECTS:
            if subj in text:
                out["school_subject"] = subj
                break

    # город: «живу в X» / «город X»
    m = re.search(r"(?:живу в|из города|город)\s+([a-zа-яё\-]{2,30})", text)
    if m:
        out["city"] = m.group(1).strip()[:40]

    # погода
    for w, label in WEATHER_WORDS.items():
        if w in text:
            out["weather"] = label
            break

    return out


def apply_entities(new: dict[str, Any]) -> None:
    for k, v in new.items():
        if v is None and k != "boredom":
            continue
        entities[k] = v


def template_vars(
    name: str | None,
    last_topic: str | None,
    topic_names: dict,
    profile: dict | None = None,
) -> dict[str, str]:
    profile = profile or {}
    label = ""
    if last_topic:
        label = topic_names.get(last_topic, last_topic) or last_topic
    game = entities.get("mentioned_game") or profile.get("favorite_game") or "твоя игра"
    tank = entities.get("mentioned_tank") or "танк"
    mood = entities.get("mood") or "как обычно"
    color = entities.get("favorite_color") or profile.get("favorite_color") or "твой цвет"
    platform = entities.get("platform") or profile.get("game_platform") or "твоя платформа"
    return {
        "name": name or "друг",
        "last_topic_name": label or "эту тему",
        "favorite_game": str(game),
        "mentioned_game": str(game),
        "mentioned_tank": str(tank),
        "mood": str(mood),
        "hobby": str(profile.get("hobby") or "твоё хобби"),
        "favorite_color": str(color),
        "platform": str(platform),
        "school_subject": str(entities.get("school_subject") or "урок"),
        "city": str(entities.get("city") or "твой город"),
        "weather": str(entities.get("weather") or "погода"),
    }


def apply_template(text: str, variables: dict[str, str]) -> str:
    """Подстановка {name}, {last_topic_name}, … Без KeyError — оставляет плейсхолдер."""
    if not text or "{" not in text:
        return text

    def repl(m):
        key = m.group(1)
        return str(variables.get(key, m.group(0)))

    return re.sub(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}", repl, text)


def note_short_reply(is_short: bool) -> None:
    """Счётчик коротких «да/ок» — для правила «3 раза подряд»."""
    global short_reply_streak
    if is_short:
        short_reply_streak += 1
    else:
        short_reply_streak = 0


def mini_rules(
    user_input: str,
    words: list[str],
    last_topic: str | None,
    character: str,
) -> str | None:
    """if-then правила (0.9.0 — расширено). Возвращает ответ или None."""
    text = (user_input or "").lower()
    mood = entities.get("mood")
    bored = entities.get("boredom") or any(w in text for w in ("скучно", "скука", "нечего делать"))

    bad_mood = mood in ("плохо", "ужасно", "грустно") or any(
        w in words for w in ("плохо", "ужасно", "грустно")
    )
    if bad_mood and bored:
        if character == "весёлый":
            return (
                "Эй, слышу тебя. Давай вытащим настроение: викторина, «угадай число» или кнб — "
                "или просто нырнём в космос/игры. Что ближе?"
            )
        if character == "сарказм":
            return (
                "Скука + плохое настроение — классика. Могу предложить викторину или "
                "просто послушать. «викторина», «кнб» или расскажи, что гнетёт."
            )
        return (
            "Понимаю, сейчас тяжко и скучно. Можем поиграть (викторина / угадай число / кнб) "
            "или поговорить поспокойнее — космос, музыка, игры. Как удобнее?"
        )

    if bored and not bad_mood:
        return (
            "Скучно — лечится делом или болтовнёй. "
            "«викторина», «кнб», «угадай число» или тема: космос, код, майнкрафт?"
        )

    # экзамен / контрольная / зачёт (мягко + школа, не игры сразу)
    if any(
        w in text
        for w in (
            "экзамен", "контрольная", "контрольную", "зачёт", "зачет",
            "егэ", "огэ", "диктант", "самостоятельная", "пересдача", "сессия",
        )
    ):
        subj = entities.get("school_subject")
        subj_bit = f" По «{subj}»" if subj else ""
        return (
            f"Понял, нагрузка по учёбе.{subj_bit} "
            "План: 1) что именно завтра/скоро 2) 25 минут повторения 3) пауза. "
            "Могу побыть рядом: тема «школа», «что посоветуешь» или просто выговорись. "
            "Игры — потом, если силы останутся."
        )

    # конфликт / обидели (мягкий тон, не викторина первой)
    if any(
        w in text
        for w in (
            "обидели", "обидел", "обидела", "поругались", "поссорились", "ссора",
            "ненавидят", "травят", "буллинг", "предают", "предал", "никто не понимает",
            "все против", "меня кинули",
        )
    ):
        return (
            "Жаль, что так. Это неприятно — и нормально злиться или грустить. "
            "Я не буду сразу пихать игры. Можешь рассказать, что случилось (без деталей, если не хочешь), "
            "или просто переключиться на спокойную тему: музыка, космос, сон. "
            "Если опасно в реале — лучше доверенный взрослый рядом."
        )

    # устал / нет сил
    if any(w in text for w in ("устал", "устала", "нет сил", "вымотан", "выгорела", "выгорел", "сплю на ходу")):
        return (
            "Похоже, сил мало. Можно просто коротко поболтать (музыка, сон, мемы) "
            "или помолчать в «лёгкой» теме. Не обязательно геройствовать."
        )

    # праздник / день рождения
    if any(w in text for w in ("день рождения", "с днём", "с днем", "праздник", "новый год", "др ")):
        return (
            "Поздравляю! 🎉 Если это твой праздник — кайфуй. "
            "Хочешь лёгкую тему (мемы, музыка, игры) или викторину «на удачу»?"
        )

    # ошибка / баг / код
    if any(w in text for w in ("ошибка", "баг", "traceback", "exception", "не работает", "сломалось", "syntax")):
        return (
            "Похоже на баг. Короткий план: 1) прочитай текст ошибки 2) что менял последним "
            "3) перезапуск. Можешь кинуть суть ошибки — разберём по-простому. "
            "Или «код» — поболтаем про Python."
        )

    # погода + город из памяти
    if entities.get("weather") and any(w in text for w in ("погода", "на улице", "холодно", "жарко", "дождь")):
        city = entities.get("city")
        w = entities.get("weather")
        where = f" в {city}" if city else ""
        return f"Да, {w}{where} — это чувствуется. Дома уютнее или всё равно выйдешь?"

    # 3 коротких «да/ок» подряд
    if short_reply_streak >= SHORT_STREAK_LIMIT:
        return (
            "Ты несколько раз ответил коротко — ок, могу сменить пластинку. "
            + smart_fallback_line(last_topic)
        )

    if last_topic and any(p in text for p in ("почему", "зачем", "как так", "объясни")):
        label = last_topic
        return (
            f"Хороший вопрос про «{label}». "
            f"Коротко: у всего есть причины — люди, техника, случай. "
            f"Уточни, что именно: «подробнее» — разберём слой за слоем."
        )

    return None


def smart_continue_hint(last_topic: str | None, topic_names: dict) -> str:
    """Подсказка для «продолжи»: цепочка без повтора прошлого вопроса."""
    if not last_topic:
        return "Напиши тему — например «космос» или «игра»."

    chain = TOPIC_CHAINS.get(last_topic)
    if chain:
        prev = _last_chain_q.get(last_topic)
        options = [q for q in chain if q != prev] or list(chain)
        q = random.choice(options)
        _last_chain_q[last_topic] = q
        if entities.get("mentioned_game") and last_topic in ("игра", "майнкрафт"):
            q = f"Ты говорил про {entities['mentioned_game']}. {q}"
        if entities.get("mentioned_tank") and last_topic in ("танк", "война"):
            q = f"Про {entities['mentioned_tank']}: {q}"
        if entities.get("school_subject") and last_topic == "школа":
            q = f"Про {entities['school_subject']}: {q}"
        if entities.get("city") and last_topic in ("путешествия", "погода", "природа"):
            q = f"Если про {entities['city']}: {q}"
        return q

    return f"Что именно про «{topic_names.get(last_topic, last_topic)}»?"


def smart_fallback_line(last_topic: str | None = None) -> str:
    """Умный fallback: идея тем + опционально текущая нить."""
    picks = random.sample(list(SUGGEST_TOPICS), k=min(3, len(SUGGEST_TOPICS)))
    ideas = ", ".join(picks)
    if last_topic:
        return (
            f"Можем остаться на «{last_topic}» («продолжи») "
            f"или сменить: {ideas}. Ещё: «викторина», «кнб», «память»."
        )
    return f"Например: {ideas}. Или «викторина» / «кнб» / «помощь»."


def style_continue_prefix(character: str) -> str:
    opts = MODE_CONTINUE_PREFIX.get(character) or MODE_CONTINUE_PREFIX["обычный"]
    return random.choice(opts)


def style_wrap_answer(text: str, character: str) -> str:
    """Лёгкий отпечаток режима на обычных ответах (не только приветствия)."""
    if not text:
        return text
    if character == "весёлый" and random.random() < 0.35:
        if not text.endswith("!"):
            text = text.rstrip(".") + "!"
        if random.random() < 0.4:
            text += " 😄"
    elif character == "мемный" and random.random() < 0.3:
        tails = (" Ну такое.", " Имба.", " База.", " Жесть.")
        text = text.rstrip() + random.choice(tails)
    elif character == "сарказм" and random.random() < 0.3:
        tails = (" Очевидно.", " Сюрприз.", " Как неожиданно.")
        text = text.rstrip() + random.choice(tails)
    return text


def context_snippet_for_continue() -> str:
    """Короткая отсылка к последним репликам пользователя."""
    users = recent_user_texts(3)
    if not users:
        return ""
    last = users[-1]
    if len(last) < 3 or last in ("ещё", "еще", "продолжи", "дальше", "подробнее"):
        if len(users) >= 2:
            last = users[-2]
        else:
            return ""
    snippet = last[:50]
    return f"Ты недавно писал: «{snippet}». "
