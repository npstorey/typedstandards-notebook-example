"""scripts/new_seed.py with ``op`` stubbed: the seed reaches op on standard input only, and is never
printed, passed as an argument or written to the env file.

The stub stands first on PATH. It records each call's arguments and standard input in a log, and
answers ``item create`` with the whole template it read, the seed included, as a careless op might:
the script must still print none of it. Nothing here reaches 1Password.
"""

from __future__ import annotations

import base64
import json
import os
import re
import shlex
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from conftest import ROOT

SCRIPT = ROOT / "scripts" / "new_seed.py"
NAME = "EXAMPLE_SEED_REFERENCE"
REFERENCE = re.compile(r"^op://vault-0001/item-0001/password$")

STUB = """#!{python}
import json, os, sys
args = sys.argv[1:]
data = sys.stdin.read() if "-" in args else ""
with open(os.environ["OP_STUB_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps({{"args": args, "stdin": data}}) + "\\n")
if args[:1] == ["whoami"]:
    sys.exit(1 if os.environ.get("OP_STUB_SIGNED_OUT") else 0)
if args[:2] == ["item", "list"]:
    titles = [t for t in os.environ.get("OP_STUB_TITLES", "").split("|") if t]
    print(json.dumps([{{"id": f"x{{i}}", "title": t}} for i, t in enumerate(titles)]))
    sys.exit(0)
if args[:2] == ["item", "create"]:
    item = json.loads(data)
    item.update({{"id": "item-0001", "vault": {{"id": "vault-0001", "name": "Private"}}}})
    print(json.dumps(item))
    sys.exit(0)
sys.exit(2)
"""


@pytest.fixture
def op_stub(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A stub op first on PATH, HOME in the temporary directory; returns the stub's log."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub = bin_dir / "op"
    stub.write_text(STUB.format(python=sys.executable), encoding="utf-8")
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
    log = tmp_path / "op-calls.jsonl"
    log.touch()
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("OP_STUB_LOG", str(log))
    monkeypatch.delenv("DRY_RUN", raising=False)
    return log


def calls(log: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, check=False)


def seeds_sent(log: Path) -> list[str]:
    seeds = []
    for call in calls(log):
        if call["args"][:2] == ["item", "create"]:
            fields = {f["id"]: f for f in json.loads(call["stdin"])["fields"]}
            seeds.append(fields["password"]["value"])
    return seeds


def test_the_seed_goes_to_op_on_stdin_and_nowhere_else(op_stub: Path, tmp_path: Path) -> None:
    env_file = tmp_path / "home" / ".config" / "typedstandards" / "a.env"
    done = run("A seed", "--env-file", str(env_file), "--env-name", NAME)
    assert done.returncode == 0, done.stderr

    (seed,) = seeds_sent(op_stub)
    assert (
        len(base64.b64decode(seed, validate=True)) == 32 and base64.b64encode(base64.b64decode(seed)).decode() == seed
    )
    (create,) = [c for c in calls(op_stub) if c["args"][:2] == ["item", "create"]]
    template = json.loads(create["stdin"])
    assert template["title"] == "A seed" and template["category"] == "PASSWORD"
    assert create["args"] == ["item", "create", "--format", "json", "-"]

    assert seed not in done.stdout + done.stderr
    assert all(seed not in " ".join(c["args"]) for c in calls(op_stub))
    text = env_file.read_text(encoding="utf-8")
    assert seed not in text
    assert re.fullmatch(rf"{NAME}=op://vault-0001/item-0001/password\n", text)
    assert stat.S_IMODE(env_file.stat().st_mode) == 0o600
    assert done.stdout.splitlines()[-1] == (
        f"new_seed: created 'A seed' in op's default vault; wrote {env_file}: {NAME}=op://vault-0001/item-0001/password"
    )


def test_without_an_env_file_stdout_is_the_reference_alone(op_stub: Path) -> None:
    done = run("A seed", "--vault", "Private")
    assert done.returncode == 0, done.stderr
    assert REFERENCE.match(done.stdout.strip()) and len(done.stdout.splitlines()) == 1
    (create,) = [c for c in calls(op_stub) if c["args"][:2] == ["item", "create"]]
    assert create["args"] == ["item", "create", "--vault", "Private", "--format", "json", "-"]
    assert seeds_sent(op_stub)[0] not in done.stdout + done.stderr


def test_each_run_makes_a_new_seed(op_stub: Path) -> None:
    assert run("First").returncode == 0
    assert run("Second").returncode == 0
    first, second = seeds_sent(op_stub)
    assert first != second


def test_dry_run_creates_nothing(op_stub: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DRY_RUN", "1")
    env_file = tmp_path / "a.env"
    done = run("A seed", "--env-file", str(env_file), "--env-name", NAME)
    assert done.returncode == 0, done.stderr
    assert "DRY_RUN=1: would create a Password item 'A seed'" in done.stdout and "nothing created" in done.stdout
    assert [c["args"][:2] for c in calls(op_stub)] == [["whoami"], ["item", "list"]]
    assert not env_file.exists()


def test_an_existing_title_is_refused(op_stub: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OP_STUB_TITLES", "Other|A seed")
    done = run("A seed")
    assert done.returncode == 1 and "already holds an item titled 'A seed'" in done.stderr
    assert seeds_sent(op_stub) == []


def test_signed_out_is_refused(op_stub: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OP_STUB_SIGNED_OUT", "1")
    done = run("A seed")
    assert done.returncode == 1 and "not signed in" in done.stderr
    assert seeds_sent(op_stub) == []


def test_an_existing_env_file_is_refused_before_op_runs(op_stub: Path, tmp_path: Path) -> None:
    env_file = tmp_path / "a.env"
    env_file.write_text("kept\n", encoding="utf-8")
    done = run("A seed", "--env-file", str(env_file), "--env-name", NAME)
    assert done.returncode == 1 and "already exists" in done.stderr
    assert calls(op_stub) == [] and env_file.read_text(encoding="utf-8") == "kept\n"


def test_no_op_on_path_is_refused(op_stub: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    done = run("A seed")
    assert done.returncode == 1 and "op (the 1Password CLI) is not on PATH" in done.stderr


def readme_seed_commands() -> list[str]:
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    return [line for line in text.splitlines() if re.match(r"^(DRY_RUN=1 )?uv run scripts/new_seed\.py ", line)]


def test_the_readme_commands_run_as_written(op_stub: Path, tmp_path: Path) -> None:
    """The README's two seed commands, run as the owner runs them (python in place of uv run), each
    write the env file the README's signing commands read, and end with the line the README gives."""
    commands = [c for c in readme_seed_commands() if not c.startswith("DRY_RUN=1 ")]
    assert len(commands) == 2
    home = tmp_path / "home"
    for command, who in zip(commands, ("publisher", "corroborator"), strict=True):
        line = command.replace(
            "uv run scripts/new_seed.py", f"{shlex.quote(sys.executable)} {shlex.quote(str(SCRIPT))}"
        )
        done = subprocess.run(["bash", "-c", line], cwd=ROOT, capture_output=True, text=True, check=False)
        assert done.returncode == 0, done.stderr
        env_file = home / ".config" / "typedstandards" / f"notebook-{who}.env"
        assert env_file.is_file()
        assert done.stdout.splitlines()[-1].startswith("new_seed: created 'typedstandards-notebook-example ")
        assert done.stdout.splitlines()[-1].endswith(f"wrote {env_file}: " + env_file.read_text().strip())
    assert len(set(seeds_sent(op_stub))) == 2
