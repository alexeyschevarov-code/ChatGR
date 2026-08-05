"""Нечёткое сопоставление слов для find_topic (консоль ChatGR 0.7.x)."""
from __future__ import annotations


def levenshtein(a: str, b: str) -> int:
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
            ins = cur[j - 1] + 1
            delete = prev[j] + 1
            sub = prev[j - 1] + (ca != cb)
            cur.append(min(ins, delete, sub))
        prev = cur
    return prev[-1]


def fuzzy_match_word(word: str, candidates: list[str], max_dist: int = 1) -> str | None:
    """Возвращает кандидата при расстоянии ≤ max_dist (для слов длиной ≥ 4)."""
    if not word or len(word) < 4:
        return None
    best = None
    best_d = max_dist + 1
    for c in candidates:
        if abs(len(c) - len(word)) > max_dist:
            continue
        d = levenshtein(word, c)
        if d < best_d and d <= max_dist:
            best_d = d
            best = c
    return best


def fuzzy_topic_from_words(words: list[str], root_map: list[tuple[str, list[str]]]) -> str | None:
    """
    root_map: [(topic, [root1, root2, ...]), ...]
    Сравнивает каждое слово с корнями (корень ≥ 4 символов).
    """
    for word in words:
        if len(word) < 4:
            continue
        for topic, roots in root_map:
            for root in roots:
                if len(root) < 4:
                    continue
                # префикс как раньше
                if word.startswith(root) or root.startswith(word[: max(4, len(root) - 1)]):
                    return topic
                # опечатка
                if levenshtein(word[: len(root) + 1], root) <= 1 and len(root) >= 4:
                    return topic
                if len(word) >= 4 and levenshtein(word, root) <= 1:
                    return topic
    return None
