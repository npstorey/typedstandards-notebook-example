"""The committed signing plan, signed end to end under throwaway seeds in a copy of the repository.

Both modes run on the plan as committed, each under its own seed from conftest's ``use_fresh_seed``;
anything already signed is removed from the copy first, so the test signs the whole plan whether or
not the owner has signed it. Then host-core's build, check and verify, display.mjs and
scripts/verify_bundles.py all pass on the copy, the lifecycle reads as the plan states it, and the
host's declaration verifies and passes the publisher index's offline listing rules.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import sign_records
import typedstandards
import verify_bundles
from conftest import ROOT

PLAN = json.loads((ROOT / "signing-plan.json").read_text(encoding="utf-8"))
NAMES = [record["name"] for record in PLAN["records"]]
SOURCES = {"notebook": "analysis", "dashboard": "dashboard-source", "chart": "graph-file"}
ORIGIN = "https://notebook.typedstandards.org"
REGISTRY_URL = f"{ORIGIN}/.well-known/typed-publisher.json"
INDEX_ORIGIN = "https://typedstandards.org"
SIGNED_SUFFIXES = (".input.json", ".signed.json", ".withdraw-input.json", ".withdrawal.json", ".attest-input.json")


def unsign(repo: Path) -> None:
    """Remove from the copy whatever the plan's runs write, so both runs sign the whole plan."""
    for name in [*NAMES, sign_records.DECLARATION, *(c["name"] for c in PLAN["corroborations"])]:
        for suffix in SIGNED_SUFFIXES:
            (repo / "records" / f"{name}{suffix}").unlink(missing_ok=True)
    shutil.rmtree(repo / "docs" / "attestations", ignore_errors=True)
    (repo / sign_records.DECLARATION_SERVED).unlink(missing_ok=True)


def run(repo: Path, mode: str, capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
    code = sign_records.main([mode, "--repo", str(repo)])
    captured = capsys.readouterr()
    return code, captured.out + captured.err


def read(repo: Path, relative: str) -> Any:
    return json.loads((repo / relative).read_text(encoding="utf-8"))


def host(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(repo / "node_modules" / ".bin" / "typedstandards-host"), *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )


def check_declaration(docs: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["node", str(ROOT / "scripts" / "check_declaration.mjs"), str(docs)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture
def published(repo: Path, use_fresh_seed: Callable[[], None], capsys: pytest.CaptureFixture[str]) -> tuple[Path, str]:
    """The copy after the publisher's run, under a fresh seed that stays set; with the run's output."""
    unsign(repo)
    use_fresh_seed()
    code, publisher = run(repo, "publisher", capsys)
    assert code == 0, publisher
    return repo, publisher


@pytest.fixture
def signed(
    published: tuple[Path, str], use_fresh_seed: Callable[[], None], capsys: pytest.CaptureFixture[str]
) -> tuple[Path, str, str]:
    """The copy after the publisher's run and then the corroborator's, under a second fresh seed;
    with the output of each run."""
    repo, publisher = published
    use_fresh_seed()
    code, corroborator = run(repo, "corroborator", capsys)
    assert code == 0, corroborator
    return repo, publisher, corroborator


def test_the_full_plan_signs_and_serves(signed: tuple[Path, str, str], capsys: pytest.CaptureFixture[str]) -> None:
    repo, publisher, _ = signed
    for name in NAMES:
        assert (repo / "records" / f"{name}.signed.json").is_file(), name
    assert "declared https://notebook.typedstandards.org" in publisher

    checked = host(repo, "check")
    assert checked.returncode == 0, checked.stdout + checked.stderr
    verified = host(repo, "verify")
    assert verified.returncode == 0, verified.stdout
    assert verified.stdout == (repo / "verify-output.txt").read_text(encoding="utf-8")
    assert f"records: {len(NAMES)} listed, {len(NAMES)} ok, 0 failed; active {len(NAMES) - 1}, withdrawn 1" in (
        verified.stdout
    )
    shown = subprocess.run(["node", "display.mjs"], cwd=repo, capture_output=True, text=True, check=False)
    assert shown.returncode == 0, shown.stdout
    assert f"display: {len(NAMES)} listed, 0 refused" in shown.stdout

    code = verify_bundles.main(["--docs", str(repo / "docs")])
    out = capsys.readouterr().out
    assert code == 0, out
    assert f"bundles: {len(NAMES)} listed, {len(NAMES)} ok, 0 failed" in out
    assert "declaration: every offline rule passes" in out


def test_the_lifecycle_reads_as_the_plan_states_it(signed: tuple[Path, str, str]) -> None:
    repo = signed[0]
    index = {r["name"]: r for r in read(repo, "docs/records.json")["records"]}
    assert list(index) == NAMES
    withdrawn = next(r for r in PLAN["records"] if "withdraw" in r)
    restated = next(r for r in PLAN["records"] if r.get("restates") == withdrawn["name"])

    # The claim withdrawn on purpose reads withdrawn, with its reason; every other record is active.
    assert index[withdrawn["name"]]["status"] == "withdrawn"
    assert index[withdrawn["name"]]["withdrawn"]["reason"] == withdrawn["withdraw"]["reason"]
    assert withdrawn["withdraw"]["reason"].startswith("Withdrawn on purpose, to show the lifecycle")
    assert {index[n]["status"] for n in NAMES if n != withdrawn["name"]} == {"active"}
    assert index["notebook"]["status"] == "active"

    # The restatement names the withdrawn record's envelope hash in extensions and in provenance.
    old = read(repo, f"records/{withdrawn['name']}.signed.json")["envelopeHash"]
    package = read(repo, f"records/{restated['name']}.signed.json")["package"]
    assert package["extensions"][sign_records.EXTENSION_KEY]["restates"] == old
    revision = next(node for node in package["provenance"]["@graph"] if "prov:wasRevisionOf" in node)
    assert revision["prov:wasRevisionOf"]["@id"] == f"urn:{sign_records.EXTENSION_KEY}:envelope:{old}"
    assert index[restated["name"]]["extensions"]["restates"] == withdrawn["name"]

    # One signer for every record, which the registry and the display policy name.
    signers = {r["signer"] for r in index.values()}
    assert len(signers) == 1
    publisher = signers.pop()
    assert read(repo, "host-policy.json")["signer"] == publisher
    assert [k["kid"] for k in read(repo, "docs/.well-known/typed-publisher.json")["keys"]] == [publisher]

    # The template's placeholder is gone from what is served.
    assert "first-note" not in {r["name"] for r in read(repo, "host.json")["records"]}
    assert not (repo / "docs" / "bundles" / "first-note.bundle.json").exists()


def test_the_corroboration_is_signed_by_a_second_key(signed: tuple[Path, str, str]) -> None:
    repo, _, corroborator = signed
    (corroboration,) = PLAN["corroborations"]
    node = read(repo, f"docs/attestations/{corroboration['name']}.json")
    target = read(repo, f"records/{corroboration['target']}.signed.json")
    assert node["node"]["type"] == "attestation/corroborates/v1"
    assert node["node"]["targetNodeId"] == target["envelopeHash"]
    assert node["node"]["signer"]["identifier"].startswith("did:key:z6Mk")
    assert node["node"]["signer"]["identifier"] != target["package"]["signer"]["identifier"]
    kept = (repo / "docs" / "attestations" / f"{corroboration['name']}.attest-stderr.txt").read_text()
    assert "typedstandards attest exited 0" in kept and node["nodeId"] in kept
    served = next(r for r in read(repo, "docs/records.json")["records"] if r["name"] == corroboration["target"])
    assert served["extensions"]["corroborations"] == [
        {
            "nodeId": node["nodeId"],
            "signer": node["node"]["signer"]["identifier"],
            "attestation": f"attestations/{corroboration['name']}.json",
        }
    ]
    assert f"corroborated {corroboration['target']}" in corroborator


def test_the_source_records_name_the_analysis_commit(signed: tuple[Path, str, str]) -> None:
    repo = signed[0]
    for name, role in SOURCES.items():
        record = next(r for r in PLAN["records"] if r["name"] == name)
        package = read(repo, f"records/{name}.signed.json")["package"]
        assert record["role"] == role
        assert package["vcsRef"] == record["vcsRef"]
        assert package["vcsRef"]["repoUrl"] == "https://github.com/npstorey/typedstandards-notebook-example"
        assert package["vcsRef"]["path"] == record["file"]
        assert package["output"] == (ROOT / record["file"]).read_text(encoding="utf-8")
    snapshot = read(repo, "records/snapshot.signed.json")["package"]
    assert snapshot["queries"] == [read(ROOT, "analysis/data/noise-daily-2025.json.pin.json")]
    assert snapshot["dataSources"][0]["datasetId"] == "erm2-nwe9"


def test_the_vcs_ref_commit_holds_each_file_as_signed() -> None:
    """The commit every vcsRef names added the analysis, is in this branch's history, and holds
    each source file byte for byte as it is now (and as it is signed)."""
    commits = {r["vcsRef"]["commitSha"] for r in PLAN["records"] if "vcsRef" in r}
    assert len(commits) == 1
    commit = commits.pop()

    def git(*args: str) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=False)

    if git("cat-file", "-e", f"{commit}^{{commit}}").returncode != 0:
        pytest.skip(f"{commit} is not in this clone's history (a shallow checkout)")
    assert git("merge-base", "--is-ancestor", commit, "HEAD").returncode == 0
    added = git("diff-tree", "--no-commit-id", "--name-only", "--diff-filter=A", "-r", commit).stdout.decode().split()
    for record in PLAN["records"]:
        if "vcsRef" in record:
            assert record["vcsRef"]["path"] in added
            at_commit = git("show", f"{commit}:{record['vcsRef']['path']}")
            assert at_commit.returncode == 0
            assert at_commit.stdout == (ROOT / record["file"]).read_bytes(), record["file"]


def test_the_declaration_verifies_and_passes_the_offline_listing_rules(signed: tuple[Path, str, str]) -> None:
    repo = signed[0]
    served = read(repo, sign_records.DECLARATION_SERVED)
    package = served["package"]
    assert package["type"] == "content/host/v1"
    assert package["hostIdentifier"] == ORIGIN
    assert package["listIn"] == [INDEX_ORIGIN]
    assert package["displayName"] == PLAN["declaration"]["displayName"]
    assert served["trustRegistryUrl"] == REGISTRY_URL == read(repo, "docs/records.json")["trustRegistryUrl"]
    assert "trustRegistry" not in served  # the check reads the registry from its URL only
    publisher = read(repo, "records/notebook.signed.json")["package"]["signer"]["identifier"]
    assert package["signer"]["identifier"] == publisher

    result = typedstandards.verify(repo / sign_records.DECLARATION_SERVED)
    assert result["ok"] is True and result["lifecycle"]["status"] == "active"
    # A view built again from the signed declaration, as the README's commands build it, is the served file.
    view = typedstandards.view(
        repo / "records" / f"{sign_records.DECLARATION}.signed.json",
        visibility="public",
        trust_registry_url=REGISTRY_URL,
    )
    assert view == served

    rules = check_declaration(repo / "docs")
    assert rules.returncode == 0, rules.stdout + rules.stderr
    for line in ("rule 2", "rule 3", "rule 4", "rule 5"):
        assert f"ok    {line}" in rules.stdout
    assert "FAIL" not in rules.stdout
    assert "check #5 reads the key active in the registry" in rules.stdout
    assert "status: active" in rules.stdout


def test_the_declaration_survives_build_and_check(signed: tuple[Path, str, str]) -> None:
    repo = signed[0]
    before = (repo / sign_records.DECLARATION_SERVED).read_bytes()
    built = host(repo, "build")
    assert built.returncode == 0, built.stdout + built.stderr
    assert (repo / sign_records.DECLARATION_SERVED).read_bytes() == before
    checked = host(repo, "check")
    assert checked.returncode == 0, checked.stdout + checked.stderr
    assert (repo / "docs" / ".nojekyll").is_file()  # Pages serves .well-known/ only with Jekyll off


@pytest.mark.parametrize(
    ("change", "failing"),
    [
        ({"listIn": ["https://index.example.org"]}, ["rule 4   listIn names https://typedstandards.org"]),
        ({"listIn": None}, ["rule 4   listIn names https://typedstandards.org"]),
        ({"displayName": None}, ["rule 4   displayName"]),
        ({"hostIdentifier": "https://records.example.org"}, ["rule 2   hostIdentifier https://records.example.org"]),
        (
            {"trustRegistryUrl": "https://records.example.org/.well-known/typed-publisher.json"},
            ["rule 3   the registry is on the declared origin", "rule 3   the registry is the one host-core serves"],
        ),
        ({"key": "another"}, ["rule 3   check #5 reads the key"]),
    ],
    ids=["other-index", "no-listIn", "no-displayName", "other-host", "registry-elsewhere", "another-key"],
)
def test_each_listing_rule_can_fail(
    published: tuple[Path, str], use_fresh_seed: Callable[[], None], change: dict[str, Any], failing: list[str]
) -> None:
    """A declaration that breaks one rule fails that rule and no other. Each variant is declared
    again under the publisher's seed, still set from the publisher's run, so the registry lists its
    key; "another-key" declares under a fresh seed the registry does not list."""
    repo = published[0]
    served_path = repo / sign_records.DECLARATION_SERVED
    served = read(repo, sign_records.DECLARATION_SERVED)
    if "trustRegistryUrl" in change:
        served["trustRegistryUrl"] = change["trustRegistryUrl"]
        sign_records.write_json(served_path, served)
    else:
        if "key" in change:
            use_fresh_seed()
        value: dict[str, Any] = {k: served["package"][k] for k in ("hostIdentifier", "displayName", "listIn")}
        for key, new in change.items():
            if key in value and new is None:
                value.pop(key)
            elif key in value or key != "key":
                value[key] = new
        value["signer"] = {k: PLAN["publisher"][k] for k in ("bindingTier", "displayName")}
        view = typedstandards.view(typedstandards.declare(value), visibility="public", trust_registry_url=REGISTRY_URL)
        sign_records.write_json(served_path, view)
    rules = check_declaration(repo / "docs")
    assert rules.returncode == 1, rules.stdout
    failed = [line.removeprefix("FAIL  ") for line in rules.stdout.splitlines() if line.startswith("FAIL")]
    assert len(failed) == len(failing), rules.stdout
    for prefix in failing:
        assert any(line.startswith(prefix) for line in failed), rules.stdout


def test_the_committed_plan_without_a_seed_writes_nothing(
    repo: Path, no_seed: None, capsys: pytest.CaptureFixture[str]
) -> None:
    """With no seed set, a run writes nothing: it exits through SeedError while anything is unsigned,
    and finds nothing to sign once the owner's runs are committed."""
    from test_sign_records import tree_digest

    before = tree_digest(repo)
    code, out = run(repo, "publisher", capsys)
    assert tree_digest(repo) == before
    if all((ROOT / "records" / f"{name}.signed.json").is_file() for name in NAMES):
        assert code == 0 and "nothing to sign" in out, out
    else:
        assert code == 3 and "SeedError" in out, out
