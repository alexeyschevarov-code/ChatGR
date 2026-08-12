"""
Rule-based мозг 0.8.5 (контекст, сущности/память, if-then, шаблоны).
Общий модуль для package chatgr — без нейросетей.
"""
from __future__ import annotations

import random
import re
from typing import Any

from chatgr.core.content import TOPIC_NAMES

COLORS = (
    "красный", "синий", "зелёный", "зеленый", "жёлтый", "желтый", "чёрный", "черный",
    "белый", "розовый", "фиолетовый", "оранжевый", "серый", "голубой",
)
PLATFORMS = {
    "пк": "ПК", "комп": "ПК", "компьютер": "ПК", "pc": "ПК",
    "телефон": "телефон", "андроид": "Android", "android": "Android", "ios": "iOS",
    "айфон": "iOS", "playstation": "PlayStation", "пс5": "PlayStation",
    "xbox": "Xbox", "switch": "Switch", "свитч": "Switch",
}
SCHOOL_SUBJECTS = (
    "математика", "алгебра", "геометрия", "русский", "литература",
    "английский", "история", "физика", "химия", "биология", "информатика",
)
WEATHER_WORDS = {
    "дождь": "дождь", "снег": "снег", "солнечно": "солнечно", "солнце": "солнечно",
    "жарко": "жарко", "холодно": "холодно", "облачно": "облачно",
}

TOPIC_CHAINS: dict[str, list[str]] = {
    "космос": [
        "Какая планета интереснее — Марс, Юпитер или Земля?",
        "Про чёрные дыры или про МКС?",
        "Факт про Луну или про ракеты?",
    ],
    "игра": [
        "Одиночная или онлайн?",
        "Жанр — шутер, RPG, стратегия?",
        "Есть ежедневная игра?",
    ],
    "майнкрафт": [
        "Выживание или креатив?",
        "Строишь, исследуешь или PvP?",
    ],
    "школа": [
        "Какой предмет бесит, какой ок?",
        "Друзья в классе есть?",
    ],
    "код": [
        "Python или другие языки?",
        "Бот, игра или свой проект?",
    ],
    "война": [
        "Техника, люди или сражения?",
    ],
    "танк": [
        "Реальные модели или из игр?",
    ],
}

MODE_CONTINUE_PREFIX = {
    "обычный": ["Ок, копнём глубже.", "Продолжаем."],
    "весёлый": ["УРА, продолжаем!!!", "Огонь, ещё слой!!!"],
    "мемный": ["Vibe accepted. Дальше:", "Ну ок, continuation:"],
    "сарказм": ["Ладно, раз настаиваешь.", "Ох, подробности. Держи."],
}


def _default_entities() -> dict[str, Any]:
    return {
        "mood": None,
        "mentioned_game": None,
        "mentioned_tank": None,
        "boredom": False,
        "last_user_snippet": None,
        "favorite_color": None,
        "platform": None,
        "school_subject": None,
        "city": None,
        "weather": None,
    }


def ensure_state_brain(state: dict) -> dict:
    if "entities" not in state or not isinstance(state["entities"], dict):
        state["entities"] = _default_entities()
    else:
        for k, v in _default_entities().items():
            state["entities"].setdefault(k, v)
    recent = list(state.get("recent_msgs") or [])
    state["recent_msgs"] = recent[-8:]
    return state


def clear_session_memory(state: dict) -> dict:
    """Сброс entities + recent (профиль не трогаем)."""
    state = ensure_state_brain(state)
    state["entities"] = _default_entities()
    state["recent_msgs"] = []
    # last_topic оставляем — это «тема», не буфер; по желанию можно сбросить:
    # state["last_topic"] = None
    return state


def is_memory_command(user_input: str) -> bool:
    return user_input in (
        "память", "что ты помнишь", "что помнишь", "покажи память",
        "что ты запомнил", "что запомнил", "моя память",
    )


def is_forget_command(user_input: str) -> bool:
    return user_input in (
        "забудь контекст", "забудь память", "сброс контекста", "сброс памяти",
        "очистить память", "очисти память",
    )


def is_advice_command(user_input: str) -> bool:
    text = (user_input or "").lower().strip()
    if text in ("что посоветуешь", "посоветуй", "совет", "подскажи", "дай совет", "advice"):
        return True
    return any(p in text for p in ("что посоветуешь", "дай совет", "посоветуй"))


def give_advice(state: dict, profile: dict | None = None) -> str:
    """Совет по last_topic + entities (упрощённо для package)."""
    import random as _r

    lt = state.get("last_topic")
    ent = state.get("entities") or {}
    label = TOPIC_NAMES.get(lt, lt) if lt else None
    tips = {
        "школа": "Разбей учёбу на 25 минут + пауза. Сложное — сначала.",
        "код": "Читай ошибку снизу вверх; чини минимальный пример.",
        "игра": "Смени жанр на вечер, если застрял.",
        "космос": "Начни с Луны/Марса, не со «всей вселенной».",
        "сон": "За час до сна приглуши экран.",
    }
    lines = ["── Совет ──", ""]
    if lt and lt in tips:
        lines.append(f"Про «{label}»: {tips[lt]}")
    else:
        lines.append("Выбери одно маленькое действие на 10 минут — или назови тему.")
    if ent.get("school_subject"):
        lines.append(f"Предмет «{ent['school_subject']}»: 15 минут фокуса.")
    if ent.get("city") and ent.get("weather"):
        lines.append(f"В {ent['city']} сейчас {ent['weather']} — учти в планах.")
    lines.append("")
    lines.append("Ещё: «продолжи», «память».")
    return "\n".join(lines)


def format_memory_text(state: dict, profile: dict | None = None) -> str:
    profile = profile or {}
    ent = state.get("entities") or {}
    lines = ["── Что я помню (сессия) ──", ""]
    lines.append(f"Имя: {state.get('name') or '—'}")
    lt = state.get("last_topic")
    lines.append(f"Последняя тема: {TOPIC_NAMES.get(lt, lt) if lt else '—'}")
    lines.append(f"Режим: {state.get('character') or 'обычный'}")
    lines.append("")
    lines.append("Сущности:")
    mapping = (
        ("mood", "Настроение"),
        ("boredom", "Скука"),
        ("mentioned_game", "Игра"),
        ("mentioned_tank", "Танк"),
        ("favorite_color", "Цвет"),
        ("platform", "Платформа"),
        ("school_subject", "Предмет"),
        ("city", "Город"),
        ("weather", "Погода"),
    )
    any_e = False
    for k, title in mapping:
        v = ent.get(k)
        if k == "boredom":
            if v:
                lines.append(f"  • {title}: да")
                any_e = True
            continue
        if v:
            lines.append(f"  • {title}: {v}")
            any_e = True
    if not any_e:
        lines.append("  (пусто)")
    lines.append("")
    recent = state.get("recent_msgs") or []
    lines.append(f"Последние реплики ({len(recent)}):")
    for u in recent[-5:]:
        lines.append(f"  · {str(u)[:70]}")
    if not recent:
        lines.append("  (нет)")
    lines.append("")
    lines.append("«забудь контекст» — сбросить память сессии.")
    return "\n".join(lines)


def extract_entities(user_input: str, words: list[str], profile: dict | None = None) -> dict[str, Any]:
    text = (user_input or "").lower()
    profile = profile or {}
    out: dict[str, Any] = {
        "mood": None,
        "mentioned_game": None,
        "mentioned_tank": None,
        "boredom": None,
        "last_user_snippet": text[:80],
        "favorite_color": None,
        "platform": None,
        "school_subject": None,
        "city": None,
        "weather": None,
    }
    if any(x in text for x in ("скучно", "скука", "нечего делать", "уныло", "тоска")):
        out["boredom"] = True
    for m in ("ужасно", "плохо", "грустно", "нормально", "норм", "хорошо", "отлично", "супер"):
        if m in words or m in text:
            out["mood"] = m
            break
    m = re.search(r"(?:играю в|люблю игру|любимая игра|обожаю)\s+([a-zа-яё0-9_\-]{2,30})", text)
    if m:
        out["mentioned_game"] = m.group(1).strip()[:40]
    elif profile.get("favorite_game"):
        out["mentioned_game"] = str(profile["favorite_game"])[:40]
    for tank in ("т-34", "т34", "тигр", "шерман", "пантера"):
        if tank in text:
            out["mentioned_tank"] = tank
            break
    m = re.search(r"(?:любимый\s+цвет|мой\s+цвет|цвет\s*[:—\-]?)\s*([a-zа-яё]{3,20})", text)
    if m:
        out["favorite_color"] = m.group(1).strip()
    else:
        for c in COLORS:
            if c in words:
                out["favorite_color"] = c
                break
    for key, label in PLATFORMS.items():
        if key in text:
            out["platform"] = label
            break
    for subj in SCHOOL_SUBJECTS:
        if subj in text:
            out["school_subject"] = subj
            break
    m = re.search(r"(?:живу в|из города|город)\s+([a-zа-яё\-]{2,30})", text)
    if m:
        out["city"] = m.group(1).strip()[:40]
    for w, label in WEATHER_WORDS.items():
        if w in text:
            out["weather"] = label
            break
    return out


def merge_entities(state: dict, extracted: dict) -> None:
    ent = state.setdefault("entities", _default_entities())
    for k, v in extracted.items():
        if v is None:
            continue
        if k == "boredom":
            ent[k] = bool(v)
        else:
            ent[k] = v


def template_vars(state: dict, profile: dict | None = None) -> dict[str, str]:
    profile = profile or {}
    ent = state.get("entities") or {}
    lt = state.get("last_topic")
    label = TOPIC_NAMES.get(lt, lt) if lt else "эту тему"
    game = ent.get("mentioned_game") or profile.get("favorite_game") or "твоя игра"
    return {
        "name": state.get("name") or "друг",
        "last_topic_name": str(label or "эту тему"),
        "favorite_game": str(game),
        "mentioned_game": str(game),
        "mentioned_tank": str(ent.get("mentioned_tank") or "танк"),
        "mood": str(ent.get("mood") or "как обычно"),
        "hobby": str(profile.get("hobby") or "твоё хобби"),
        "favorite_color": str(ent.get("favorite_color") or profile.get("favorite_color") or "твой цвет"),
        "platform": str(ent.get("platform") or profile.get("game_platform") or "платформа"),
        "school_subject": str(ent.get("school_subject") or "урок"),
        "city": str(ent.get("city") or "город"),
        "weather": str(ent.get("weather") or "погода"),
    }


def apply_template(text: str, variables: dict[str, str]) -> str:
    if not text or "{" not in text:
        return text

    def repl(m):
        return str(variables.get(m.group(1), m.group(0)))

    return re.sub(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}", repl, text)


def mini_rules(user_input: str, words: list[str], state: dict) -> str | None:
    text = (user_input or "").lower()
    ent = state.get("entities") or {}
    character = state.get("character") or "обычный"
    mood = ent.get("mood")
    bored = ent.get("boredom") or any(w in text for w in ("скучно", "скука", "нечего делать"))
    bad = mood in ("плохо", "ужасно", "грустно") or any(w in words for w in ("плохо", "ужасно", "грустно"))

    if bad and bored:
        if character == "весёлый":
            return "Эй, давай вытащим настроение: викторина, угадай число — или космос/игры. Что ближе?"
        return (
            "Понимаю, тяжко и скучно. Можем поиграть (викторина / угадай число) "
            "или поговорить спокойно. Как удобнее?"
        )
    if bored and not bad:
        return "Скучно? «викторина», «угадай число» или тема: космос, код, игры?"
    if any(w in text for w in ("экзамен", "контрольная", "зачёт", "зачет", "егэ", "огэ", "сессия")):
        return (
            "Понял, учёба давит. 25 минут повторения + пауза. "
            "Могу по «школе» или «что посоветуешь». Игры — потом."
        )
    if any(w in text for w in ("обидели", "поругались", "поссорились", "ссора", "буллинг")):
        return (
            "Жаль. Можно выговориться или тихая тема (музыка, космос). "
            "Если опасно — доверенный взрослый."
        )
    if any(w in text for w in ("устал", "устала", "нет сил", "вымотан")):
        return "Похоже, сил мало. Лёгкая тема (музыка, мемы) или просто коротко — как удобнее."
    if any(w in text for w in ("ошибка", "баг", "traceback", "не работает", "сломалось")):
        return "Похоже на баг: прочитай ошибку, что менял последним, перезапуск. Можешь кинуть суть."
    if any(w in text for w in ("день рождения", "праздник", "новый год")):
        return "Поздравляю! 🎉 Лёгкая тема или викторина «на удачу»?"
    lt = state.get("last_topic")
    if lt and any(p in text for p in ("почему", "зачем", "объясни")):
        return (
            f"Хороший вопрос про «{TOPIC_NAMES.get(lt, lt)}». "
            f"Уточни — «подробнее», разберём слой за слоем."
        )
    return None


def smart_continue_hint(state: dict) -> str:
    lt = state.get("last_topic")
    if not lt:
        return "Напиши тему — космос, игра, школа…"
    ent = state.get("entities") or {}
    chain = TOPIC_CHAINS.get(lt)
    if chain:
        prev = state.get("_last_chain_q")
        options = [q for q in chain if q != prev] or list(chain)
        q = random.choice(options)
        state["_last_chain_q"] = q
        if ent.get("mentioned_game") and lt in ("игра", "майнкрафт"):
            q = f"Ты говорил про {ent['mentioned_game']}. {q}"
        if ent.get("mentioned_tank") and lt in ("танк", "война"):
            q = f"Про {ent['mentioned_tank']}: {q}"
        return q
    return f"Что именно про «{TOPIC_NAMES.get(lt, lt)}»?"


def style_continue_prefix(character: str) -> str:
    opts = MODE_CONTINUE_PREFIX.get(character) or MODE_CONTINUE_PREFIX["обычный"]
    return random.choice(opts)


def style_wrap_answer(text: str, character: str) -> str:
    if not text:
        return text
    if character == "весёлый" and random.random() < 0.35:
        if not text.endswith("!"):
            text = text.rstrip(".") + "!"
    elif character == "мемный" and random.random() < 0.3:
        text = text.rstrip() + random.choice((" Ну такое.", " Имба.", " База."))
    elif character == "сарказм" and random.random() < 0.3:
        text = text.rstrip() + random.choice((" Очевидно.", " Сюрприз."))
    return text


def context_from_recent(state: dict) -> str:
    recent = [m for m in (state.get("recent_msgs") or []) if m]
    if not recent:
        return ""
    last = recent[-1]
    if last in ("ещё", "еще", "продолжи", "дальше", "подробнее") and len(recent) >= 2:
        last = recent[-2]
    if len(last) < 3:
        return ""
    return f"Ты недавно писал: «{last[:50]}». "
