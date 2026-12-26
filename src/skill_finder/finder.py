"""Glue: problem text in, chunks, ranked skills with safety and install data out."""

from __future__ import annotations

from pathlib import Path

from .backend import backend_from_env
from .catalog import Skill, load_catalog, scan_directory
from .decompose import Chunk, decompose, decompose_with_llm
from .install import install_steps
from .safety import scan
from .search import SkillIndex, fallback_query

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CATALOG = ROOT / "examples" / "catalog.json"
DEFAULT_SAMPLES = ROOT / "examples" / "sample_skills"
MAX_QUERY_CHARS = 4000


class SkillFinder:
    def __init__(self, skills: list[Skill], backend=None) -> None:
        self.skills = skills
        self.backend = backend
        self.index = SkillIndex(skills)

    @classmethod
    def default(cls, backend=None) -> SkillFinder:
        skills = load_catalog(DEFAULT_CATALOG)
        if DEFAULT_SAMPLES.exists():
            skills += scan_directory(DEFAULT_SAMPLES)
        return cls(skills, backend=backend or backend_from_env())

    def add_skills(self, skills: list[Skill]) -> int:
        """Add skills, skipping any already loaded from the same source. Returns the count added."""
        known = {(s.id, s.source) for s in self.skills}
        fresh = [s for s in skills if (s.id, s.source) not in known]
        self.skills.extend(fresh)
        self.index = SkillIndex(self.skills)
        return len(fresh)

    def search(self, problem: str, limit: int = 10) -> dict:
        problem = problem.strip()[:MAX_QUERY_CHARS]
        if not problem:
            return {
                "query": "",
                "method": "none",
                "note": "Describe your problem first.",
                "chunks": [],
                "results": [],
            }

        method, note = "rules", None
        chunks: list[Chunk] | None = None
        if self.backend is not None:
            try:
                chunks = decompose_with_llm(problem, self.backend)
                method = "language model"
            except Exception as exc:  # any failure falls back to the rules
                note = f"Language-model breakdown failed ({exc}); used rules instead."
        if chunks is None:
            chunks = decompose(problem)

        matches = self.index.search(chunks, limit)
        if not matches:
            matches = self.index.search(fallback_query(problem), limit)
        if not matches:
            note = (note + " " if note else "") + "No matching skills. Try other words."

        return {
            "query": problem,
            "method": method,
            "note": note,
            "chunks": [
                {"number": i + 1, "text": c.text, "intent": c.intent} for i, c in enumerate(chunks)
            ],
            "results": [self._result(m.skill, m.score, m.covers) for m in matches],
        }

    def _result(self, skill: Skill, score: float, covers: list[int]) -> dict:
        report = scan(skill)
        return {
            "id": skill.id,
            "title": skill.title,
            "description": skill.description,
            "source": skill.source,
            "match": score,
            "covers": [c + 1 for c in covers],
            "safety": report.to_dict(),
            "install": install_steps(skill),
        }
