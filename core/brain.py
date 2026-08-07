"""
Rule-based мозг (контекст, сущности, if-then, шаблоны, стиль режимов).
Общий модуль для package chatgr — без нейросетей.
"""
from __future__ import annotations

import random
import re
from typing import Any

from chatgr.core.content import TOPIC_NAMES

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


def ensure_state_brain(state: dict) -> dict:
    if "entities" not in state or not isinstance(state["entities"], dict):
        state["entities"] = {
            "mood": None,
            "mentioned_game": None,
            "mentioned_tank": None,
            "boredom": False,
            "last_user_snippet": None,
        }
    recent = list(state.get("recent_msgs") or [])
    # recent_msgs may be list[str]; normalize to dialog if needed
    state["recent_msgs"] = recent[-8:]
    return state


def extract_entities(user_input: str, words: list[str], profile: dict | None = None) -> dict[str, Any]:
    text = (user_input or "").lower()
    profile = profile or {}
    out: dict[str, Any] = {
        "mood": None,
        "mentioned_game": None,
        "mentioned_tank": None,
        "boredom": False,
        "last_user_snippet": text[:80],
    }
    if any(x in text for x in ("скучно", "скука", "нечего делать", "уныло", "тоска")):
        out["boredom"] = True
    for m in ("ужасно", "плохо", "грустно", "нормально", "норм", "хорошо", "отлично", "супер"):
        if m in words or m in text:
            out["mood"] = m
            break
    m = re.search(r"(?:играю в|люблю игру|любимая игра|обожаю)\s+([a-zа-яё0-9_\-]{2,30})", text)
    if m:
        out["mentioned_game"] = m.group(1).strip()
    elif profile.get("favorite_game"):
        out["mentioned_game"] = str(profile["favorite_game"])[:40]
    for tank in ("т-34", "т34", "тигр", "шерман", "пантера"):
        if tank in text:
            out["mentioned_tank"] = tank
            break
    return out


def merge_entities(state: dict, extracted: dict) -> None:
    ent = state.setdefault("entities", {})
    for k, v in extracted.items():
        if v is None:
            continue
        if k == "boredom":
            ent[k] = bool(v) or bool(ent.get("boredom"))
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
        q = random.choice(chain)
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
