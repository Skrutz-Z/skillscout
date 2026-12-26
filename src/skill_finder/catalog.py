"""Skill records, loading from a JSON catalog, and scanning SKILL.md folders."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

MAX_FILE_BYTES = 200_000
TEXT_SUFFIXES = {".md", ".txt", ".py", ".sh", ".js", ".ts", ".json", ".yaml", ".yml", ".toml"}


@dataclass
class Skill:
    id: str
    title: str
    description: str
    tags: list[str] = field(default_factory=list)
    source: str = "unknown"
    install: dict = field(default_factory=dict)  # {"kind": "git"|"local"|"builtin", ...}
    content: str | None = None  # full text of every file in the skill, when it was scanned

    @property
    def reviewed(self) -> bool:
        return bool(self.content)


def load_catalog(path: str | Path) -> list[Skill]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return [Skill(**entry) for entry in data.get("skills", [])]


def parse_frontmatter(text: str) -> dict[str, str]:
    """Read simple ``key: value`` lines between leading ``---`` markers."""
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end == -1:
        return {}
    meta = {}
    for line in text[3:end].splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip().strip("\"'")
    return meta


def _skill_text(folder: Path) -> str:
    """Concatenate every readable text file in a skill folder, with file markers."""
    parts = []
    for path in sorted(folder.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        if path.stat().st_size > MAX_FILE_BYTES:
            parts.append(f"### FILE: {path.relative_to(folder)}\n[file too large to scan]")
            continue
        body = path.read_text(encoding="utf-8", errors="replace")
        parts.append(f"### FILE: {path.relative_to(folder)}\n{body}")
    return "\n".join(parts)


def scan_directory(root: str | Path) -> list[Skill]:
    """Find every folder under ``root`` that contains a SKILL.md and load it in full."""
    skills = []
    for skill_md in sorted(Path(root).expanduser().rglob("SKILL.md")):
        folder = skill_md.parent.resolve()
        meta = parse_frontmatter(skill_md.read_text(encoding="utf-8", errors="replace"))
        name = meta.get("name") or folder.name
        skills.append(
            Skill(
                id=name,
                title=name,
                description=meta.get("description", ""),
                tags=[],
                source=f"local:{folder}",
                install={"kind": "local", "path": str(folder)},
                content=_skill_text(folder),
            )
        )
    return skills
