"""A hash chain for Second Look's log. Standard library only.

Every entry holds the hash of the entry before it. Change, remove or reorder
an earlier entry and the chain no longer checks out, and verify() names the
first entry that is wrong.

What this does NOT protect against: someone who controls the server, or who
can rewrite the whole log. They can recompute every hash from the edited entry
onward and the chain will look fine. It is not a signature.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from .hashing import canonical_json, sha256_hex

GENESIS = "0" * 64  # the "previous hash" of the first entry


@dataclass
class Entry:
    index: int  # 1, 2, 3 ...
    time: str
    kind: str  # block, approval, rejection or refusal
    detail: dict
    prev: str  # the hash of the entry before this one
    hash: str


@dataclass
class Verdict:
    ok: bool
    count: int
    first_broken: int | None = None  # the number of the first entry that is wrong
    reason: str = ""


def entry_hash(index: int, time: str, kind: str, detail: dict, prev: str) -> str:
    return sha256_hex(canonical_json({"index": index, "time": time, "kind": kind, "detail": detail, "prev": prev}))


@dataclass
class Chain:
    entries: list[Entry] = field(default_factory=list)
    head: str = GENESIS  # the latest hash, remembered apart from the entries

    def add(self, kind: str, detail: dict) -> Entry:
        index = len(self.entries) + 1
        time = datetime.now(timezone.utc).isoformat(timespec="seconds")
        prev = self.entries[-1].hash if self.entries else GENESIS
        entry = Entry(index, time, kind, detail, prev, entry_hash(index, time, kind, detail, prev))
        self.entries.append(entry)
        self.head = entry.hash
        return entry

    @property
    def latest_hash(self) -> str:
        return self.entries[-1].hash if self.entries else GENESIS

    def verify(self) -> Verdict:
        """Check every entry in order and name the first one that is wrong."""
        expected_prev = GENESIS
        for position, entry in enumerate(self.entries, 1):
            if entry.index != position:
                return Verdict(False, len(self.entries), position, "the entry numbers are out of order or one is missing")
            if entry.prev != expected_prev:
                return Verdict(False, len(self.entries), position, "it does not follow the entry before it")
            if entry_hash(entry.index, entry.time, entry.kind, entry.detail, entry.prev) != entry.hash:
                return Verdict(False, len(self.entries), position, "its content does not match its hash")
            expected_prev = entry.hash
        if expected_prev != self.head:
            return Verdict(False, len(self.entries), len(self.entries) + 1, "the last entries are missing")
        return Verdict(True, len(self.entries))
