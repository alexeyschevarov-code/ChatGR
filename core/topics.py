"""Распознавание тем и настроения (rule-based, scoring, без нейросетей)."""
from __future__ import annotations

from chatgr.core.content import MOOD_RESPONSES, PHRASE_TO_TOPIC, TOPIC_ROOTS

# Баллы (чем выше — тем надёжнее совпадение)
SCORE_PHRASE = 100   # точная фраза из PHRASE_TO_TOPIC
SCORE_BIGRAM = 75    # биграмма = фраза / входит в фразу
SCORE_SYNONYM = 70   # синоним темы
SCORE_ROOT = 40      # корень / префикс слова
SCORE_FUZZY = 15     # Левенштейн ≤ 1 (опечатка)

# Доп. синонимы (topic -> слова). Не ломает TOPIC_ROOTS / PHRASE_TO_TOPIC.
TOPIC_SYNONYMS: dict[str, tuple[str, ...]] = {
    "космос": ("вселенная", "галактика", "марс", "юпитер", "nasa", "мкс"),
    "код": ("кодинг", "программирование", "разработка", "скриптик"),
    "игра": ("гейминг", "геймер", "плей", "игровой"),
    "майнкрафт": ("майн", "кубики", "крафт"),
    "фильм": ("кино", "кинотеатр", "блокбастер"),
    "сериалы": ("сериалчик", "нетфликс", "netflix"),
    "еда": ("кушать", "перекус", "завтрак", "ужин"),
    "футбол": ("гол", "чемпионат", "месси", "рональдо"),
    "животные": ("кот", "пёс", "пес", "щенок", "котёнок"),
    "музыка": ("песня", "трек", "альбом", "концерт"),
}


def levenshtein(a: str, b: str) -> int:
    """Расстояние Левенштейна (для fuzzy-тем)."""
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(
                min(
                    cur[j - 1] + 1,
                    prev[j] + 1,
                    prev[j - 1] + (ca != cb),
                )
            )
        prev = cur
    return prev[-1]


def _bigrams(words: list[str]) -> list[str]:
    if len(words) < 2:
        return []
    return [f"{words[i]} {words[i + 1]}" for i in range(len(words) - 1)]


def _bump(scores: dict[str, int], topic: str, points: int) -> None:
    if not topic or points <= 0:
        return
    scores[topic] = scores.get(topic, 0) + points


def score_topics(
    user_input: str,
    words: list[str] | None = None,
    *,
    phrase_to_topic=None,
    topic_roots=None,
    synonyms: dict[str, tuple[str, ...]] | None = None,
) -> dict[str, int]:
    """
    Считает баллы по темам. Возвращает {topic: score}.

    Совместимо с PHRASE_TO_TOPIC и TOPIC_ROOTS из content.py.
    """
    text = (user_input or "").lower().strip()
    words = words if words is not None else text.split()
    words = [w for w in words if w]
    phrases = list(phrase_to_topic if phrase_to_topic is not None else PHRASE_TO_TOPIC)
    roots = list(topic_roots if topic_roots is not None else TOPIC_ROOTS)
    syn_map = synonyms if synonyms is not None else TOPIC_SYNONYMS

    scores: dict[str, int] = {}

    # 1) Точные фразы (длинные важнее — небольшой бонус за длину)
    for phrase, topic in phrases:
        if not phrase:
            continue
        if phrase in text:
            _bump(scores, topic, SCORE_PHRASE + min(len(phrase), 20))

    # 2) Биграммы
    for bigram in _bigrams(words):
        for phrase, topic in phrases:
            if not phrase:
                continue
            if bigram == phrase:
                _bump(scores, topic, SCORE_BIGRAM)
            elif len(phrase) >= 5 and bigram in phrase:
                _bump(scores, topic, SCORE_BIGRAM - 10)

    # 3) Синонимы
    for topic, syns in syn_map.items():
        for syn in syns:
            if syn in text or syn in words:
                _bump(scores, topic, SCORE_SYNONYM)
                break

    # 4) Корни / префиксы
    for topic, root_list in roots:
        for root in root_list:
            if not root:
                continue
            if any(w.startswith(root) for w in words):
                _bump(scores, topic, SCORE_ROOT)
                break

    # 5) Fuzzy: опечатка в слове vs корень (слово ≥ 4, Левенштейн ≤ 1)
    for word in words:
        if len(word) < 4:
            continue
        for topic, root_list in roots:
            for root in root_list:
                if len(root) < 4:
                    continue
                # сравниваем с корнем и с «корнем+хвост» той же длины
                candidates = {root}
                if len(word) >= len(root):
                    candidates.add(word[: len(root)])
                for cand in candidates:
                    if levenshtein(word[: max(len(root), len(cand))], root) <= 1:
                        # не дублировать, если уже точный префикс
                        if word.startswith(root):
                            continue
                        _bump(scores, topic, SCORE_FUZZY)
                        break
            else:
                continue
            break

    return scores


def find_topic(user_input: str, words: list[str] | None = None) -> str | None:
    """
    Умное определение темы: scoring, лучший балл побеждает.

    Порядок сигналов (по силе):
      точная фраза > биграмма > синоним > корень > fuzzy
    """
    text = (user_input or "").lower().strip()
    words = words if words is not None else text.split()
    words = [w for w in words if w]

    # Специальный случай «возраст» (как раньше)
    age_hints = (
        "когда ты родился", "когда родился", "когда создан",
        "дата создания", "когда тебя создали", "дата рождения",
        "когда ты появился", "когда появился",
    )
    if ("сколько" in words and "лет" in words) or any(h in text for h in age_hints):
        return "возраст"

    scores = score_topics(text, words)
    if not scores:
        return None

    # Лучшая тема; при ничьей — та, у кого больше «уверенных» сигналов
    # (уже заложено в сумму баллов)
    best_topic = max(scores.items(), key=lambda kv: (kv[1], len(kv[0])))
    topic, points = best_topic

    # Отсекаем совсем слабый fuzzy-шум (один fuzzy без других сигналов)
    if points < SCORE_ROOT and points < SCORE_FUZZY * 2:
        # один fuzzy (15) — принимаем; ноль — нет
        if points < SCORE_FUZZY:
            return None

    return topic


def find_mood(words: list[str]) -> str | None:
    for mood in sorted(MOOD_RESPONSES, key=len, reverse=True):
        if mood in words:
            return mood
    return None
