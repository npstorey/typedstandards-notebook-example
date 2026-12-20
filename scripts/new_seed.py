"""Create a signing seed and store it in 1Password as a new item, printing only its reference.

    DRY_RUN=1 uv run scripts/new_seed.py "<item title>" [--vault <vault>] [--env-file <path> --env-name <name>]
              uv run scripts/new_seed.py "<item title>" [--vault <vault>] [--env-file <path> --env-name <name>]

A seed is the standard base64 of 32 random bytes from ``secrets``: what the CLI reads as an Ed25519
signing seed. The live run makes the seed and hands it to ``op item create`` on standard input, as a
Password item's JSON template (never as an argument, which other processes can read), then prints
the item's secret reference, ``op://<vault id>/<item id>/password``. The seed is never printed,
logged, written to disk or kept: op's own output, which conceals it, is read for the two ids and
discarded.

With ``--env-file`` and ``--env-name`` it also writes the env file ``op run --env-file`` reads: one
line, ``<name>=<the reference>`` (a reference, not the seed), created with mode 0600, and its last
line on stdout says so. Without them, stdout is the reference alone, for a shell to capture. The
variable's name is the caller's argument: nothing under scripts/ names the CLI's variable.

It refuses, creating nothing, when ``op`` is missing or not signed in, when the vault already holds
an item with that title (a seed is created once and kept: a record whose key is gone can never be
withdrawn or revised), or when the env file already exists. With DRY_RUN=1 it makes those checks,
says what it would create and creates nothing (no seed is made).

Exit codes: 0 ok; 1 a refusal or an op failure; 2 a usage error.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

FIELD = "password"
NOTE = (
    "An Ed25519 signing seed for typedstandards-notebook-example (the standard base64 of 32 random bytes), "
    "made by scripts/new_seed.py. Keep it: a record whose key is gone can never be withdrawn or revised."
)


class Refusal(Exception):
    pass


def op(*args: str, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    """Run op with the environment this process inherited; its output is returned, never printed."""
    return subprocess.run(["op", *args], input=stdin, capture_output=True, text=True, check=False)


def vault_args(vault: str | None) -> list[str]:
    return ["--vault", vault] if vault else []


def write_env_file(path: Path, name: str, reference: str) -> None:
    """``<name>=<reference>``, in a new file only readable by its owner."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        file.write(f"{name}={reference}\n")


def preflight(title: str, vault: str | None, env_file: Path | None) -> None:
    if env_file is not None and (env_file.exists() or env_file.is_symlink()):
        raise Refusal(f"{env_file} already exists; it is not replaced")
    if shutil.which("op") is None:
        raise Refusal("op (the 1Password CLI) is not on PATH")
    if op("whoami").returncode != 0:
        raise Refusal("op is not signed in; run `op signin` (or unlock the 1Password app) and try again")
    listed = op("item", "list", *vault_args(vault), "--format", "json")
    if listed.returncode != 0:
        raise Refusal(f"op item list failed (exit {listed.returncode}): {listed.stderr.strip()}")
    try:
        titles = {item.get("title") for item in json.loads(listed.stdout or "[]")}
    except (ValueError, AttributeError) as err:
        raise Refusal(f"op item list printed something other than a JSON list: {err}") from err
    if title in titles:
        raise Refusal(f"the vault already holds an item titled {title!r}; a seed is created once and kept")


def template(title: str) -> dict[str, Any]:
    seed = base64.b64encode(secrets.token_bytes(32)).decode("ascii")
    return {
        "title": title,
        "category": "PASSWORD",
        "fields": [
            {"id": FIELD, "type": "CONCEALED", "purpose": "PASSWORD", "label": FIELD, "value": seed},
            {"id": "notesPlain", "type": "STRING", "purpose": "NOTES", "label": "notesPlain", "value": NOTE},
        ],
    }


def create(title: str, vault: str | None) -> str:
    created = op("item", "create", *vault_args(vault), "--format", "json", "-", stdin=json.dumps(template(title)))
    if created.returncode != 0:
        raise Refusal(f"op item create failed (exit {created.returncode}): {created.stderr.strip()}")
    try:
        item = json.loads(created.stdout)
        item_id, vault_id = item["id"], item["vault"]["id"]
        fields = {field.get("id") for field in item.get("fields", [])}
    except (ValueError, KeyError, TypeError) as err:
        raise Refusal(
            "op item create exited 0, but its output names no item and vault id; the item may exist: "
            f"look for {title!r} in 1Password before running this again ({type(err).__name__})"
        ) from err
    if FIELD not in fields:
        raise Refusal(f"op created item {item_id}, but it has no {FIELD!r} field; look at it in 1Password")
    return f"op://{vault_id}/{item_id}/{FIELD}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("title", help="the new item's title")
    parser.add_argument("--vault", help="the vault (default: op's default vault)")
    parser.add_argument("--env-file", type=Path, help="write <env-name>=<the reference> to this new file")
    parser.add_argument("--env-name", help="the variable the env file sets to the reference")
    args = parser.parse_args(argv)
    if not args.title.strip():
        parser.error("the title must not be empty")
    if (args.env_file is None) != (args.env_name is None):
        parser.error("--env-file and --env-name go together")
    if args.env_name is not None and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", args.env_name):
        parser.error(f"--env-name {args.env_name!r} is not a variable name")
    dry_run = os.environ.get("DRY_RUN", "") not in ("", "0")
    where = f"vault {args.vault!r}" if args.vault else "op's default vault"
    try:
        preflight(args.title, args.vault, args.env_file)
        if dry_run:
            also = f", and write {args.env_file} setting {args.env_name} to its reference" if args.env_file else ""
            print(
                f"new_seed: DRY_RUN=1: would create a Password item {args.title!r} in {where}, holding a new seed "
                f"in its password field{also}; nothing created"
            )
            return 0
        reference = create(args.title, args.vault)
    except Refusal as err:
        print(f"new_seed: refused: {err}", file=sys.stderr)
        return 1
    if args.env_file is None:
        print(f"new_seed: created {args.title!r} in {where}; its secret reference:", file=sys.stderr)
        print(reference)
        return 0
    try:
        write_env_file(args.env_file, args.env_name, reference)
    except OSError as err:
        print(
            f"new_seed: created {args.title!r} in {where} ({reference}), but could not write {args.env_file}: {err}. "
            f"Write it by hand: {args.env_name}={reference}",
            file=sys.stderr,
        )
        return 1
    print(f"new_seed: created {args.title!r} in {where}; wrote {args.env_file}: {args.env_name}={reference}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
