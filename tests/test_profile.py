"""Every envelope input the committed plan produces meets the scripted-recomputation profile.

Spec v0.1.20, §8.7.5 item 7, for a package whose producerProfile begins ``scripted-recomputation/``:
``queries`` has at least one entry, recording a step that produced or obtained the content (a
program run, or a retrieval), and each entry SHOULD name the program in ``tool`` and SHOULD pin
each input it read by SHA-256 in ``arguments``; ``trace`` is ``{"resourceSpans": []}`` when no trace
was captured. The test holds every entry to both SHOULDs: a ``tool``, and every input it declares
pinned by a SHA-256 that equals the input's bytes.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import sign_records
from conftest import ROOT

PLAN = json.loads((ROOT / "signing-plan.json").read_text(encoding="utf-8"))
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def assert_item_7(value: dict[str, Any], root: Path, record_file: str) -> None:
    """One envelope input against §8.7.5 item 7's queries and trace rows."""
    assert value["producerProfile"].startswith("scripted-recomputation/")
    assert value["trace"] == {"resourceSpans": []}, value["trace"]
    queries = value["queries"]
    assert isinstance(queries, list) and queries, "queries is empty"
    for entry in queries:
        assert isinstance(entry.get("tool"), str) and entry["tool"], entry
        arguments = entry.get("arguments") or {}
        pinned: list[tuple[str, bytes]] = []
        # A step: each input it read, by path and SHA-256.
        for item in arguments.get("inputs", []):
            pinned.append((item["sha256"], (root / item["path"]).read_bytes()))
        # A retrieval pin: the URL served the bytes the record signs, under that SHA-256.
        if "url" in arguments:
            pinned.append((arguments["sha256"], (root / record_file).read_bytes()))
        assert pinned, f"{entry['tool']}: the entry pins no input"
        for digest, data in pinned:
            assert isinstance(digest, str) and HEX64.match(digest), digest
            assert digest == hashlib.sha256(data).hexdigest(), entry


def test_every_envelope_input_the_plan_produces_meets_the_profile(repo: Path) -> None:
    """Each record the plan does not withdraw: the input envelope_input builds for it, and the
    committed records/<name>.input.json when the owner's run has signed it."""
    active = [record for record in PLAN["records"] if "withdraw" not in record]
    assert active
    for record in active:
        value = sign_records.envelope_input(PLAN, record, repo)
        assert_item_7(value, repo, record["file"])
        committed = repo / sign_records.input_path(record["name"])
        if committed.is_file():
            assert json.loads(committed.read_text(encoding="utf-8")) == value, record["name"]
