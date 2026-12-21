"""scripts/verify_bundles.py: typedstandards.verify over every bundle docs/records.json lists."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import verify_bundles
from conftest import ROOT


def run(docs: Path, capsys: pytest.CaptureFixture[str]) -> tuple[int, list[str]]:
    code = verify_bundles.main(["--docs", str(docs)])
    return code, capsys.readouterr().out.splitlines()


def test_every_served_bundle_reads_ok(capsys: pytest.CaptureFixture[str]) -> None:
    code, lines = run(ROOT / "docs", capsys)
    index = json.loads((ROOT / "docs" / "records.json").read_text(encoding="utf-8"))
    ok = [line for line in lines if line.startswith("ok ") and line.endswith(".bundle.json")]
    assert code == 0
    assert len(ok) == len(index["records"])
    for record, line in zip(index["records"], ok, strict=True):
        assert line.split()[1:] == [record["status"], record["name"], record["bundle"]]


def test_a_bundle_altered_by_one_byte_fails_and_is_named(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = repo / "docs" / "bundles" / "claim-total.bundle.json"
    before = path.read_bytes()
    assert before.count(b"803,385") == 1
    path.write_bytes(before.replace(b"803,385", b"803,386"))
    after = path.read_bytes()
    assert len(after) == len(before) and sum(a != b for a, b in zip(before, after, strict=True)) == 1

    code, lines = run(repo / "docs", capsys)
    assert code != 0
    failed = [line for line in lines if line.startswith("FAILED ")]
    assert len(failed) == 1 and "claim-total" in failed[0] and "bundles/claim-total.bundle.json" in failed[0]
    listed = len(json.loads((repo / "docs" / "records.json").read_text(encoding="utf-8"))["records"])
    assert len([line for line in lines if line.startswith("ok ") and line.endswith(".bundle.json")]) == listed - 1


def test_an_index_with_no_records_fails(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    index_path = repo / "docs" / "records.json"
    index = json.loads(index_path.read_text(encoding="utf-8"))
    index["records"] = []
    index_path.write_text(json.dumps(index), encoding="utf-8")
    code, _ = run(repo / "docs", capsys)
    assert code != 0


def test_a_relative_docs_is_read_as_one_directory(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A relative --docs, from a working directory other than the repository's root, names the
    same directory to every read: the bundles, the declaration and check_declaration.mjs's rules
    (F5). The copy's declaration names a registry on another origin, which rule 3 fails."""
    path = repo / "docs" / ".well-known" / "typed-host.json"
    served = json.loads(path.read_text(encoding="utf-8"))
    served["trustRegistryUrl"] = "https://records.example.org/.well-known/typed-publisher.json"
    path.write_text(json.dumps(served, indent=2) + "\n", encoding="utf-8")
    monkeypatch.chdir(repo)
    assert Path.cwd() != ROOT

    code, lines = run(Path("docs"), capsys)
    assert code == 1, "\n".join(lines)
    assert "FAIL  rule 3   the registry is on the declared origin, over https" in lines
    assert "declaration: FAILED, 2 rule(s)" in lines
