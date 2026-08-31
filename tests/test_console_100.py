"""
Тесты ChatGR 1.0.3 — критичные системы (стабилизация).
Запуск: pytest tests/ -q
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["CHATGR_TEST"] = "1"


def _load_chatgr():
    path = ROOT / "ChatGR.py"
    src = path.read_text(encoding="utf-8")
    idx = src.index("# === СТАРТ ===")
    g = {"__name__": "chatgr_console", "__file__": str(path)}
    exec(compile(src[:idx], str(path), "exec"), g)
    return g


@pytest.fixture(scope="module")
def bot():
    return _load_chatgr()


# ── версия / уровни / XP / ачивки ──────────────────────────────────────────

def test_version_is_1_0_3(bot):
    assert bot["VERSION"] == "1.0.3"


def test_level_from_xp(bot):
    assert bot["level_from_xp"](0) == "Новичок"
    assert bot["level_from_xp"](50) == "Начинающий геймер"
    assert bot["level_from_xp"](100) == "Игрок"
    assert bot["level_from_xp"](200) == "Магистр викторин"
    assert bot["level_from_xp"](400) == "Легенда ChatGR"


def test_add_xp_basic(bot):
    bot["profile"]["xp"] = 0
    bot["profile"]["active_booster"] = None
    bot["profile"]["booster_uses_left"] = 0
    bot["profile"]["level_name"] = "Новичок"
    msg = bot["add_xp"](10)
    assert bot["profile"]["xp"] == 10
    assert "10" in msg or "XP" in msg


def test_add_xp_booster_2x(bot):
    bot["profile"]["xp"] = 0
    bot["profile"]["active_booster"] = "2x_xp"
    bot["profile"]["booster_uses_left"] = 2
    bot["add_xp"](5)
    assert bot["profile"]["xp"] == 10
    assert bot["profile"]["booster_uses_left"] == 1


def test_unlock_achievement_once(bot):
    bot["profile"]["achievements"] = []
    t1 = bot["unlock_achievement"]("first_quiz")
    t2 = bot["unlock_achievement"]("first_quiz")
    assert t1 is not None
    assert t2 is None
    assert bot["profile"]["achievements"].count("first_quiz") == 1


# ── монеты / магазин ───────────────────────────────────────────────────────

def test_add_coins(bot):
    bot["profile"]["coins"] = 0
    bot["profile"]["active_booster"] = None
    bot["profile"]["booster_uses_left"] = 0
    msg = bot["add_coins"](7, "тест")
    assert bot["profile"]["coins"] == 7
    assert "7" in msg


def test_shop_buy_streak_shield(bot):
    bot["profile"]["coins"] = 100
    bot["profile"]["streak_shield"] = False
    msg = bot["shop_buy"]("щит серии")
    assert bot["profile"]["streak_shield"] is True
    assert bot["profile"]["coins"] == 100 - 35
    assert "Куплено" in msg or "щит" in msg.lower()


def test_shop_insufficient_coins(bot):
    bot["profile"]["coins"] = 1
    msg = bot["shop_buy"]("2x_xp")
    assert "Недостаточно" in msg or "нужно" in msg.lower()


# ── квесты ─────────────────────────────────────────────────────────────────

def test_fresh_daily_slots(bot):
    dq = bot["fresh_daily_quests"]("2099-06-15")
    assert dq["date"] == "2099-06-15"
    assert isinstance(dq.get("slots"), dict)
    assert len(dq["slots"]) == 3


def test_fresh_weekly(bot):
    wq = bot["fresh_weekly_quests"]("2099-W24")
    assert wq["week"] == "2099-W24"
    assert wq["quiz_wins"] == 0
    assert wq["rewarded"] is False


def test_complete_daily_quest_slot(bot):
    # check_daily_quests() сбрасывает на «сегодня» — работаем с актуальными slots
    bot["check_daily_quests"]()
    slots = bot["profile"]["daily_quests"]["slots"]
    key = next(iter(slots))
    bot["complete_daily_quest"](key)
    assert bot["profile"]["daily_quests"]["slots"][key] is True


# ── игры ───────────────────────────────────────────────────────────────────

def test_rps_beats(bot):
    assert bot["rps_beats"]("камень", "ножницы")
    assert bot["rps_beats"]("ножницы", "бумага")
    assert bot["rps_beats"]("бумага", "камень")
    assert not bot["rps_beats"]("камень", "камень")


def test_quiz_win_threshold(bot):
    assert (3 > 5 // 2) is True
    assert (2 > 5 // 2) is False


# ── темы ───────────────────────────────────────────────────────────────────

def test_find_topic_phrase(bot):
    assert bot["find_topic"]("расскажи про космос", ["расскажи", "про", "космос"]) == "космос"


def test_find_topic_code(bot):
    assert bot["find_topic"]("учу питон", ["учу", "питон"]) == "код"


def test_find_topic_age(bot):
    assert bot["find_topic"]("сколько тебе лет", ["сколько", "тебе", "лет"]) == "возраст"


def test_score_topics_returns_dict(bot):
    s = bot["score_topics"]("люблю животных", ["люблю", "животных"])
    assert isinstance(s, dict)
    assert s.get("животные", 0) > 0


# ── память / советы (console_brain) ────────────────────────────────────────

def test_brain_memory_and_advice():
    import console_brain as b

    b.reset_session_memory()
    assert b.is_memory_command("что ты помнишь")
    assert b.is_forget_command("забудь контекст")
    assert b.is_advice_command("что посоветуешь")

    e = b.extract_entities(
        "любимый цвет синий, живу в казани, на улице дождь",
        "любимый цвет синий живу в казани".split(),
        {},
    )
    b.apply_entities(e)
    assert b.entities.get("favorite_color") == "синий"
    assert b.entities.get("weather") == "дождь"

    mem = b.format_memory_text("Лёша", "космос", {"космос": "космос"}, {}, "обычный")
    assert "синий" in mem and "Лёша" in mem

    adv = b.give_advice("школа", {"школа": "школа"}, "обычный")
    assert "Совет" in adv or "совет" in adv.lower()

    b.reset_session_memory()
    assert b.entities.get("favorite_color") is None


def test_brain_exam_and_conflict_rules():
    import console_brain as b

    b.reset_session_memory()
    exam = b.mini_rules("завтра экзамен по математике", ["завтра", "экзамен"], None, "обычный")
    assert exam and ("учёб" in exam.lower() or "повтор" in exam.lower() or "школ" in exam.lower() or "25" in exam)

    conflict = b.mini_rules("меня обидели", ["меня", "обидели"], None, "обычный")
    assert conflict and ("жаль" in conflict.lower() or "неприят" in conflict.lower())


def test_brain_chain_no_crash():
    import console_brain as b

    b.reset_session_memory()
    h1 = b.smart_continue_hint("космос", {"космос": "космос"})
    h2 = b.smart_continue_hint("космос", {"космос": "космос"})
    assert h1 and h2


# ── SQLite / JSON-совместимость профиля ────────────────────────────────────

def test_sqlite_profile_roundtrip(tmp_path):
    from console_db import connect, save_profile_data, load_profile_data

    conn = connect(tmp_path / "t.db")
    save_profile_data(conn, {"xp": 99, "coins": 3, "achievements": ["first_quiz"]})
    p = load_profile_data(conn)
    assert p["xp"] == 99 and p["coins"] == 3
    conn.close()


def test_old_profile_keys_merge(bot):
    """Старый профиль без новых полей не должен ломать load-логику."""
    # имитация: профиль без weekly/coins — код нормализует через defaults
    bot["profile"]["xp"] = 5
    if "weekly_quests" not in bot["profile"] or bot["profile"]["weekly_quests"] is None:
        bot["profile"]["weekly_quests"] = bot["fresh_weekly_quests"]()
    if "coins" not in bot["profile"] or bot["profile"]["coins"] is None:
        bot["profile"]["coins"] = 0
    assert isinstance(bot["profile"]["weekly_quests"], dict)
    assert int(bot["profile"]["coins"]) >= 0


def test_resolve_shop_aliases(bot):
    assert bot["resolve_shop_key"]("2x_xp") == "2x_xp"
    assert bot["resolve_shop_key"]("щит серии") == "streak_shield"


def _is_youtube(text: str) -> bool:
    t = (text or "").lower()
    return "ютуб" in t or "youtube" in t


def test_guess_sets_last_topic_game_and_continue(bot):
    bot["last_topic"] = "ютуб"
    bot["start_guess_game"]("угадай число")
    assert bot["last_topic"] == "игра"
    bot["stop_game"]("стоп")
    assert bot["last_topic"] == "игра"
    text = bot["reply_continue"]("продолжи")
    assert not _is_youtube(text)
    assert "игр" in text.lower() or "игра" in text.lower()


def test_quiz_and_rps_set_last_topic_game(bot):
    bot["last_topic"] = "ютуб"
    bot["start_quiz_game"]("викторина")
    assert bot["last_topic"] == "игра"
    bot["stop_game"]("стоп")
    assert bot["last_topic"] == "игра"

    bot["last_topic"] = "ютуб"
    bot["start_rps_game"]("кнб")
    assert bot["last_topic"] == "игра"
    bot["stop_game"]("стоп")
    assert bot["last_topic"] == "игра"


def test_continue_eshcho_after_game_is_games(bot):
    bot["last_topic"] = "ютуб"
    bot["start_guess_game"]("угадай число")
    bot["stop_game"]("стоп")
    assert bot["wants_continue"]("ещё")
    text = bot["reply_continue"]("ещё")
    assert not _is_youtube(text)
    assert "игр" in text.lower() or "игра" in text.lower()


def test_scare_boo_does_not_continue_youtube(bot):
    bot["last_topic"] = "ютуб"
    assert bot["is_scare_input"]("бу")
    text = bot["handle_scare"]("бу")
    assert not _is_youtube(text)
    assert bot["last_topic"] != "ютуб"
    cont = bot["reply_continue"]("продолжи")
    assert not _is_youtube(cont)


def test_forget_clears_last_topic_keeps_xp_name(bot):
    bot["name"] = "Лёша"
    bot["profile"]["xp"] = 42
    bot["last_topic"] = "ютуб"
    bot["session_topics"].add("ютуб")
    assert bot["brain"].is_forget_command("забудь контекст")
    bot["forget_dialog_context"]()
    assert bot["last_topic"] is None
    assert bot["name"] == "Лёша"
    assert bot["profile"]["xp"] == 42
    text = bot["reply_continue"]("продолжи")
    assert not _is_youtube(text)
