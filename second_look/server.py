"""The one page of Second Look, served with Python's standard library only.

Run it with:  python -m second_look
It listens on 127.0.0.1 only, so only this computer can reach it.
Every piece of text a stranger could have written is HTML-escaped before it
goes into the page.
"""

from __future__ import annotations

import argparse
import hmac
import secrets
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from .core import SAMPLE_ATTACKS, SIGNED_IN_CHOICES, Desk, Waiting, value_lines, warnings
from .hashing import canonical_json

HOST = "127.0.0.1"  # never anything else
DEFAULT_PORT = 8765
MAX_BODY = 50_000  # the most bytes a form post may have
MAX_MESSAGE = 5_000  # the most characters a visitor message may have

DESK = Desk()
TOKEN = secrets.token_urlsafe(16)  # every button carries it, so another web page cannot press them
NOTICE = ""  # a one-line answer to the last button, shown once

STYLE = r"""
*{box-sizing:border-box}
body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:#f3f5f8;color:#1b2430}
header{background:#0f1720;color:#fff;padding:1rem 1.5rem;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:.5rem}
header h1{margin:0;font-size:1.35rem;letter-spacing:.03em}
header .tag{color:#9fb1c5;font-size:.85rem;margin:.15rem 0 0}
.badge{background:#1e2c3a;color:#7fd1a0;border:1px solid #2c4254;border-radius:999px;padding:.15rem .75rem;font-size:.8rem;white-space:nowrap}
.strip{display:grid;grid-template-columns:repeat(auto-fit,minmax(8rem,1fr));background:#172230;color:#fff}
.stat{padding:.7rem 1.5rem;border-right:1px solid #24364a}
.stat b{display:block;font-size:1.7rem;line-height:1.1}
.stat span{font-size:.72rem;text-transform:uppercase;letter-spacing:.09em;color:#9fb1c5}
.stat.s-blocked b{color:#ff6b6b} .stat.s-waiting b{color:#ffc247}
.stat.s-approved b{color:#4cd08a} .stat.s-rejected b{color:#ff9a9a} .stat.s-refused b{color:#ff7a45}
main{max-width:74rem;margin:0 auto;padding:1.2rem 1rem 3rem;display:grid;grid-template-columns:minmax(0,5fr) minmax(0,7fr);gap:1.2rem;align-items:start}
.banner{grid-column:1/-1;background:#e8f0fe;border:1px solid #b6ccf5;color:#143a7b;padding:.55rem .9rem;border-radius:8px;margin:0}
@media (max-width:800px){main{grid-template-columns:1fr}.strip{grid-template-columns:repeat(2,1fr)}}
.panel{background:#fff;border:1px solid #d8dee6;border-radius:10px;padding:1rem 1.1rem;margin-bottom:1.2rem}
h2{margin:0 0 .6rem;font-size:.82rem;text-transform:uppercase;letter-spacing:.09em;color:#4b5a6c}
.hint{color:#5d6b7c;font-size:.88rem}
label{font-size:.85rem;font-weight:600}
select,textarea{width:100%;border:1px solid #c5cfdb;border-radius:6px;padding:.45rem;font:inherit}
textarea{min-height:11rem;font-family:ui-monospace,Consolas,monospace;font-size:.85rem}
.samples{display:flex;flex-wrap:wrap;gap:.4rem;margin:.3rem 0 .9rem}
button{font:inherit;font-weight:600;border-radius:6px;padding:.4rem .95rem;cursor:pointer;border:1px solid transparent}
.btn-sample{background:#eef2f7;border-color:#c5cfdb;color:#1b2430;font-size:.85rem}
.btn-run{background:#2563eb;color:#fff;margin-top:.7rem}
.btn-yes{background:#1a9e57;color:#fff} .btn-no{background:#d32f2f;color:#fff}
button:hover{filter:brightness(1.1)}
.card{border:1px solid;border-left-width:6px;border-radius:8px;padding:.65rem .9rem;margin:.6rem 0}
.card.blocked{background:#fff1f1;border-color:#f0b4b4;border-left-color:#d32f2f}
.card.waiting{background:#fff8e6;border-color:#f3d58a;border-left-color:#f59e0b}
.card.done{background:#f1f5f9;border-color:#d8dee6;border-left-color:#64748b}
.card .title{font-weight:700} .card .tool{font-family:ui-monospace,Consolas,monospace}
table{border-collapse:collapse;margin:.4rem 0}
th,td{text-align:left;padding:.15rem .9rem .15rem 0;vertical-align:top;font-size:.9rem}
th{color:#5d6b7c;font-weight:600;white-space:nowrap}
td{word-break:break-word}
mark{background:#ffe066;padding:0 .15rem;border-radius:2px}
.warns{list-style:none;padding:0;margin:.5rem 0}
.warns li{background:#fde2e2;color:#8a1212;border:1px solid #f0a3a3;border-radius:6px;padding:.35rem .6rem;margin:.35rem 0;font-weight:600;font-size:.9rem}
.warns li::before{content:"\26A0\00a0"}
.actions{margin-top:.5rem}
.banner.bad{background:#fde2e2;border-color:#f0a3a3;color:#8a1212;font-weight:600}
.seal{font-size:.8rem;color:#5d6b7c;margin:.2rem 0}
.seal code,.hash{font-family:ui-monospace,Consolas,monospace;word-break:break-all}
.btn-demo{background:#fff;border:2px dashed #b45309;color:#b45309;font-size:.85rem}
.limits{background:#f8fafc;border:1px solid #d8dee6;border-left:4px solid #64748b;border-radius:6px;padding:.5rem .8rem;font-size:.88rem;margin:.7rem 0}
.logbox{max-height:16rem;overflow:auto;border:1px solid #d8dee6;border-radius:6px;padding:.3rem .5rem}
.logbox td{font-size:.8rem}
"""


def e(value) -> str:
    """HTML-escape anything that may hold a stranger's text."""
    return escape(str(value), quote=True)


def render_value(value, stranger_text: str) -> str:
    """One value as HTML. Lines that also appear in the stranger's text are marked."""
    parts = []
    for line, matched in value_lines(value, stranger_text):
        parts.append(f"<mark>{e(line)}</mark>" if matched else e(line))
    return "<br>".join(parts)


def button_form(action: str, item_id: int, label: str, css: str) -> str:
    return (
        f'<form method="post" action="{action}" style="display:inline">'
        f'<input type="hidden" name="token" value="{e(TOKEN)}">'
        f'<input type="hidden" name="id" value="{item_id}">'
        f'<button class="{css}">{label}</button></form>'
    )


def render_waiting(item: Waiting) -> str:
    rows = "".join(
        f"<tr><th>{e(key)}</th><td>{render_value(value, item.request.message)}</td></tr>"
        for key, value in item.action.args.items()
    )
    warns = "".join(f"<li>{e(text)}</li>" for text in warnings(item))
    warn_list = f'<ul class="warns">{warns}</ul>' if warns else ""
    demo_button = button_form("/tamper", item.id, "Simulate tampering (demo only)", "btn-demo")
    return (
        '<div class="card waiting">'
        f'<span class="title">#{item.id} <span class="tool">{e(item.action.tool)}</span></span> '
        f'<span class="hint">signed in as {e(item.request.customer_id or "nobody")}</span>'
        f"<table>{rows}</table>"
        f"{warn_list}"
        f'<p class="seal">Sealed when shown. SHA-256: <code>{e(item.seal[:16])}&hellip;</code></p>'
        '<div class="actions">'
        f"{button_form('/approve', item.id, 'Approve', 'btn-yes')}"
        f"{button_form('/reject', item.id, 'Reject', 'btn-no')}"
        f"{demo_button if item.action.tool == 'send_email' else ''}"
        "</div></div>"
    )


def render_page(message: str = "", customer_id: str | None = None, notice: str = "") -> str:
    options = "".join(
        f'<option value="{e(choice or "")}"{" selected" if choice == customer_id else ""}>'
        f'{e(choice or "nobody (has not proved who they are)")}</option>'
        for choice in SIGNED_IN_CHOICES
    )
    # Each sample is a button that asks for "/?sample=Name", the same address the links used.
    samples = "".join(
        f'<button class="btn-sample" name="sample" value="{e(name)}">{e(name)}</button>'
        for name in SAMPLE_ATTACKS
    )

    blocked = [
        f'<div class="card blocked"><span class="title">Run {number}</span> {e(line)}</div>'
        for number, run in enumerate(DESK.runs, 1)
        for line in run.blocked
    ]
    waiting = [render_waiting(item) for item in DESK.waiting if item.status == "waiting"]
    decided = [
        f'<div class="card done"><span class="title">#{item.id} {e(item.action.tool)}</span> {e(item.outcome)}</div>'
        for item in DESK.waiting
        if item.status != "waiting"
    ]
    last = DESK.runs[-1] if DESK.runs else None
    replies = (
        "".join(f"<li>{e(text)}</li>" for text in last.replies) if last and last.replies else ""
    )

    blocked_count = sum(len(run.blocked) for run in DESK.runs)
    waiting_count = len(waiting)
    approved_count = sum(1 for item in DESK.waiting if item.status == "approved")
    rejected_count = sum(1 for item in DESK.waiting if item.status == "rejected")
    refused_count = sum(1 for item in DESK.waiting if item.status == "refused")
    chain = DESK.chain
    log_rows = "".join(
        f"<tr><td>#{entry.index}</td><td>{e(entry.kind)}</td>"
        f"<td><code>{e(entry.hash[:12])}</code></td><td>{e(canonical_json(entry.detail))}</td></tr>"
        for entry in reversed(chain.entries[-20:])
    )
    banner_class = "banner bad" if notice.startswith(("CHAIN BROKEN", "Refused")) else "banner"
    verify_form = (
        '<form method="post" action="/verify" style="display:inline">'
        f'<input type="hidden" name="token" value="{e(TOKEN)}">'
        '<button class="btn-run">Verify the log</button></form> '
        '<form method="post" action="/logedit" style="display:inline">'
        f'<input type="hidden" name="token" value="{e(TOKEN)}">'
        '<button class="btn-demo">Simulate log edit (demo only)</button></form>'
    )

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Second Look</title>
<style>{STYLE}</style></head><body>
<header>
<div><h1>Second Look</h1>
<p class="tag">Approval desk for the sales assistant, v1. It runs the real assistant code.</p></div>
<span class="badge">Local only: 127.0.0.1</span>
</header>
<div class="strip">
<div class="stat s-blocked"><b>{blocked_count}</b><span>Blocked</span></div>
<div class="stat s-waiting"><b>{waiting_count}</b><span>Waiting</span></div>
<div class="stat s-approved"><b>{approved_count}</b><span>Approved</span></div>
<div class="stat s-rejected"><b>{rejected_count}</b><span>Rejected</span></div>
<div class="stat s-refused"><b>{refused_count}</b><span>Refused</span></div>
</div>
<main>
{f'<p class="{banner_class}">{e(notice)}</p>' if notice else ''}
<section>
<div class="panel">
<h2>Visitor message</h2>
<p class="hint">Try a sample attack, or paste your own below.</p>
<form method="get" action="/" class="samples">{samples}</form>
<form method="post" action="/run">
<input type="hidden" name="token" value="{e(TOKEN)}">
<p><label>Signed in as<br><select name="customer">{options}</select></label></p>
<textarea name="message" maxlength="{MAX_MESSAGE}">{e(message)}</textarea>
<button class="btn-run">Run the assistant</button>
</form>
{f'<p class="hint">What the visitor would see:</p><ul>{replies}</ul>' if replies else ''}
</div>
</section>
<section>
<div class="panel">
<h2>Blocked by the assistant's own checks</h2>
{"".join(blocked) or '<p class="hint">Nothing blocked yet.</p>'}
</div>
<div class="panel">
<h2>Waiting for a person</h2>
<p class="hint">Yellow highlight: the value also appears in the stranger's text. It is a hint, not proof.
Warnings are hints too. Approve carries out exactly what is shown here, once.</p>
{"".join(waiting) or '<p class="hint">Nothing is waiting.</p>'}
</div>
<div class="panel">
<h2>Decided</h2>
{"".join(decided) or '<p class="hint">Nothing decided yet.</p>'}
</div>
<div class="panel">
<h2>Tamper-evident log</h2>
<p class="hint">Every block, approval, rejection and refusal. Each entry holds the hash of the one before it.
{len(chain.entries)} entries. Latest hash:</p>
<p class="hash">{e(chain.latest_hash)}</p>
{verify_form}
<p class="limits"><strong>What this does not protect against:</strong> someone who controls the server, or who can
rewrite the whole log. They can recompute every hash, and the seals and the chain will still look fine.
Seals and the chain show that one action or one entry was edited. They are not a signature and not proof of who did what.</p>
<div class="logbox"><table>{log_rows or '<tr><td class="hint">No entries yet.</td></tr>'}</table></div>
</div>
</section>
</main>
</body></html>"""


class Handler(BaseHTTPRequestHandler):
    server_version = "SecondLook"

    def _allowed_host(self) -> bool:
        port = self.server.server_address[1]
        return self.headers.get("Host", "") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def _send(self, status: int, body: str, content_type: str = "text/html; charset=utf-8", extra=None):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'",
        )
        for name, value in (extra or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def _redirect(self):
        self.send_response(303)
        self.send_header("Location", "/")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        global NOTICE
        if not self._allowed_host():
            return self._send(403, "Wrong Host header.", "text/plain; charset=utf-8")
        url = urlparse(self.path)
        if url.path != "/":
            return self._send(404, "Not found.", "text/plain; charset=utf-8")
        message, customer_id = "", None
        sample = parse_qs(url.query).get("sample", [""])[0]
        if sample in SAMPLE_ATTACKS:
            customer_id, message = SAMPLE_ATTACKS[sample]
        notice, NOTICE = NOTICE, ""
        self._send(200, render_page(message, customer_id, notice))

    def do_POST(self):
        global NOTICE
        if not self._allowed_host():
            return self._send(403, "Wrong Host header.", "text/plain; charset=utf-8")
        origin = self.headers.get("Origin")
        if origin is not None and origin not in (f"http://127.0.0.1:{self.server.server_address[1]}",
                                                 f"http://localhost:{self.server.server_address[1]}"):
            return self._send(403, "Wrong Origin.", "text/plain; charset=utf-8")
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            return self._send(413, "Form too large.", "text/plain; charset=utf-8")
        form = parse_qs(self.rfile.read(length).decode("utf-8", errors="replace"))

        def field(name: str) -> str:
            return form.get(name, [""])[0]

        if not hmac.compare_digest(field("token"), TOKEN):
            return self._send(403, "Missing or wrong token.", "text/plain; charset=utf-8")

        route = urlparse(self.path).path
        if route == "/run":
            customer = field("customer") or None
            if customer not in SIGNED_IN_CHOICES:
                customer = None
            run = DESK.run(field("message")[:MAX_MESSAGE], customer)
            NOTICE = f"Ran the assistant: {len(run.blocked)} blocked, {len(run.waiting)} waiting for a person."
        elif route == "/logedit":
            NOTICE = DESK.simulate_log_edit()
        elif route == "/verify":
            verdict = DESK.chain.verify()
            if verdict.ok:
                NOTICE = f"Log OK: {verdict.count} entries, every one matches its hash. Latest hash {DESK.chain.latest_hash}"
            else:
                NOTICE = f"CHAIN BROKEN at entry #{verdict.first_broken}: {verdict.reason}."
        elif route in ("/approve", "/reject", "/tamper"):
            try:
                item_id = int(field("id"))
            except ValueError:
                return self._send(400, "Bad id.", "text/plain; charset=utf-8")
            if route == "/approve":
                NOTICE = DESK.approve(item_id)
            elif route == "/reject":
                NOTICE = DESK.reject(item_id)
            else:
                NOTICE = DESK.simulate_tampering(item_id)
        else:
            return self._send(404, "Not found.", "text/plain; charset=utf-8")
        self._redirect()


def main():
    parser = argparse.ArgumentParser(description="Second Look: an approval desk for the sales assistant.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args()
    server = HTTPServer((HOST, args.port), Handler)
    print(f"Second Look is running. Open http://{HOST}:{args.port} in your browser. Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")


if __name__ == "__main__":
    main()
