"""A small local web app: one page, one JSON endpoint, standard library only."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .finder import SkillFinder

MAX_BODY_BYTES = 20_000

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Skill Finder</title>
<style>
body{font-family:system-ui,sans-serif;max-width:960px;margin:2rem auto;padding:0 1rem;color:#1b1b1b}
textarea{width:100%;height:120px;font:inherit;padding:.6rem;box-sizing:border-box}
button{padding:.5rem 1.2rem;font:inherit;cursor:pointer}
.muted{color:#666;font-size:.9rem}
.chunk{display:inline-block;background:#eef3ff;border-radius:6px;padding:.25rem .6rem;margin:.2rem .2rem .2rem 0}
.card{border:1px solid #ddd;border-radius:8px;padding:1rem;margin:.8rem 0;cursor:pointer}
.card:hover{border-color:#999}
.badge{float:right;font-weight:600;padding:.2rem .7rem;border-radius:999px;color:#fff;margin-left:.5rem}
.s-good{background:#2e7d32}.s-mid{background:#f9a825;color:#222}.s-low{background:#ef6c00}
.s-bad{background:#c62828}.s-unk{background:#607d8b}
.details{display:none;margin-top:.8rem;border-top:1px solid #eee;padding-top:.8rem}
.card.open .details{display:block}
pre{background:#f5f5f5;padding:.6rem;overflow:auto;white-space:pre-wrap;word-break:break-word}
.finding{border-left:4px solid #c62828;padding:.3rem .7rem;margin:.5rem 0}
.sev{font-size:.8rem;text-transform:uppercase;color:#666}
.copy{font-size:.85rem;margin:.3rem 0}
</style></head><body>
<h1>Skill Finder</h1>
<p class="muted">Describe your problem in your own words. The app breaks it into parts, finds matching skills, and scores each one for safety out of 10. A 10 means no known risky patterns were found in the files that were scanned. It is not a guarantee, so read anything you install.</p>
<textarea id="q" placeholder="e.g. Pull the tables out of my PDF contracts, then make an Excel summary with totals"></textarea>
<p><button id="go">Find skills</button> <span id="status" class="muted"></span></p>
<div id="chunks"></div>
<div id="results"></div>
<script>
const $ = (id) => document.getElementById(id);
function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}
function badgeClass(s) {
  if (!s.reviewed && s.score <= 6) return "s-unk";
  if (s.score >= 8) return "s-good";
  if (s.score >= 5) return "s-mid";
  if (s.score >= 3) return "s-low";
  return "s-bad";
}
function copyButton(text) {
  const b = el("button", "copy", "Copy");
  b.onclick = (ev) => {
    ev.stopPropagation();
    navigator.clipboard.writeText(text).then(() => { b.textContent = "Copied"; });
  };
  return b;
}
function codeBlock(label, text) {
  const wrap = el("div");
  wrap.appendChild(el("div", "muted", label));
  wrap.appendChild(el("pre", "", text));
  wrap.appendChild(copyButton(text));
  return wrap;
}
function renderChunks(chunks) {
  const box = $("chunks");
  box.replaceChildren();
  if (!chunks.length) return;
  box.appendChild(el("div", "muted", "I read your problem as:"));
  for (const c of chunks) {
    box.appendChild(el("span", "chunk", `${c.number}. ${c.text}  (${c.intent})`));
  }
}
function renderResults(data) {
  const box = $("results");
  box.replaceChildren();
  if (data.note) box.appendChild(el("p", "muted", data.note));
  for (const r of data.results) {
    const card = el("div", "card");
    const s = r.safety;
    const badge = el("span", "badge " + badgeClass(s), `Safety ${s.score}/10`);
    card.appendChild(badge);
    card.appendChild(el("strong", "", r.title));
    card.appendChild(el("div", "muted",
      `Match ${r.match}%` + (r.covers.length ? ` · covers part${r.covers.length > 1 ? "s" : ""} ${r.covers.join(", ")}` : "") + ` · ${r.source}`));
    card.appendChild(el("p", "", r.description));

    const details = el("div", "details");
    details.appendChild(el("p", "", s.verdict));
    details.appendChild(el("div", "muted", `Scope: ${s.scope}. Findings: ${s.total_findings}.`));
    for (const f of s.findings) {
      const item = el("div", "finding");
      item.appendChild(el("div", "sev", `${f.severity} · ${f.file}:${f.line}`));
      item.appendChild(el("strong", "", f.title));
      item.appendChild(el("pre", "", f.snippet));
      item.appendChild(el("div", "", f.why));
      details.appendChild(item);
    }
    details.appendChild(el("p", "muted", r.install.warning));
    details.appendChild(codeBlock("Terminal", r.install.terminal.join("\\n")));
    details.appendChild(codeBlock("Or give this to Claude", r.install.give_to_claude));

    card.appendChild(details);
    card.onclick = () => card.classList.toggle("open");
    box.appendChild(card);
  }
  if (!data.results.length && !data.note) box.appendChild(el("p", "muted", "No skills matched."));
}
async function run() {
  const query = $("q").value.trim();
  if (!query) return;
  $("status").textContent = "Searching...";
  try {
    const res = await fetch("/api/search", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ query }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Request failed");
    renderChunks(data.chunks);
    renderResults(data);
    $("status").textContent = `Method: ${data.method}`;
  } catch (err) {
    $("status").textContent = "Error: " + err.message;
  }
}
$("go").onclick = run;
$("q").addEventListener("keydown", (ev) => { if (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey)) run(); });
</script></body></html>
"""


class _Handler(BaseHTTPRequestHandler):
    server_version = "SkillFinder/0.1"

    def do_GET(self) -> None:
        if self.path in ("/", "/index.html"):
            self._send(200, "text/html; charset=utf-8", PAGE.encode("utf-8"))
        else:
            self._send_json(404, {"error": "not found"})

    def do_POST(self) -> None:
        if self.path != "/api/search":
            self._send_json(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("content-length", "0"))
        except ValueError:
            length = -1
        if length < 0 or length > MAX_BODY_BYTES:
            self._send_json(413, {"error": "request too large"})
            return
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._send_json(400, {"error": "body must be JSON"})
            return
        query = body.get("query", "") if isinstance(body, dict) else ""
        if not isinstance(query, str) or not query.strip():
            self._send_json(400, {"error": "query is required"})
            return
        self._send_json(200, self.server.finder.search(query))  # type: ignore[attr-defined]

    def _send_json(self, status: int, data: dict) -> None:
        self._send(status, "application/json", json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def _send(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("content-type", content_type)
        self.send_header("content-length", str(len(body)))
        self.send_header("x-content-type-options", "nosniff")
        self.send_header("content-security-policy", "default-src 'self' 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:  # keep the terminal quiet
        return


def make_server(
    finder: SkillFinder, host: str = "127.0.0.1", port: int = 8765
) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((host, port), _Handler)
    server.finder = finder  # type: ignore[attr-defined]
    return server
