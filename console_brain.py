"""
Rule-based «мозг» ChatGR 0.8.0 — контекст, сущности, if-then, шаблоны, стиль режимов.
Без нейросетей. Не трогает XP/игры напрямую.
"""
from __future__ import annotations

import random
import re
from typing import Any

# --- сущности сессии (обновляются снаружи) ---
entities: dict[str, Any] = {
    "mood": None,           # плохо / норм / хорошо …
    "mentioned_game": None,
    "mentioned_tank": None,
    "mentioned_topic_label": None,
    "last_user_snippet": None,
    "boredom": False,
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
    RECENT_DIALOG.clear()
    for k in list(entities.keys()):
        if k == "boredom":
            entities[k] = False
        else:
            entities[k] = None


def extract_entities(user_input: str, words: list[str], profile: dict | None = None) -> dict[str, Any]:
    """Достаёт простые сущности из фразы (rule-based)."""
    text = (user_input or "").lower()
    profile = profile or {}
    out = dict(entities)

    out["last_user_snippet"] = text[:80]

    # скука
    if any(x in text for x in ("скучно", "скука", "нечего делать", "заеб", "уныло", "тоска")):
        out["boredom"] = True
    else:
        out["boredom"] = bool(out.get("boredom")) and any(
            x in text for x in ("всё ещё", "все еще", "опять", "снова")
        )

    # настроение-слова
    for m in ("ужасно", "плохо", "грустно", "нормально", "норм", "хорошо", "отлично", "супер"):
        if m in words or m in text:
            out["mood"] = m
            break

    # «играю в X» / «любимая игра X»
    m = re.search(r"(?:играю в|люблю игру|любимая игра|обожаю)\s+([a-zа-яё0-9_\-]{2,30})", text)
    if m:
        out["mentioned_game"] = m.group(1).strip()
    elif profile.get("favorite_game") and not out.get("mentioned_game"):
        out["mentioned_game"] = str(profile["favorite_game"])[:40]

    # танки
    for tank in ("т-34", "т34", "тигр", "шерман", "panther", "пантера", " Abrams", "абрамс"):
        if tank.replace(" ", "") in text.replace(" ", "") or tank in text:
            out["mentioned_tank"] = tank
            break

    return out


def apply_entities(new: dict[str, Any]) -> None:
    entities.update(new)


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
    return {
        "name": name or "друг",
        "last_topic_name": label or "эту тему",
        "favorite_game": str(game),
        "mentioned_game": str(game),
        "mentioned_tank": str(tank),
        "mood": str(mood),
        "hobby": str(profile.get("hobby") or "твоё хобби"),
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
