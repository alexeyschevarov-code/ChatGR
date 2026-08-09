"""
Rule-based «мозг» ChatGR 0.8.5 — контекст, сущности (пакет A: память), if-then, шаблоны.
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

# Цепочки уточняющих вопросов по теме (для «продолжи»)
TOPIC_CHAINS: dict[str, list[str]] = {
    "космос": [
        "Какая планета тебе интереснее — Марс, Юпитер или Земля?",
        "А про чёрные дыры или про МКС рассказать?",
        "Хочешь факт про Луну или про ракеты?",
    ],
    "игра": [
        "Это одиночная игра или онлайн с друзьями?",
        "Жанр какой — шутер, RPG, стратегия, песочница?",
        "Есть игра, в которую заходишь каждый день?",
    ],
    "майнкрафт": [
        "Ты больше в выживании или в креативе?",
        "Строишь базы, исследуешь или PvP?",
        "Играешь на сервере или в одиночке?",
    ],
    "школа": [
        "Какой предмет самый лёгкий, а какой бесит?",
        "Друзья в классе есть, с кем тусить?",
        "Домашка сейчас жмёт или отдых?",
    ],
    "код": [
        "Пишешь на Python или смотришь в сторону других языков?",
        "Делаешь бота, игру или что-то своё?",
        "Застрял на ошибке или просто болтаем про код?",
    ],
    "война": [
        "Тебя больше техника, люди или даты/сражения?",
        "Вторая мировая или другие войны?",
    ],
    "танк": [
        "Реальные танки или из игр (War Thunder, WoT)?",
        "Есть любимая модель — Т-34, Тигр, Шерман?",
    ],
    "фильм": [
        "Что смотрел недавно — и зашло?",
        "Больше блокбастеры или что-то спокойное?",
    ],
    "музыка": [
        "Кого слушаешь на повторе?",
        "Живые концерты любишь или наушники дома?",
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
    RECENT_DIALOG.clear()
    entities.clear()
    entities.update(EMPTY_ENTITIES)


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


def mini_rules(
    user_input: str,
    words: list[str],
    last_topic: str | None,
    character: str,
) -> str | None:
    """
    2–3 if-then правила. Возвращает готовый ответ или None.
    """
    text = (user_input or "").lower()
    mood = entities.get("mood")
    bored = entities.get("boredom") or any(w in text for w in ("скучно", "скука", "нечего делать"))

    # 1) плохое настроение + скука → мягко предложить игру/тему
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

    # 2) скука без явного «плохо» → предложить активность
    if bored and not bad_mood:
        return (
            "Скучно — лечится делом или болтовнёй. "
            "«викторина», «кнб», «угадай число» или тема: космос, код, майнкрафт?"
        )

    # 3) «почему» + есть last_topic → короткое рассуждение-цепочка
    if last_topic and any(p in text for p in ("почему", "зачем", "как так", "объясни")):
        label = last_topic
        return (
            f"Хороший вопрос про «{label}». "
            f"Коротко: у всего есть причины — люди, техника, случай. "
            f"Уточни, что именно: «подробнее» — разберём слой за слоем."
        )

    return None


def smart_continue_hint(last_topic: str | None, topic_names: dict) -> str:
    """Подсказка для «продолжи» с учётом entities и цепочек."""
    if not last_topic:
        return "Напиши тему — например «космос» или «игра»."

    chain = TOPIC_CHAINS.get(last_topic)
    if chain:
        q = random.choice(chain)
        # подставить entities
        if entities.get("mentioned_game") and last_topic in ("игра", "майнкрафт"):
            q = f"Ты говорил про {entities['mentioned_game']}. {q}"
        if entities.get("mentioned_tank") and last_topic in ("танк", "война"):
            q = f"Про {entities['mentioned_tank']}: {q}"
        return q

    # fallback hints
    base = {
        "космос": "Планеты, Луна или чёрные дыры?",
        "игра": "Жанр, онлайн или любимая игра?",
        "школа": "Уроки, друзья или оценки?",
    }
    return base.get(last_topic, f"Что именно про «{topic_names.get(last_topic, last_topic)}»?")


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
