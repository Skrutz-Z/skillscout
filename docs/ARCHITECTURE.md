# Architecture

```
problem text
   │
   ▼
decompose.py ── rules, or LLM with validated JSON ──▶ [Chunk(text, actions, objects, keywords)]
   │
   ▼
search.py    ── BM25 per chunk (object terms full weight, action terms 0.5)
   │            squash x/(x+3); covered if >= 0.5
   ▼
finder.py    ── for each match:
   │             safety.scan(skill)   ──▶ score /10, verdict, findings with file:line
   │             install.install_steps(skill) ──▶ terminal lines, Claude prompt, warning
   ▼
web.py / cli.py   JSON API, one-page UI, terminal output
```

## Modules

| Module | Responsibility |
|---|---|
| `catalog.py` | `Skill` record. Loads a JSON catalog. Scans folders for `SKILL.md`, reading every text file into `content`. |
| `decompose.py` | Splits a problem into chunks with actions and objects. The LLM path returns the same structure. |
| `search.py` | BM25 index over skill metadata. Scores each chunk and combines the scores per skill. |
| `safety.py` | Regex rules with severity weights. Produces a score, verdict and findings. Applies the caps. |
| `install.py` | Builds terminal steps and the prompt to paste into Claude. Quotes paths with `shlex`. |
| `finder.py` | Combines the pieces. Falls back to a whole-problem query when no chunk matches. |
| `backend.py` | Optional Anthropic client, standard library only. |
| `web.py` | `ThreadingHTTPServer`. Serves the page and `POST /api/search`. Sends CSP and `nosniff` headers. |
| `cli.py` | `skill-finder` command: one-off search, `serve`, `--scan`, `--json`. |

## Scoring rules

- Start at 10. Subtract each matched rule's severity weight once: low 0.5, medium 1.5, high 3,
  critical 4.
- Any critical finding caps the score at 2.
- A skill whose files were not scanned is capped at 6.
- A score of 10 is only shown as "no known risky patterns in the files that were scanned".

## Security decisions

- Skill text is treated as untrusted. The tool reads it and never runs it.
- The web UI builds the DOM with `textContent`, so skill text cannot inject markup.
- The server binds to `127.0.0.1` by default and rejects bodies over 20 KB.
- Install commands quote paths with `shlex.quote`. Git URLs are quoted too.

## Scaling path

1. Replace `load_catalog` with a store that holds metadata for many sources (GitHub topics,
   registries, your own folders).
2. Move BM25 to a persistent inverted index (for example SQLite FTS5 or Tantivy) and add an
   embedding index for semantic matching.
3. Scan skills once, when they are indexed, and store the report. Re-scan when the content changes.
4. Put the search API behind a cache keyed by the normalized problem text.
