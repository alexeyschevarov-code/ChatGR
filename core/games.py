"""Мини-игры: угадай число и викторина (состояние в dict, без Telegram)."""
from __future__ import annotations

import random
from typing import Any

from chatgr.core.content import (
    QUIZ_QUESTIONS,
    XP_GAME_WIN,
    XP_QUIZ_CORRECT,
    XP_QUIZ_FINISH_PER,
)
from chatgr.core.xp import add_xp, unlock_achievement


def start_guess() -> dict[str, Any]:
    return {
        "type": "guess",
        "secret": random.randint(1, 100),
        "attempts": 0,
        "max_attempts": 10,
    }


def start_quiz(n: int = 5) -> dict[str, Any]:
    sample = random.sample(list(QUIZ_QUESTIONS), min(n, len(QUIZ_QUESTIONS)))
    questions = [
        {"q": q["q"], "options": list(q["options"]), "correct": q["correct"]}
        for q in sample
    ]
    return {"type": "quiz", "questions": questions, "index": 0, "score": 0}


class GuessGame:
    @staticmethod
    def handle(state: dict, user_input: str, profile: dict) -> tuple[dict | None, str, dict, list[str]]:
        """
        Returns: (new_state_or_None, reply_text, new_profile, notes)
        """
        notes: list[str] = []
        profile = dict(profile)
        if user_input in ("стоп", "выход", "хватит"):
            return None, "Игра окончена. Возвращаемся в чат!", profile, notes
        if not user_input.isdigit():
            return state, "Нужно число от 1 до 100. Или «стоп».", profile, notes
        guess = int(user_input)
        state = dict(state)
        state["attempts"] += 1
        left = state["max_attempts"] - state["attempts"]
        secret = state["secret"]
        if guess == secret:
            tries = state["attempts"]
            profile, xp_notes = add_xp(profile, XP_GAME_WIN)
            notes.extend(xp_notes)
            profile, title = unlock_achievement(profile, "first_guess")
            if title:
                notes.append(f"🏆 {title}")
            if tries <= 3:
                profile, title = unlock_achievement(profile, "guess_master")
                if title:
                    notes.append(f"🏆 {title}")
            text = f"Верно! Это {secret}. Угадал за {tries} попыток. 🎉"
            if notes:
                text += "\n" + "\n".join(notes)
            return None, text, profile, notes
        if left <= 0:
            return None, f"Попытки кончились. Было загадано: {secret}.", profile, notes
        hint = "меньше" if guess > secret else "больше"
        return state, f"Моё число {hint}! Осталось попыток: {left}.", profile, notes


class QuizGame:
    @staticmethod
    def current_question(state: dict) -> str:
        n = state["index"] + 1
        total = len(state["questions"])
        q = state["questions"][state["index"]]["q"]
        return f"Викторина — вопрос {n}/{total}\n\n{q}"

    @staticmethod
    def options(state: dict) -> list[str]:
        return list(state["questions"][state["index"]]["options"])

    @staticmethod
    def parse_choice(user_input: str, options: list[str]) -> int | None:
        if user_input in ("1", "2", "3"):
            return int(user_input) - 1
        low = user_input.lower()
        for i, opt in enumerate(options):
            if low == opt.lower() or opt.lower() in low:
                return i
        return None

    @staticmethod
    def answer(
        state: dict, choice: int, profile: dict
    ) -> tuple[dict | None, str, dict, list[str], bool]:
        """
        Returns: (new_state, text, profile, notes, finished)
        """
        notes: list[str] = []
        profile = dict(profile)
        state = dict(state)
        qdata = state["questions"][state["index"]]
        if choice < 0 or choice > 2:
            return state, "Выбери 1, 2 или 3.", profile, notes, False

        if choice == qdata["correct"]:
            state["score"] += 1
            feedback = "Верно! ✅"
            profile, xp_notes = add_xp(profile, XP_QUIZ_CORRECT)
            notes.extend(xp_notes or [f"+{XP_QUIZ_CORRECT} XP"])
        else:
            right = qdata["options"][qdata["correct"]]
            feedback = f"Неверно. Правильно: {right}."

        state["index"] += 1
        total = len(state["questions"])
        if state["index"] >= total:
            score = state["score"]
            finish_xp = XP_QUIZ_FINISH_PER * score
            if finish_xp:
                profile, xp_notes = add_xp(profile, finish_xp)
                notes.extend(xp_notes or [f"+{finish_xp} XP за итог"])
            profile, title = unlock_achievement(profile, "first_quiz")
            if title:
                notes.append(f"🏆 {title}")
            if score == total:
                profile, title = unlock_achievement(profile, "perfect_quiz")
                if title:
                    notes.append(f"🏆 {title}")
            text = f"{feedback}\n\nВикторина окончена! Счёт: {score} из {total}. 🎉"
            if notes:
                text += "\n" + "\n".join(notes)
            return None, text, profile, notes, True

        next_q = QuizGame.current_question(state)
        body = feedback
        if notes:
            body += "\n" + "\n".join(notes)
        return state, f"{body}\n\n{next_q}", profile, notes, False
