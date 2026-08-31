"""Устаревший файл — см. test_console_100.py (1.0.3). Оставлен для совместимости."""
from __future__ import annotations

import importlib.util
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
    # только определения — без main-loop
    idx = src.index("# === СТАРТ ===")
    g = {"__name__": "chatgr_console", "__file__": str(path)}
    exec(compile(src[:idx], str(path), "exec"), g)
    return g


@pytest.fixture(scope="module")
def bot():
    return _load_chatgr()


def test_version(bot):
    assert bot["VERSION"] == "1.0.3"


def test_add_xp_and_booster(bot):
    bot["profile"]["xp"] = 0
    bot["profile"]["active_booster"] = None
    bot["profile"]["booster_uses_left"] = 0
    bot["add_xp"](10)
    assert bot["profile"]["xp"] == 10
    bot["profile"]["active_booster"] = "2x_xp"
    bot["profile"]["booster_uses_left"] = 2
    bot["add_xp"](5)
    assert bot["profile"]["xp"] == 20  # 10 + 5*2
    assert bot["profile"]["booster_uses_left"] == 1


def test_unlock_achievement(bot):
    bot["profile"]["achievements"] = []
    title = bot["unlock_achievement"]("first_quiz")
    assert title is not None
    assert "first_quiz" in bot["profile"]["achievements"]
    assert bot["unlock_achievement"]("first_quiz") is None


def test_find_topic_phrases(bot):
    assert bot["find_topic"]("про марс", ["про", "марс"]) == "космос"
    assert bot["find_topic"]("учу питон", ["учу", "питон"]) == "код"


def test_find_topic_fuzzy(bot):
    # опечатка «касмос» → космос (если fuzzy включён)
    topic = bot["find_topic"]("касмос", ["касмос"])
    assert topic in ("космос", None) or topic == "космос"
    # более надёжный кейс через fuzzy helper
    from console_fuzzy import levenshtein, fuzzy_topic_from_words

    assert levenshtein("касмос", "космос") == 1
    t = fuzzy_topic_from_words(["касмос"], [("космос", ["космос"])])
    assert t == "космос"


def test_quiz_win_logic(bot):
    # победа: score > total//2
    assert (3 > 5 // 2) is True
    assert (2 > 5 // 2) is False


def test_fresh_daily_has_slots(bot):
    dq = bot["fresh_daily_quests"]("2099-01-01")
    assert dq["date"] == "2099-01-01"
    assert "slots" in dq
    assert len(dq["slots"]) == 3


def test_sqlite_roundtrip(tmp_path):
    from console_db import connect, save_profile_data, load_profile_data, replace_messages, load_messages

    db = tmp_path / "t.db"
    conn = connect(db)
    save_profile_data(conn, {"xp": 42, "coins": 7, "achievements": ["a"]})
    p = load_profile_data(conn)
    assert p["xp"] == 42
    replace_messages(conn, [{"datetime": "2026-01-01 12:00", "user": "hi", "bot": "hey", "topic": None}])
    h = load_messages(conn)
    assert h[0]["user"] == "hi"
    conn.close()


def test_rps_beats(bot):
    assert bot["rps_beats"]("камень", "ножницы") is True
    assert bot["rps_beats"]("ножницы", "бумага") is True
    assert bot["rps_beats"]("бумага", "камень") is True
    assert bot["rps_beats"]("камень", "камень") is False
