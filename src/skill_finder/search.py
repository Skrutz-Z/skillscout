"""Rank skills against each chunk of a problem with BM25."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from .catalog import Skill
from .decompose import ACTIONS, OBJECTS, Chunk, keywords_of

K1 = 1.5
B = 0.75
# Raw BM25 scores are squashed with x / (x + SATURATION) so a single weak hit cannot
# look like a strong match. A chunk counts as "covered" when its squashed score is >= 0.5.
SATURATION = 3.0


def _stem(token: str) -> str:
    return token[:-1] if len(token) > 3 and token.endswith("s") else token


def tokens(text: str) -> list[str]:
    return [_stem(t) for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in ("a", "an")]


ACTION_WEIGHT = 0.5  # action words are generic ("make", "create"), so they count for less


def expand_chunk(chunk: Chunk) -> tuple[list[str], list[str]]:
    """Query terms for a chunk, split into (primary, action) groups.

    Primary terms are the chunk's own words and the object labels. Action terms are the
    synonyms of the action labels, which are weighted lower because they are generic.
    """
    primary = list(chunk.keywords)
    for obj in chunk.objects:
        primary.append(obj)
        primary += tokens(" ".join(OBJECTS[obj]))
    actions: list[str] = []
    for action in chunk.actions:
        actions.append(action)
        actions += tokens(" ".join(ACTIONS[action]))
    return [_stem(t) for t in primary], [_stem(t) for t in actions]


@dataclass(frozen=True)
class Match:
    skill: Skill
    score: float  # 0-100: average strength across the chunks of the problem
    covers: list[int]  # indices of the chunks this skill matches well


class SkillIndex:
    def __init__(self, skills: list[Skill]) -> None:
        self.skills = list(skills)
        self._docs = [
            tokens(f"{s.title} {s.id} {s.description} {' '.join(s.tags)}") for s in self.skills
        ]
        self._tf = [Counter(doc) for doc in self._docs]
        self._lengths = [len(doc) for doc in self._docs]
        self._avg = (sum(self._lengths) / len(self._lengths)) if self._lengths else 1.0
        self._df: Counter[str] = Counter()
        for doc in self._docs:
            self._df.update(set(doc))
        self._n = len(self._docs)

    def _bm25(self, query: list[str]) -> list[float]:
        scores = [0.0] * self._n
        for term in set(query):
            df = self._df.get(term, 0)
            if not df:
                continue
            idf = math.log(1 + (self._n - df + 0.5) / (df + 0.5))
            for i, tf in enumerate(self._tf):
                freq = tf.get(term, 0)
                if freq:
                    norm = 1 - B + B * self._lengths[i] / self._avg
                    scores[i] += idf * freq * (K1 + 1) / (freq + K1 * norm)
        return scores

    def search(self, chunks: list[Chunk], limit: int = 10) -> list[Match]:
        if not chunks or not self._n:
            return []
        per_chunk = []
        for chunk in chunks:
            primary, actions = expand_chunk(chunk)
            p_raw = self._bm25(primary)
            a_raw = self._bm25(actions)
            combined = [p + ACTION_WEIGHT * a for p, a in zip(p_raw, a_raw, strict=True)]
            per_chunk.append([x / (x + SATURATION) if x > 0 else 0.0 for x in combined])

        matches = []
        for i, skill in enumerate(self.skills):
            strengths = [per_chunk[c][i] for c in range(len(chunks))]
            total = sum(strengths)
            if total <= 0:
                continue
            covers = [c for c, s in enumerate(strengths) if s >= 0.5]
            matches.append(Match(skill, round(100 * total / len(chunks), 1), covers))
        matches.sort(key=lambda m: (-m.score, m.skill.id))
        return matches[:limit]


def fallback_query(problem: str) -> list[Chunk]:
    """A single chunk built from the whole problem, used when nothing else matches."""
    return [Chunk(problem, keywords=keywords_of(problem))]
