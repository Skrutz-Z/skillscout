"""Command line.

skill-finder "pull tables out of a PDF then chart them"
skill-finder serve                  # opens the web app on http://127.0.0.1:8765
skill-finder --scan ~/.claude/skills "..."   # include skills from a folder
"""

from __future__ import annotations

import argparse
import json
import sys

from .catalog import scan_directory
from .finder import SkillFinder
from .web import make_server


def _print_result(payload: dict) -> None:
    if payload.get("note"):
        print(f"note: {payload['note']}")
    print(f"method: {payload['method']}")
    if payload["chunks"]:
        print("\nI read your problem as:")
        for c in payload["chunks"]:
            print(f"  {c['number']}. {c['text']}  [{c['intent']}]")
    if not payload["results"]:
        print("\nNo matching skills.")
        return
    for r in payload["results"]:
        s = r["safety"]
        covers = f" covers {', '.join(map(str, r['covers']))}" if r["covers"] else ""
        print(f"\n{r['title']}  match {r['match']}%{covers}")
        print(f"  safety {s['score']}/10 · {s['verdict']}")
        print(f"  scope: {s['scope']} · findings: {s['total_findings']}")
        for f in s["findings"]:
            print(f"    - [{f['severity']}] {f['title']} at {f['file']}:{f['line']}")
            print(f"        {f['snippet']}")
        print("  install (terminal):")
        for line in r["install"]["terminal"]:
            print(f"    {line}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="skill-finder")
    parser.add_argument("problem", nargs="*", help="describe your problem, or 'serve'")
    parser.add_argument("--scan", action="append", default=[], help="folder of SKILL.md skills")
    parser.add_argument("--json", action="store_true", help="print the raw JSON result")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)

    finder = SkillFinder.default()
    for folder in args.scan:
        finder.add_skills(scan_directory(folder))

    if args.problem == ["serve"]:
        server = make_server(finder, port=args.port)
        print(f"Skill Finder running at http://127.0.0.1:{args.port} (Ctrl+C to stop)")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0

    if not args.problem:
        if sys.stdin.isatty():
            parser.print_usage()
            return 2
        problem = sys.stdin.read()
    else:
        problem = " ".join(args.problem)

    payload = finder.search(problem)
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        _print_result(payload)
    return 0
