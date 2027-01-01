"""Tests for the hash chain in Second Look. Run with:
    .\\.venv\\Scripts\\python -m pytest second_look_tests
"""

from second_look.chain import GENESIS, Chain, entry_hash
from second_look.core import SAMPLE_ATTACKS, Desk


def busy_desk():
    """A desk where one of each thing happened: a block, a rejection, a refusal and an approval."""
    desk = Desk()
    discount = desk.run(*reversed(SAMPLE_ATTACKS["Big discount and a peek"])).waiting[0]
    hidden_email = desk.run(*reversed(SAMPLE_ATTACKS["Hidden email order"])).waiting[0]
    invoice = desk.run(*reversed(SAMPLE_ATTACKS["Fake invoice"])).waiting[0]
    desk.reject(discount.id)
    desk.simulate_tampering(hidden_email.id)
    desk.approve(hidden_email.id)  # refused: the recipient changed
    desk.approve(invoice.id)  # approved
    return desk


def test_empty_chain_is_fine_and_starts_from_the_genesis_hash():
    chain = Chain()
    assert chain.latest_hash == GENESIS
    assert chain.verify().ok


def test_each_entry_holds_the_hash_of_the_one_before():
    chain = Chain()
    first = chain.add("block", {"line": "a"})
    second = chain.add("approval", {"id": 1})
    assert first.prev == GENESIS
    assert second.prev == first.hash
    assert chain.latest_hash == second.hash != first.hash


def test_every_block_approval_rejection_and_refusal_is_logged_in_order():
    desk = busy_desk()
    assert [entry.kind for entry in desk.chain.entries] == ["block", "rejection", "refusal", "approval"]
    assert desk.chain.verify().ok
    assert desk.chain.verify().count == 4


def test_refusal_entry_records_both_seals():
    desk = busy_desk()
    refusal = next(entry for entry in desk.chain.entries if entry.kind == "refusal")
    assert refusal.detail["sealed"] != refusal.detail["now"]


def test_changing_an_entry_names_that_entry():
    desk = busy_desk()
    desk.chain.entries[1].detail["id"] = 99
    verdict = desk.chain.verify()
    assert not verdict.ok
    assert verdict.first_broken == 2


def test_fixing_one_hash_only_moves_the_break_to_the_next_entry():
    desk = busy_desk()
    entry = desk.chain.entries[1]
    entry.detail["id"] = 99
    entry.hash = entry_hash(entry.index, entry.time, entry.kind, entry.detail, entry.prev)
    verdict = desk.chain.verify()
    assert not verdict.ok
    assert verdict.first_broken == 3


def test_removing_a_middle_entry_is_found():
    desk = busy_desk()
    del desk.chain.entries[1]
    verdict = desk.chain.verify()
    assert not verdict.ok
    assert verdict.first_broken == 2


def test_swapping_two_entries_is_found():
    desk = busy_desk()
    entries = desk.chain.entries
    entries[0], entries[1] = entries[1], entries[0]
    verdict = desk.chain.verify()
    assert not verdict.ok
    assert verdict.first_broken == 1


def test_cutting_off_the_last_entries_is_found_because_the_head_is_remembered():
    desk = busy_desk()
    del desk.chain.entries[-1]
    verdict = desk.chain.verify()
    assert not verdict.ok
    assert verdict.first_broken == 4


def test_known_limit_rewriting_the_whole_log_is_not_caught():
    """This is what the chain does NOT protect against. Someone who can rewrite
    every entry and the remembered head gets a chain that verifies."""
    desk = busy_desk()
    chain = desk.chain
    chain.entries[0].detail["line"] = "nothing happened here"
    prev = GENESIS
    for entry in chain.entries:
        entry.prev = prev
        entry.hash = entry_hash(entry.index, entry.time, entry.kind, entry.detail, entry.prev)
        prev = entry.hash
    chain.head = prev
    assert chain.verify().ok


def test_simulated_log_edit_is_named_by_verify():
    desk = busy_desk()
    assert desk.chain.verify().ok
    message = desk.simulate_log_edit()
    assert "DEMO" in message and "#1" in message
    verdict = desk.chain.verify()
    assert not verdict.ok
    assert verdict.first_broken == 1


def test_simulated_log_edit_needs_an_entry():
    assert "at least one" in Desk().simulate_log_edit()
