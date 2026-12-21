"""Verify every bundle docs/records.json lists with typedstandards.verify, offline, and the host's
declaration when one is served.

    uv run scripts/verify_bundles.py [--docs DIR]

It prints one line per bundle, `ok <status> <name> <bundle>` or `FAILED <name> <bundle>: <why>`,
then a total. When the directory serves `.well-known/typed-host.json`, the host's declaration, it
then verifies that file with typedstandards.verify and runs `node scripts/check_declaration.mjs`,
which reads the publisher index's offline listing rules over it (see that script). It exits 0 only
when every bundle reads ok (the CLI verifies it, exit 0, and its lifecycle status equals the status
the index states) and a served declaration verifies and passes those rules. It exits 1 when any
fails, and 2 when the index cannot be read or lists no record. It holds no key and reads no secret:
verify needs none. CLI 0.3.0 and later accept a served bundle's top-level `trustRegistry` and do not
read it (typedstandards#136).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import typedstandards

ROOT = Path(__file__).resolve().parent.parent
#: Where host-core serves the key registry, and where this host serves its declaration, under docs/.
REGISTRY_PATH = ".well-known/typed-publisher.json"
DECLARATION_PATH = ".well-known/typed-host.json"
DECLARATION_SERVED = f"docs/{DECLARATION_PATH}"
CHECK_DECLARATION = ROOT / "scripts" / "check_declaration.mjs"


def _verify_one(docs: Path, record: dict[str, Any]) -> tuple[bool, str]:
    name, bundle = record.get("name"), record.get("bundle")
    if not isinstance(name, str) or not isinstance(bundle, str):
        return False, f"FAILED {name} {bundle}: the index record has no name or bundle path"
    if "://" in bundle:
        return False, f"FAILED {name} {bundle}: an absolute bundle URL is not served from this directory"
    path = docs / bundle
    try:
        result = typedstandards.verify(path)
    except typedstandards.VerificationError as err:
        failures = (err.document or {}).get("failures") or [err.stderr.strip()]
        return False, f"FAILED {name} {bundle}: " + "; ".join(str(f) for f in failures)
    except typedstandards.CliError as err:
        return False, f"FAILED {name} {bundle}: {err}"
    status = (result.get("lifecycle") or {}).get("status")
    if not result.get("ok"):
        return False, f"FAILED {name} {bundle}: " + "; ".join(str(f) for f in result.get("failures") or [])
    if status != record.get("status"):
        return False, f"FAILED {name} {bundle}: the bundle reads {status}, the index states {record.get('status')}"
    return True, f"ok    {status:<10} {name} {bundle}"


def check_declaration(docs: Path) -> tuple[bool, list[str]]:
    """The served declaration: typedstandards.verify over it, then check_declaration.mjs's rules.
    The directory is resolved once, so the rules, run with cwd=ROOT, read the same one."""
    docs = docs.resolve()
    path = docs / DECLARATION_PATH
    try:
        result = typedstandards.verify(path)
    except typedstandards.VerificationError as err:
        failures = (err.document or {}).get("failures") or [err.stderr.strip()]
        return False, [f"FAILED declaration {DECLARATION_PATH}: " + "; ".join(str(f) for f in failures)]
    except typedstandards.CliError as err:
        return False, [f"FAILED declaration {DECLARATION_PATH}: {err}"]
    status = (result.get("lifecycle") or {}).get("status")
    lines = [f"ok    {status:<10} declaration {DECLARATION_PATH} (typedstandards.verify)"]
    rules = subprocess.run(
        ["node", str(CHECK_DECLARATION), str(docs)], cwd=ROOT, capture_output=True, text=True, check=False
    )
    lines += (rules.stdout + rules.stderr).splitlines()
    return rules.returncode == 0, lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--docs", type=Path, default=ROOT / "docs", help="the served directory (default: docs/)")
    args = parser.parse_args(argv)
    # Resolved once against the working directory: every read below, and check_declaration.mjs
    # (run with cwd=ROOT), then names the same directory.
    docs: Path = args.docs.resolve()

    try:
        index = json.loads((docs / "records.json").read_text(encoding="utf-8"))
        records = index["records"]
    except (OSError, ValueError, KeyError, TypeError) as err:
        print(f"verify_bundles: cannot read {docs / 'records.json'}: {err}")
        return 2
    if not isinstance(records, list) or not records:
        print(f"verify_bundles: {docs / 'records.json'} lists no record")
        return 2

    print(
        f"verify_bundles: records.json lists {len(records)} bundle(s); typedstandards {typedstandards.__version__}, "
        f"CLI {typedstandards.CLI_VERSION}, offline"
    )
    failed = 0
    for record in records:
        ok, line = _verify_one(docs, record if isinstance(record, dict) else {})
        failed += 0 if ok else 1
        print(line)
    print(f"bundles: {len(records)} listed, {len(records) - failed} ok, {failed} failed")
    if (docs / DECLARATION_PATH).is_file():
        declared, lines = check_declaration(docs)
        for line in lines:
            print(line)
        failed += 0 if declared else 1
    else:
        print(f"declaration: {DECLARATION_PATH} is not served")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
