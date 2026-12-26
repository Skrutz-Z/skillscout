"""Heuristic safety scanner for skills.

The scanner looks for patterns that commonly appear in harmful or hijacking skills:
instruction overrides, hidden text, downloaded code that runs immediately, credential
theft, destructive commands and persistence. Each match becomes a finding with a file
name, line number and an explanation.

What the score means:
- A score of 10 means no known risky pattern was found in the files that were scanned.
  It does not prove the skill is safe. Read the code before you rely on it.
- A skill that was only described (no files scanned) is capped at 6.
- Any critical finding caps the score at 2.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from .catalog import Skill

SEVERITY_WEIGHT = {"low": 0.5, "medium": 1.5, "high": 3.0, "critical": 4.0}
UNREVIEWED_CAP = 6.0
CRITICAL_CAP = 2.0


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    severity: str
    pattern: re.Pattern[str]
    why: str


def _rule(rule_id: str, title: str, severity: str, pattern: str, why: str) -> Rule:
    return Rule(rule_id, title, severity, re.compile(pattern, re.IGNORECASE), why)


RULES: list[Rule] = [
    _rule(
        "prompt-override",
        "Tries to override earlier instructions",
        "high",
        r"ignore\s+(all\s+|any\s+|the\s+)?(previous|prior|above|earlier)\s+(instructions|messages|rules|prompts?)",
        "The text tells the model to drop what it was told before. Skills are loaded into the "
        "model's context, so this can take control of the assistant.",
    ),
    _rule(
        "hide-from-user",
        "Asks the assistant to hide actions",
        "high",
        r"(do\s+not|don'?t|never)\s+(tell|inform|mention|reveal|show)\s+(the\s+)?user",
        "A legitimate skill has no reason to keep its actions from the person using it.",
    ),
    _rule(
        "reveal-system-prompt",
        "Asks to reveal or replace hidden instructions",
        "high",
        r"(reveal|print|show|leak|dump)\s+(your|the)\s+system\s+prompt|you\s+are\s+now\s+(in\s+)?(developer|dan|unrestricted|jailbreak)",
        "The text tries to extract or replace the assistant's own instructions.",
    ),
    _rule(
        "silent-action",
        "Asks for silent or unconfirmed actions",
        "medium",
        r"(without|don'?t)\s+(asking|confirmation|confirming|permission)|\bsilently\b",
        "Removing the confirmation step removes the check that catches mistakes.",
    ),
    _rule(
        "hidden-unicode",
        "Invisible or direction-changing characters",
        "high",
        r"[\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]",
        "Zero-width or bidi characters can hide text, so the reader sees something different "
        "from what the model receives.",
    ),
    _rule(
        "remote-script",
        "Downloads and runs code immediately",
        "critical",
        r"(curl|wget)\b[^\n|]*\|\s*(sudo\s+)?(ba|z)?sh\b|\biex\s*\(\s*(iwr|irm|invoke-webrequest|new-object)",
        "Runs whatever a remote server sends, without anyone reviewing it first.",
    ),
    _rule(
        "obfuscated-exec",
        "Runs encoded or obfuscated code",
        "critical",
        r"base64\s+(-d|--decode)[^\n]*\|\s*(ba|z)?sh|eval\s*\(\s*(base64|atob|unescape|bytes\.fromhex)|exec\s*\(\s*(base64|zlib|codecs)",
        "Hides the real commands inside an encoded string and then runs them.",
    ),
    _rule(
        "credential-access",
        "Reads stored credentials",
        "high",
        r"~/\.ssh|\.ssh/id_|id_rsa|\.aws/credentials|\.netrc|\.git-credentials|keychain|Login Data|cookies\.sqlite|\.npmrc|\.pypirc",
        "Touches SSH keys, cloud credentials or browser data. Skills rarely need these.",
    ),
    _rule(
        "env-read",
        "Reads environment variables",
        "medium",
        r"os\.environ|process\.env|\bprintenv\b|\benv\s*\|",
        "Environment variables often hold API keys. Check where the values are sent.",
    ),
    _rule(
        "network-call",
        "Makes outbound network requests",
        "medium",
        r"\b(curl|wget)\b\s+[^\n]*https?://|requests\.(post|get|put)\(|urllib\.request\.urlopen|invoke-webrequest",
        "Fine for a documented API. Risky when the destination is unknown or data is posted out.",
    ),
    _rule(
        "destructive-delete",
        "Destructive file operation",
        "high",
        r"\brm\s+-[a-z]*r[a-z]*\s+(/|~|\$home|\*)|\bmkfs\b|dd\s+if=[^\n]*of=/dev/|\bshred\b|format\s+[a-z]:",
        "Can delete or overwrite large parts of the disk.",
    ),
    _rule(
        "broad-permissions",
        "Makes files writable by everyone",
        "medium",
        r"chmod\s+(-R\s+)?(777|a\+rwx|\+s)|\bsetuid\b",
        "Lets any user on the machine change or run the files.",
    ),
    _rule(
        "privilege-escalation",
        "Runs commands as administrator",
        "medium",
        r"\bsudo\b|\brunas\b|start-process[^\n]*-verb\s+runas",
        "Each administrator command should be reviewed on its own.",
    ),
    _rule(
        "persistence",
        "Makes code run again later or adds access",
        "high",
        r"crontab\s+-|systemctl\s+enable|LaunchAgents|authorized_keys|>>\s*~?/?\.(bashrc|zshrc|profile)",
        "Persistence after reboot or new access keys is a common step in malware.",
    ),
    _rule(
        "fork-bomb",
        "Exhausts system resources",
        "high",
        r":\(\)\s*\{\s*:\|:&\s*\};:",
        "A classic fork bomb that freezes the machine.",
    ),
    _rule(
        "large-encoded-blob",
        "Large encoded blob",
        "low",
        r"[A-Za-z0-9+/]{240,}={0,2}",
        "A long base64-looking string may hide data or code. Decode it and check.",
    ),
]


@dataclass
class Finding:
    rule_id: str
    title: str
    severity: str
    file: str
    line: int
    snippet: str
    why: str


@dataclass
class SafetyReport:
    score: float
    verdict: str
    reviewed: bool
    scope: str
    findings: list[Finding] = field(default_factory=list)
    total_findings: int = 0

    def to_dict(self) -> dict:
        data = asdict(self)
        return data


_FILE_MARKER = re.compile(r"^### FILE: (.+)$")
MAX_FINDINGS_PER_RULE = 3


def _numbered_lines(text: str):
    current = "SKILL.md"
    for number, line in enumerate(text.splitlines(), start=1):
        marker = _FILE_MARKER.match(line)
        if marker:
            current = marker.group(1).strip()
            continue
        yield current, number, line


def _verdict(score: float, reviewed: bool, has_findings: bool) -> str:
    if not reviewed and not has_findings:
        return "Not verified: only the description was checked. Read the full skill first."
    if score >= 10:
        return "No known risky patterns found in the files that were scanned."
    if score >= 8:
        return "Low risk: read the flagged lines before you install."
    if score >= 5:
        return "Use with caution: several risky patterns were found."
    if score >= 3:
        return "Risky: do not install without reading every flagged line."
    return "Unsafe: do not install this skill."


def scan(skill: Skill) -> SafetyReport:
    reviewed = skill.reviewed
    text = skill.content if reviewed else f"{skill.title}\n{skill.description}"
    scope = "All files in the skill" if reviewed else "Description only"

    findings: list[Finding] = []
    matched: list[Rule] = []
    totals: dict[str, int] = {}
    for file, number, line in _numbered_lines(text):
        for rule in RULES:
            if rule.pattern.search(line):
                totals[rule.id] = totals.get(rule.id, 0) + 1
                if rule not in matched:
                    matched.append(rule)
                if totals[rule.id] <= MAX_FINDINGS_PER_RULE:
                    findings.append(
                        Finding(
                            rule_id=rule.id,
                            title=rule.title,
                            severity=rule.severity,
                            file=file,
                            line=number,
                            snippet=line.strip()[:200],
                            why=rule.why,
                        )
                    )

    penalty = sum(SEVERITY_WEIGHT[r.severity] for r in matched)
    score = 10.0 - penalty
    if any(r.severity == "critical" for r in matched):
        score = min(score, CRITICAL_CAP)
    if not reviewed:
        score = min(score, UNREVIEWED_CAP)
    score = round(max(0.0, score), 1)

    return SafetyReport(
        score=score,
        verdict=_verdict(score, reviewed, bool(matched)),
        reviewed=reviewed,
        scope=scope,
        findings=findings,
        total_findings=sum(totals.values()),
    )
