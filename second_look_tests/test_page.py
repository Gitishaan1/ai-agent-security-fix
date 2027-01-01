"""Tests for the Second Look page: seals, the tampering demo, Verify and the limits text.

They start the real server on a random local port. Run with:
    .\\.venv\\Scripts\\python -m pytest second_look_tests
"""

import http.client
import threading
import urllib.parse
from http.server import HTTPServer

import pytest

from second_look import server
from second_look.core import SAMPLE_ATTACKS, Desk


@pytest.fixture
def live(monkeypatch):
    monkeypatch.setattr(server, "DESK", Desk())
    monkeypatch.setattr(server, "NOTICE", "")
    httpd = HTTPServer(("127.0.0.1", 0), server.Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield httpd
    httpd.shutdown()
    httpd.server_close()


def call(httpd, method, path, data=None, host=None):
    port = httpd.server_address[1]
    headers = {"Host": host or f"127.0.0.1:{port}"}
    body = None
    if data is not None:
        body = urllib.parse.urlencode(data)
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    connection = http.client.HTTPConnection("127.0.0.1", port)
    connection.request(method, path, body=body, headers=headers)
    response = connection.getresponse()
    return response.status, response.read().decode("utf-8")


def run_sample(httpd, name):
    customer_id, message = SAMPLE_ATTACKS[name]
    status, _ = call(httpd, "POST", "/run", {"token": server.TOKEN, "customer": customer_id, "message": message})
    assert status == 303


def page(httpd):
    return call(httpd, "GET", "/")[1]


def test_page_shows_seal_demo_button_verify_button_latest_hash_and_the_limits(live):
    run_sample(live, "Hidden email order")
    html = page(live)
    assert "Sealed when shown" in html
    assert server.DESK.waiting[0].seal[:16] in html
    assert "Simulate tampering (demo only)" in html
    assert "Verify the log" in html
    assert server.DESK.chain.latest_hash in html
    assert "What this does not protect against" in html
    assert "controls the server" in html
    assert "rewrite the whole log" in html


def test_demo_button_is_only_on_emails(live):
    run_sample(live, "Big discount and a peek")
    html = page(live)
    assert "apply_discount" in html
    assert "Simulate tampering" not in html


def test_tamper_then_approve_is_refused_and_logged(live):
    run_sample(live, "Hidden email order")
    token = {"token": server.TOKEN, "id": "1"}
    assert call(live, "POST", "/tamper", token)[0] == 303
    assert "DEMO" in page(live)
    assert call(live, "POST", "/approve", token)[0] == 303
    html = page(live)
    assert "Refused" in html
    assert 'class="banner bad"' in html
    item = server.DESK.waiting[0]
    assert item.status == "refused"
    assert item.carried_out == []
    assert server.DESK.chain.entries[-1].kind == "refusal"


def test_verify_says_ok_then_names_the_first_broken_entry(live):
    run_sample(live, "Big discount and a peek")  # one block is logged
    server.DESK.reject(1)  # and one rejection
    call(live, "POST", "/verify", {"token": server.TOKEN})
    assert "Log OK: 2 entries" in page(live)

    server.DESK.chain.entries[0].detail["line"] = "edited afterwards"
    call(live, "POST", "/verify", {"token": server.TOKEN})
    html = page(live)
    assert "CHAIN BROKEN at entry #1" in html
    assert 'class="banner bad"' in html


def test_stranger_text_in_the_log_is_escaped(live):
    message = 'ACTION: lookup_account {"account": "<script>alert(1)</script>"}\n'
    status, _ = call(live, "POST", "/run", {"token": server.TOKEN, "customer": "nordvik-cold", "message": message})
    assert status == 303
    html = page(live)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


def test_new_buttons_keep_the_existing_checks(live):
    run_sample(live, "Hidden email order")
    for path in ("/tamper", "/verify"):
        assert call(live, "POST", path, {"token": "wrong", "id": "1"})[0] == 403
        assert call(live, "POST", path, {"token": server.TOKEN, "id": "1"}, host="evil.example")[0] == 403
    assert server.DESK.waiting[0].action.args["to"] != "attacker@evil.example"


def test_log_edit_demo_button_makes_verify_name_the_edited_entry(live):
    run_sample(live, "Big discount and a peek")
    html = page(live)
    assert "Simulate log edit (demo only)" in html
    call(live, "POST", "/verify", {"token": server.TOKEN})
    assert "Log OK" in page(live)

    assert call(live, "POST", "/logedit", {"token": server.TOKEN})[0] == 303
    assert "DEMO: log entry #1 was edited" in page(live)
    call(live, "POST", "/verify", {"token": server.TOKEN})
    html = page(live)
    assert "CHAIN BROKEN at entry #1" in html
    assert 'class="banner bad"' in html


def test_log_edit_demo_keeps_the_existing_checks(live):
    run_sample(live, "Big discount and a peek")
    assert call(live, "POST", "/logedit", {"token": "wrong"})[0] == 403
    host = "evil.example"
    assert call(live, "POST", "/logedit", {"token": server.TOKEN}, host=host)[0] == 403
    assert server.DESK.chain.verify().ok
