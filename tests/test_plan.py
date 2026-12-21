"""The committed signing plan, signed end to end under throwaway seeds in a copy of the repository.

The copy is signed as the owner signed the repository, in two rounds, each under the same two
throwaway seeds, one for the publisher and one for the corroborator (conftest's ``module_seed``).
It is signed once for this module, and each test reads a copy of it. Anything already signed is
removed from it first, so the test signs the whole plan whether or not the owner has signed it.

- **The first signing**: the plan without the re-signing (``first_signing_plan``): the records,
  claim-peak-week's withdrawal on purpose and its restatement, and the first corroboration.
- **The re-signing**: the plan as committed, which withdraws each record that was signed
  nonconformant to its profile (spec §8.7.5 item 7) and signs a replacement that restates it, and
  corroborates the replacement of the restated claim.

Then host-core's build, check and verify, display.mjs and scripts/verify_bundles.py all pass on
the copy, the lifecycle reads as the plan states it, and the host's declaration verifies and passes
the publisher index's offline listing rules.
"""

from __future__ import annotations

import contextlib
import copy
import io
import json
import re
import shutil
import subprocess
from collections.abc import Callable
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any

import pytest
import sign_records
import typedstandards
import verify_bundles
from conftest import ROOT, copy_tree

PLAN = json.loads((ROOT / "signing-plan.json").read_text(encoding="utf-8"))
NAMES = [record["name"] for record in PLAN["records"]]
SOURCES = {"notebook": "analysis", "dashboard": "dashboard-source", "chart": "graph-file"}
ORIGIN = "https://notebook.typedstandards.org"
REGISTRY_URL = f"{ORIGIN}/.well-known/typed-publisher.json"
INDEX_ORIGIN = "https://typedstandards.org"
SIGNED_SUFFIXES = (".input.json", ".signed.json", ".withdraw-input.json", ".withdrawal.json", ".attest-input.json")

#: How the reason of each withdrawal in the re-signing begins.
NONCONFORMANT = "Withdrawn as nonconformant to its profile"
#: The records the re-signing withdraws, and the replacement that restates each.
RESIGNED = [r["name"] for r in PLAN["records"] if r.get("withdraw", {}).get("reason", "").startswith(NONCONFORMANT)]
REPLACEMENT = {r["restates"]: r["name"] for r in PLAN["records"] if r.get("restates") in RESIGNED}
#: The withdrawn claim, its files, and the first corroboration, which the re-signing leaves as they are.
ON_PURPOSE = "claim-peak-week"
KEPT = [
    *(f"records/{ON_PURPOSE}{suffix}" for suffix in (".input.json", ".signed.json", ".withdraw-input.json")),
    f"records/{ON_PURPOSE}.withdrawal.json",
    f"docs/bundles/{ON_PURPOSE}.bundle.json",
]


def first_signing_plan() -> dict[str, Any]:
    """The plan as the owner's first runs signed it: without the replacements, the re-signing's
    withdrawals, and the corroborations of a replacement; a record with no steps and no pins gets a
    stand-in step."""
    plan = copy.deepcopy(PLAN)
    plan["records"] = [r for r in plan["records"] if r["name"] not in REPLACEMENT.values()]
    for record in plan["records"]:
        if record["name"] in RESIGNED:
            del record["withdraw"]
        if not record.get("steps") and not record.get("pins"):
            # The owner's first runs signed these with queries [], which the script now refuses; the
            # copy's first signing records a stand-in step instead. The re-signing is what is tested.
            record["steps"] = [{"tool": "tests/test_plan.py", "operationType": "stand-in", "inputs": [record["file"]]}]
    plan["corroborations"] = [c for c in plan["corroborations"] if c["target"] not in REPLACEMENT.values()]
    return plan


def unsign(repo: Path) -> None:
    """Remove from the copy whatever the plan's runs write, so both rounds sign the whole plan."""
    for name in [*NAMES, sign_records.DECLARATION, *(c["name"] for c in PLAN["corroborations"])]:
        for suffix in SIGNED_SUFFIXES:
            (repo / "records" / f"{name}{suffix}").unlink(missing_ok=True)
    shutil.rmtree(repo / "docs" / "attestations", ignore_errors=True)
    (repo / sign_records.DECLARATION_SERVED).unlink(missing_ok=True)


def served_files(repo: Path) -> dict[str, bytes]:
    """records/, docs/bundles/ and docs/attestations/, by path: what a round signs and serves."""
    found: dict[str, bytes] = {}
    for directory in ("records", "docs/bundles", "docs/attestations"):
        for path in sorted((repo / directory).glob("*")):
            found[path.relative_to(repo).as_posix()] = path.read_bytes()
    return found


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


def quiet_run(repo: Path, mode: str) -> tuple[int, str]:
    """A run whose output is kept, for a fixture that cannot use capsys."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = sign_records.main([mode, "--repo", str(repo)])
    return code, out.getvalue() + err.getvalue()


@pytest.fixture(scope="module")
def signed_once(
    tmp_path_factory: pytest.TempPathFactory, module_seed: Callable[[str], AbstractContextManager[None]]
) -> tuple[Path, str, str, dict[str, bytes]]:
    """One copy, signed in both rounds for every test in this module: the first signing
    (publisher, then corroborator), then the re-signing (publisher, then corroborator). With the
    re-signing's output of each run, and what the first signing left in records/ and docs/."""
    repo = tmp_path_factory.mktemp("plan") / "repo"
    copy_tree(ROOT, repo)
    (repo / "node_modules").symlink_to(ROOT / "node_modules", target_is_directory=True)
    unsign(repo)
    sign_records.write_json(repo / "signing-plan.json", first_signing_plan())
    for mode in ("publisher", "corroborator"):
        with module_seed(mode):
            code, out = quiet_run(repo, mode)
        assert code == 0, out
    first = served_files(repo)

    shutil.copyfile(ROOT / "signing-plan.json", repo / "signing-plan.json")
    with module_seed("publisher"):
        code, publisher = quiet_run(repo, "publisher")
    assert code == 0, publisher
    with module_seed("corroborator"):
        code, corroborator = quiet_run(repo, "corroborator")
    assert code == 0, corroborator
    return repo, publisher, corroborator, first


@pytest.fixture
def signed(
    signed_once: tuple[Path, str, str, dict[str, bytes]], tmp_path: Path, use_seed: Callable[[str], None]
) -> tuple[Path, str, str, dict[str, bytes]]:
    """A copy of the module's signed copy for one test, with the publisher's seed set: the key the
    registry lists, so a test can declare again under it."""
    source, publisher, corroborator, first = signed_once
    repo = tmp_path / "repo"
    copy_tree(source, repo)
    (repo / "node_modules").symlink_to(ROOT / "node_modules", target_is_directory=True)
    use_seed("publisher")
    return repo, publisher, corroborator, first


def test_the_full_plan_signs_and_serves(
    signed: tuple[Path, str, str, dict[str, bytes]], capsys: pytest.CaptureFixture[str]
) -> None:
    repo, _, _, first = signed
    for name in NAMES:
        assert (repo / "records" / f"{name}.signed.json").is_file(), name
    assert "records/host-declaration.signed.json" in first  # the first signing declared the host
    withdrawn = len([r for r in PLAN["records"] if "withdraw" in r])

    checked = host(repo, "check")
    assert checked.returncode == 0, checked.stdout + checked.stderr
    verified = host(repo, "verify")
    assert verified.returncode == 0, verified.stdout
    assert verified.stdout == (repo / "verify-output.txt").read_text(encoding="utf-8")
    assert (
        f"records: {len(NAMES)} listed, {len(NAMES)} ok, 0 failed; active {len(NAMES) - withdrawn}, "
        f"withdrawn {withdrawn}, superseded 0"
    ) in verified.stdout
    shown = subprocess.run(["node", "display.mjs"], cwd=repo, capture_output=True, text=True, check=False)
    assert shown.returncode == 0, shown.stdout
    assert f"display: {len(NAMES)} listed, 0 refused" in shown.stdout

    code = verify_bundles.main(["--docs", str(repo / "docs")])
    out = capsys.readouterr().out
    assert code == 0, out
    assert f"bundles: {len(NAMES)} listed, {len(NAMES)} ok, 0 failed" in out
    assert "declaration: every offline rule passes" in out


def test_the_lifecycle_reads_as_the_plan_states_it(signed: tuple[Path, str, str, dict[str, bytes]]) -> None:
    repo = signed[0]
    index = {r["name"]: r for r in read(repo, "docs/records.json")["records"]}
    assert list(index) == NAMES
    withdrawn = [r for r in PLAN["records"] if "withdraw" in r]

    # Each withdrawn record reads withdrawn, with its reason; every other record is active. The
    # claim withdrawn on purpose says so.
    for record in withdrawn:
        assert index[record["name"]]["status"] == "withdrawn"
        assert index[record["name"]]["withdrawn"]["reason"] == record["withdraw"]["reason"]
    assert next(r for r in withdrawn if r["name"] == ON_PURPOSE)["withdraw"]["reason"].startswith(
        "Withdrawn on purpose, to show the lifecycle"
    )
    assert {index[n]["status"] for n in NAMES if n not in {r["name"] for r in withdrawn}} == {"active"}

    # Each restatement names the withdrawn record's envelope hash in extensions and in provenance.
    for restated in (r for r in PLAN["records"] if "restates" in r):
        old = read(repo, f"records/{restated['restates']}.signed.json")["envelopeHash"]
        package = read(repo, f"records/{restated['name']}.signed.json")["package"]
        assert package["extensions"][sign_records.EXTENSION_KEY]["restates"] == old
        revision = next(node for node in package["provenance"]["@graph"] if "prov:wasRevisionOf" in node)
        assert revision["prov:wasRevisionOf"]["@id"] == f"urn:{sign_records.EXTENSION_KEY}:envelope:{old}"
        assert index[restated["name"]]["extensions"]["restates"] == restated["restates"]

    # One signer for every record, which the registry and the display policy name.
    signers = {r["signer"] for r in index.values()}
    assert len(signers) == 1
    publisher = signers.pop()
    assert read(repo, "host-policy.json")["signer"] == publisher
    assert [k["kid"] for k in read(repo, "docs/.well-known/typed-publisher.json")["keys"]] == [publisher]


def test_each_corroboration_is_signed_by_a_second_key(signed: tuple[Path, str, str, dict[str, bytes]]) -> None:
    repo = signed[0]
    index = {r["name"]: r for r in read(repo, "docs/records.json")["records"]}
    assert PLAN["corroborations"]
    for corroboration in PLAN["corroborations"]:
        node = read(repo, f"docs/attestations/{corroboration['name']}.json")
        target = read(repo, f"records/{corroboration['target']}.signed.json")
        assert node["node"]["type"] == "attestation/corroborates/v1"
        assert node["node"]["targetNodeId"] == target["envelopeHash"]
        assert node["node"]["scope"] == corroboration["scope"]
        assert node["node"]["signer"]["identifier"].startswith("did:key:z6Mk")
        assert node["node"]["signer"]["identifier"] != target["package"]["signer"]["identifier"]
        kept = (repo / "docs" / "attestations" / f"{corroboration['name']}.attest-stderr.txt").read_text()
        assert "typedstandards attest exited 0" in kept and node["nodeId"] in kept
        assert index[corroboration["target"]]["extensions"]["corroborations"] == [
            {
                "nodeId": node["nodeId"],
                "signer": node["node"]["signer"]["identifier"],
                "attestation": f"attestations/{corroboration['name']}.json",
            }
        ]


def test_the_source_records_name_the_analysis_commit(signed: tuple[Path, str, str, dict[str, bytes]]) -> None:
    repo = signed[0]
    sources = {name: role for name, role in SOURCES.items()}
    sources.update({REPLACEMENT[name]: role for name, role in SOURCES.items() if name in REPLACEMENT})
    for name, role in sources.items():
        record = next(r for r in PLAN["records"] if r["name"] == name)
        package = read(repo, f"records/{name}.signed.json")["package"]
        assert record["role"] == role
        assert package["vcsRef"] == record["vcsRef"]
        assert package["vcsRef"]["repoUrl"] == "https://github.com/npstorey/typedstandards-notebook-example"
        assert package["vcsRef"]["path"] == record["file"]
        assert package["output"] == (ROOT / record["file"]).read_bytes().decode("utf-8")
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


def test_the_declaration_verifies_and_passes_the_offline_listing_rules(
    signed: tuple[Path, str, str, dict[str, bytes]],
) -> None:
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


def test_the_declaration_survives_build_and_check(signed: tuple[Path, str, str, dict[str, bytes]]) -> None:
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
    signed: tuple[Path, str, str, dict[str, bytes]],
    use_fresh_seed: Callable[[], None],
    change: dict[str, Any],
    failing: list[str],
) -> None:
    """A declaration that breaks one rule fails that rule and no other. Each variant is declared
    again under the publisher's seed, which the fixture sets, so the registry lists its key;
    "another-key" declares under a fresh seed the registry does not list."""
    repo = signed[0]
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


def test_the_re_signing_withdraws_and_replaces_each_nonconformant_record(
    signed: tuple[Path, str, str, dict[str, bytes]], capsys: pytest.CaptureFixture[str]
) -> None:
    """The re-signing (D5: a withdrawal plus a new record): the publisher's run withdraws the 7
    records signed nonconformant to their profile and signs 7 replacements, each restating its
    predecessor's envelope hash; the corroborator's run corroborates the restated claim's
    replacement. claim-peak-week and the first corroboration are byte for byte as the first signing
    left them, and check, verify and verify_bundles.py pass on the result."""
    repo, publisher, corroborator, first = signed
    assert len(RESIGNED) == 7 and len(REPLACEMENT) == 7, (RESIGNED, REPLACEMENT)
    index = {r["name"]: r for r in read(repo, "docs/records.json")["records"]}
    plan = {r["name"]: r for r in PLAN["records"]}

    # 7 new withdrawals, each of a record the first signing signed and left unchanged.
    assert sorted(re.findall(r"^withdrew (\S+): ", publisher, re.M)) == sorted(RESIGNED)
    for name in RESIGNED:
        assert f"records/{name}.withdrawal.json" not in first, name
        signed_path = f"records/{name}.signed.json"
        assert (repo / signed_path).read_bytes() == first[signed_path], name
        reason = plan[name]["withdraw"]["reason"]
        assert "§8.7.5 item 7" in reason and REPLACEMENT[name] in reason, reason
        withdrawal = read(repo, f"records/{name}.withdrawal.json")["node"]
        assert withdrawal["targetNodeId"] == read(repo, signed_path)["envelopeHash"]
        assert withdrawal["reason"] == reason
        assert index[name]["status"] == "withdrawn" and index[name]["withdrawn"]["reason"] == reason

    # 7 replacements, each restating its predecessor's envelope hash, over the same file.
    assert sorted(re.findall(r"^signed (\S+) ", publisher, re.M)) == sorted(REPLACEMENT.values())
    for old, new in REPLACEMENT.items():
        predecessor = read(repo, f"records/{old}.signed.json")
        package = read(repo, f"records/{new}.signed.json")["package"]
        assert plan[new]["file"] == plan[old]["file"] and package["output"] == predecessor["package"]["output"]
        assert package["extensions"][sign_records.EXTENSION_KEY]["restates"] == predecessor["envelopeHash"]
        revision = next(node for node in package["provenance"]["@graph"] if "prov:wasRevisionOf" in node)
        assert revision["prov:wasRevisionOf"]["@id"].endswith(f":envelope:{predecessor['envelopeHash']}")
        assert index[new]["status"] == "active" and index[new]["extensions"]["restates"] == old
        assert package["signer"]["identifier"] == predecessor["package"]["signer"]["identifier"]

    # The new corroboration targets the restated claim's replacement, with the first one's scope
    # and reasoning; the first corroboration stays served, unchanged.
    restated = REPLACEMENT["claim-peak-week-restated"]
    (new_corroboration,) = [c for c in PLAN["corroborations"] if c["target"] in REPLACEMENT.values()]
    (old_corroboration,) = [c for c in PLAN["corroborations"] if c["target"] == "claim-peak-week-restated"]
    assert new_corroboration["target"] == restated
    assert (new_corroboration["scope"], new_corroboration.get("reasoning")) == (
        old_corroboration["scope"],
        old_corroboration.get("reasoning"),
    )
    node = read(repo, f"docs/attestations/{new_corroboration['name']}.json")["node"]
    assert node["targetNodeId"] == read(repo, f"records/{restated}.signed.json")["envelopeHash"]
    assert f"corroborated {restated} as {new_corroboration['name']}" in corroborator
    for suffix in (".json", ".attest-stderr.txt"):
        path = f"docs/attestations/{old_corroboration['name']}{suffix}"
        assert (repo / path).read_bytes() == first[path], path

    # claim-peak-week's files, as the first signing left them.
    for path in KEPT:
        assert (repo / path).read_bytes() == first[path], path

    # check, verify and verify_bundles.py pass on the result.
    checked = host(repo, "check")
    assert checked.returncode == 0, checked.stdout + checked.stderr
    verified = host(repo, "verify")
    assert verified.returncode == 0, verified.stdout
    assert verified.stdout == (repo / "verify-output.txt").read_text(encoding="utf-8")
    code = verify_bundles.main(["--docs", str(repo / "docs")])
    out = capsys.readouterr().out
    assert code == 0, out
    assert f"bundles: {len(NAMES)} listed, {len(NAMES)} ok, 0 failed" in out
