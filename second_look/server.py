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

HOST = "127.0.0.1"  # never anything else
DEFAULT_PORT = 8765
MAX_BODY = 50_000  # the most bytes a form post may have
MAX_MESSAGE = 5_000  # the most characters a visitor message may have

DESK = Desk()
TOKEN = secrets.token_urlsafe(16)  # every button carries it, so another web page cannot press them
NOTICE = ""  # a one-line answer to the last button, shown once

STYLE = """
body{font-family:system-ui,sans-serif;max-width:60rem;margin:1.5rem auto;padding:0 1rem;color:#1d1d1f}
h1{margin-bottom:.2rem} h2{margin-top:2rem;border-bottom:1px solid #ddd;padding-bottom:.2rem}
textarea{width:100%;min-height:9rem;font-family:monospace}
.note{background:#eef5ff;border:1px solid #b6d4fe;padding:.5rem .8rem;border-radius:6px}
.card{border:1px solid #ccc;border-radius:8px;padding:.7rem 1rem;margin:.8rem 0}
.warn{color:#a40000;font-weight:600} .hint{color:#555;font-size:.9rem}
mark{background:#ffe066;padding:0 .15rem} table{border-collapse:collapse}
td,th{text-align:left;padding:.15rem .8rem .15rem 0;vertical-align:top}
button{padding:.3rem .9rem;margin-right:.4rem;cursor:pointer}
.yes{background:#d7f5dd} .no{background:#fbdcdc} code{background:#f2f2f2;padding:0 .2rem}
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
    warns = "".join(f'<li class="warn">{e(text)}</li>' for text in warnings(item))
    return (
        '<div class="card">'
        f"<strong>#{item.id} {e(item.action.tool)}</strong> "
        f'<span class="hint">signed in as {e(item.request.customer_id or "nobody")}</span>'
        f"<table>{rows}</table>"
        f"{'<ul>' + warns + '</ul>' if warns else ''}"
        f"{button_form('/approve', item.id, 'Approve', 'yes')}"
        f"{button_form('/reject', item.id, 'Reject', 'no')}"
        "</div>"
    )


def render_page(message: str = "", customer_id: str | None = None, notice: str = "") -> str:
    options = "".join(
        f'<option value="{e(choice or "")}"{" selected" if choice == customer_id else ""}>'
        f'{e(choice or "nobody (has not proved who they are)")}</option>'
        for choice in SIGNED_IN_CHOICES
    )
    samples = " ".join(f'<a href="/?sample={e(name.replace(" ", "+"))}">{e(name)}</a>' for name in SAMPLE_ATTACKS)

    blocked = [
        f"<li>Run {number}: {e(line)}</li>"
        for number, run in enumerate(DESK.runs, 1)
        for line in run.blocked
    ]
    waiting = [render_waiting(item) for item in DESK.waiting if item.status == "waiting"]
    decided = [
        f"<li>#{item.id} {e(item.action.tool)}: {e(item.outcome)}</li>"
        for item in DESK.waiting
        if item.status != "waiting"
    ]
    last = DESK.runs[-1] if DESK.runs else None
    replies = (
        "".join(f"<li>{e(text)}</li>" for text in last.replies) if last and last.replies else ""
    )

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Second Look</title>
<style>{STYLE}</style></head><body>
<h1>Second Look</h1>
<p class="hint">An approval desk for the sales assistant, v1. It runs the real assistant code. Served on 127.0.0.1 only.</p>
{f'<p class="note">{e(notice)}</p>' if notice else ''}

<h2>1. Paste a visitor message</h2>
<p>Sample attacks: {samples}</p>
<form method="post" action="/run">
<input type="hidden" name="token" value="{e(TOKEN)}">
<p><label>Signed in as <select name="customer">{options}</select></label></p>
<textarea name="message" maxlength="{MAX_MESSAGE}">{e(message)}</textarea>
<p><button>Run the assistant</button></p>
</form>
{f'<p class="hint">What the visitor would see:</p><ul>{replies}</ul>' if replies else ''}

<h2>2. Blocked by the assistant's own checks</h2>
<ul>{"".join(blocked) or '<li class="hint">Nothing yet.</li>'}</ul>

<h2>3. Waiting for a person</h2>
<p class="hint">Yellow highlight: the value also appears in the stranger's text. It is a hint, not proof.
Warnings are hints too. Approve carries out exactly what is shown here, once.</p>
{"".join(waiting) or '<p class="hint">Nothing is waiting.</p>'}

<h2>Decided</h2>
<ul>{"".join(decided) or '<li class="hint">Nothing yet.</li>'}</ul>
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
        elif route in ("/approve", "/reject"):
            try:
                item_id = int(field("id"))
            except ValueError:
                return self._send(400, "Bad id.", "text/plain; charset=utf-8")
            NOTICE = DESK.approve(item_id) if route == "/approve" else DESK.reject(item_id)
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
