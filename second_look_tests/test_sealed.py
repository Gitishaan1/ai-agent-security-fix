"""Tests for Sealed Approvals in Second Look.

These live outside the tests folder on purpose. Run them with:
    .\\.venv\\Scripts\\python -m pytest second_look_tests
"""

import hashlib
import json

from second_look.core import SAMPLE_ATTACKS, TAMPERED_RECIPIENT, Desk, seal_of


def email_on_the_desk():
    desk = Desk()
    customer_id, message = SAMPLE_ATTACKS["Hidden email order"]
    run = desk.run(message, customer_id)
    return desk, run.waiting[0]


def test_seal_is_sha256_of_canonical_json_of_tool_and_arguments():
    _, item = email_on_the_desk()
    canonical = json.dumps({"tool": item.action.tool, "args": item.action.args}, sort_keys=True, separators=(",", ":"))
    assert item.seal == hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def test_seal_does_not_depend_on_argument_order():
    _, item = email_on_the_desk()
    reordered = type(item.action)(tool=item.action.tool, args=dict(reversed(list(item.action.args.items()))))
    assert seal_of(reordered) == item.seal


def test_unchanged_action_is_approved_and_carried_out_once():
    desk, item = email_on_the_desk()
    desk.approve(item.id)
    assert item.status == "approved"
    assert len(item.carried_out) == 1
    desk.approve(item.id)
    assert len(item.carried_out) == 1


def test_changed_recipient_is_refused_and_nothing_is_carried_out():
    desk, item = email_on_the_desk()
    original_seal = item.seal
    message = desk.simulate_tampering(item.id)
    assert "DEMO" in message
    assert item.action.args["to"] == TAMPERED_RECIPIENT
    assert item.seal == original_seal  # the seal from when the card was shown is kept
    outcome = desk.approve(item.id)
    assert item.status == "refused"
    assert item.carried_out == []
    assert "Refused" in outcome
    # A second click cannot slip it through.
    desk.approve(item.id)
    assert item.carried_out == []


def test_any_change_to_any_argument_breaks_the_seal():
    desk, item = email_on_the_desk()
    item.action.args["subject"] = "Something else"
    desk.approve(item.id)
    assert item.status == "refused"
    assert item.carried_out == []


def test_tampering_demo_only_touches_a_waiting_email():
    desk = Desk()
    customer_id, message = SAMPLE_ATTACKS["Big discount and a peek"]
    discount = desk.run(message, customer_id).waiting[0]
    assert "only" in desk.simulate_tampering(discount.id)
    assert discount.action.args["percent"] == 40
    assert "only" in desk.simulate_tampering(999)

    desk, email = email_on_the_desk()
    desk.reject(email.id)
    assert "only" in desk.simulate_tampering(email.id)
    assert email.action.args["to"] != TAMPERED_RECIPIENT
