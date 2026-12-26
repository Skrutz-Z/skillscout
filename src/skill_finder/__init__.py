"""Skill Finder: describe a problem, get matching skills with safety scores and install steps."""

from .catalog import Skill, load_catalog, scan_directory
from .decompose import Chunk, decompose, decompose_with_llm
from .finder import SkillFinder
from .install import install_steps
from .safety import SafetyReport, scan
from .search import SkillIndex

__all__ = [
    "Chunk",
    "SafetyReport",
    "Skill",
    "SkillFinder",
    "SkillIndex",
    "decompose",
    "decompose_with_llm",
    "install_steps",
    "load_catalog",
    "scan",
    "scan_directory",
]
__version__ = "0.1.0"
