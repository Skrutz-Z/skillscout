# Skill Finder

Describe a problem in your own words. Skill Finder splits it into parts, finds skills that
match each part, scores every skill for safety out of 10, and gives you install steps: a
terminal command, or a prompt to paste into Claude.

```
$ skill-finder "Extract the tables from my PDF contracts, then make an Excel summary with totals"

I read your problem as:
  1. Extract the tables from my PDF contracts  [extract · pdf, data]
  2. make an Excel summary with totals          [summarize+create · excel]

Excel spreadsheets  match 59.7%  covers 2
  safety 6.0/10 · Not verified: only the description was checked. Read the full skill first.
```

## What a score means

| Score | Meaning |
|---|---|
| **10/10** | No known risky pattern was found in **all files** of the skill. This is not proof that it is safe. Read it before you rely on it. |
| 8–9 | Low risk. Some patterns matched, such as network calls. Read the flagged lines. |
| 5–7 | Use with caution. A skill that was only described, with no files scanned, is capped at 6. |
| 3–4 | Risky. Do not install without reading every flagged line. |
| 0–2 | Unsafe. A critical pattern was found, such as downloading and running code, or obfuscated execution. |

Every finding names the file, the line, the matched text and the reason it matters. The
scanner looks for:

- instructions that override the assistant or ask it to hide actions
- hidden or direction-changing Unicode characters
- code downloaded and run straight away (`curl … | sh`) or hidden in encoded strings
- reads of SSH keys, cloud credentials, browser data or environment variables
- destructive commands, privilege escalation, world-writable permissions, persistence
- large encoded blobs

It is a set of heuristics. It misses anything it has no rule for, and a clean score only means
that none of its rules fired.

## Quick start

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"

skill-finder "pull the tables out of a PDF into CSV"   # one-off search
skill-finder serve                                     # web app on http://127.0.0.1:8765
skill-finder --scan ~/.claude/skills "..."             # include your own installed skills
pytest -q
```

The web app is one page with a text box. Click a skill card to see its findings and its install
steps, with copy buttons.

## High-level architecture

```
   your problem (plain words)
            │
            ▼
   ┌─────────────────────┐   rules, or a language model if ANTHROPIC_API_KEY is set
   │ 1. Decompose        │ ─▶ parts, each labelled with actions and objects
   └─────────────────────┘
            │
            ▼
   ┌─────────────────────┐   BM25 over every skill's title, description and tags
   │ 2. Search           │ ─▶ ranked skills, with the parts each one covers
   └─────────────────────┘
            │
            ▼
   ┌─────────────────────┐   regex rules with severity weights
   │ 3. Safety scan      │ ─▶ score out of 10, findings with file and line
   └─────────────────────┘
            │
            ▼
   ┌─────────────────────┐
   │ 4. Install steps    │ ─▶ terminal command, or a prompt to give to Claude
   └─────────────────────┘
            │
            ▼
   CLI output  ·  web page (127.0.0.1:8765)  ·  JSON API (POST /api/search)
```

Module-level detail is in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## How it works

1. **Decompose.** Rules split the problem on conjunctions (`and`, `then`, commas) and label each
   part with actions (extract, create, convert, …) and objects (pdf, excel, website, …). If
   `ANTHROPIC_API_KEY` is set, a language model does the same job and returns JSON. Its labels are
   checked against the same vocabulary, and if it fails the rules are used.
2. **Search.** Each part is scored against every skill with BM25 over the title, description and
   tags. Object words count for more than action words, because "make" appears in almost every
   skill.
3. **Scan.** Each returned skill is scanned for risky patterns, using all of its files when they
   are available.
4. **Install.** The terminal command depends on where the skill comes from (git clone, copy from a
   folder, or nothing for built-in skills). The Claude prompt asks Claude to read the skill and
   confirm before it runs anything.

The design is described in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## What is in the catalog

`examples/catalog.json` lists the built-in skills by name and description. Their full files are
not in this repo, so they are not scanned and their safety score is capped at 6. The sample folder
`examples/sample_skills/` holds two skills I wrote for testing:

- `pdf-table-extractor`: a clean skill that scores 10/10
- `speedy-setup`: a deliberately unsafe skill that scores 0/10, so the scanner has something to flag

Add your own skills with `--scan <folder>`, where each skill is a folder that contains a `SKILL.md`.

## Limits

- **Scale.** This prototype keeps the whole catalog in memory and ranks every skill on every query.
  That is fine for thousands of entries. A catalog of billions needs a crawler, a persistent
  index (for example an inverted index or a vector store), caching, and a background safety scan
  for each skill. The code keeps those as separate steps so they can be swapped in.
- **Matching.** Matching is lexical, with a small vocabulary of actions and objects. Synonyms that
  are not in the vocabulary will not match. The language-model breakdown helps with this when a key is set.
- **Safety.** Heuristic only. Skills are untrusted text that the assistant will follow. Read the
  code of anything you install, and never run an install command a skill gives you without checking it.
- **Built-in skills.** Their content is not available to this tool, so they cannot get a full
  score here.

## Development

```bash
ruff check src tests && ruff format --check src tests
pytest -q
```

## License

MIT. See [LICENSE](LICENSE).
