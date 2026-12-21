# typedstandards-notebook-example

A worked example of signing a notebook's files from Python with
[`typedstandards`](https://pypi.org/project/typedstandards/), the Python wrapper over
[`@typedstandards/cli`](https://www.npmjs.com/package/@typedstandards/cli), and serving the
signed records from GitHub Pages through the
[host template](https://github.com/npstorey/typedstandards-host-template) and
[`@typedstandards/host-core`](https://www.npmjs.com/package/@typedstandards/host-core). It is
served at `https://notebook.typedstandards.org`.

[![Verify this record with Typed Standards](https://typedstandards.org/badge/typed-standards-verify.svg)](<https://typedstandards.org/verify?url=https%3A%2F%2Fnotebook.typedstandards.org%2Fbundles%2Fnotebook-v2.bundle.json>)

**Status.** The records are signed: fifteen records under the publisher's key
(`did:key:z6Mks6RvkXUVzpv8LcEymZS8Mxe63dQzMQhZwbCAVLmVwnrr`), two corroborations under a second
key, and the host's declaration. Eight records are withdrawn, each with its reason: one claim on
purpose, to show the lifecycle, and the seven other records of the first signing because they were
signed nonconformant to their profile; each is restated by a record that names it
([why seven records are signed twice](#why-seven-records-are-signed-twice)). Pages serves `docs/`
at the custom domain. The query's second pin, a day after the first, and a current-week query
pinned before and after a portal load, whose digest moved, are recorded under
[rerunning a pin](#rerunning-a-pin-against-a-moved-source).

## The analysis

One question, answered from public open data: **how did weekly noise complaints to NYC's 311 move
across 2025?**

- **The query.** One SoQL query to the NYC Open Data portal, dataset `erm2-nwe9` (311 Service
  Requests): the number of service requests per day whose `complaint_type` starts with `Noise`,
  `created_date` from 2025-01-06T00:00:00 to 2025-12-28T23:59:59, grouped and ordered by day.
  Its exact URL is in `analysis/data/noise-daily-2025.json.pin.json`.
- **The snapshot.** `typedstandards.pin(url, save=...)` fetched it once, on 2026-12-19 at
  20:51:26.495Z, and saved the body as `analysis/data/noise-daily-2025.json` (357 rows, one per
  day; 19,635 bytes; SHA-256
  `61a434a1e5a0e2a957ae4c88c29f0aa757a3f9cc1322d8cd341421a94d28c300`), with the retrieval entry
  beside it (the URL, that digest and length, the HTTP status, the time, and the portal's
  `rowsUpdatedAt`, `1797647653`). The portal's `created_date` is local New York time, so a day is
  a local calendar day.
- **The notebook.** `analysis/noise_weekly.py`, a [Marimo](https://marimo.io) notebook, reads
  only that file. It sums the 357 days into 51 Monday-to-Sunday weeks, states three claims, and
  writes `analysis/weekly.svg` (the chart) and `analysis/dashboard.vl.json` (a Vega-Lite spec of
  the same series). Both are byte-stable: the same snapshot always writes the same bytes, and a
  test holds them to a fresh render. Run it with `uv run analysis/noise_weekly.py`, or open it
  with `uv run marimo edit analysis/noise_weekly.py`. Marimo is a dev dependency only; the
  signing scripts never import it.
- **The claims**, one file each under `claims/`: the peak week (from Monday 2025-01-06, 31,282
  complaints), the low week (from Monday 2025-02-10, 9,000) and the total over the 51 weeks
  (803,385). A test recomputes every number in them from the snapshot. The first week's daily
  counts are two to four times the following weeks'; the snapshot shows that and does not say why.
- **One claim is corrected on purpose.** `claims/peak-week.md` counts weeks Sunday to Saturday,
  where the notebook sums Monday weeks, so it names a different peak week (from Sunday
  2025-11-30, 24,276). It is signed, then withdrawn with a reason that says the correction was
  made on purpose to show the lifecycle, and restated by `claims/peak-week-restated.md`.

**Terms of use, read 2026-12-19.** The dataset's metadata names no licence (`license` is null)
and gives its attribution as `311`. The NYC Open Data FAQ
(<https://www.nyc.gov/opendata/get-started/FAQs>), under "Are there restrictions on how I can use
Open Data?", answers: "Open Data belongs to all New Yorkers. There are no restrictions on the use
of Open Data." The nyc.gov Terms of Use (<https://www.nyc.gov/main/terms-of-use>) provide its
materials "as is", without warranties of accuracy, completeness or currency. So the snapshot is
committed here and signed inline, not as a manifest.

## What it is, and what it is not

It is:

- **A file-by-file record of an analysis.** Each file is one record: the analysis notebook, its
  dashboard source and its graph file, at the commit of this repository that added them, each
  signed with `vcsRef` naming this repository, that commit and the file's path; the snapshot the
  notebook reads, signed with its retrieval pin; and small claim files, one per claim that needs
  its own identity. Every record is `content/analysis/v1` under the
  `scripted-recomputation` producer profile, its file's exact bytes signed inline under
  `raw-bytes/v1`.
- **A lifecycle, shown once each way, and once for real.** One claim is withdrawn, on purpose and
  saying so, and restated by a new record that names it; one claim is corroborated under a second
  key. Then seven records signed nonconformant to their profile are each withdrawn and restated in
  the same way ([why seven records are signed twice](#why-seven-records-are-signed-twice)).
- **A host that declares itself.** The publisher's key also signs this host's declaration, served
  at `/.well-known/typed-host.json`, which asks typedstandards.org to list the host
  ([declaring this host](#declaring-this-host)).
- **Signed in the owner's terminal, checked on every push.** The workflow holds no key.

It is not:

- **A verdict that the analysis is right.** A signature shows that the bytes are unchanged since
  signing and who signed them, not that any statement in them is true.
- **A statement by the data's publisher.** The records are this example's statements about its
  own analysis of a public dataset. The portal publishes the data; it has not reviewed or
  endorsed anything here.
- **A Python producer or verifier.** `typedstandards` runs the CLI, which does all of the format's
  work. The scripts here arrange inputs and read results.

## Layout

| Path | What |
|---|---|
| `analysis/` | The analysis: `noise_weekly.py` (the Marimo notebook), `dashboard.vl.json` and `weekly.svg` (what it writes), and `data/` (the snapshot and its retrieval entry). |
| `claims/` | The claim files, one per claim. |
| `signing-plan.json` | What `scripts/sign_records.py` signs: the records, the withdrawals, the restatements, the corroborations and the host's declaration ([the signing plan](#the-signing-plan)). |
| `records/` | What signing reads and prints, kept out of `docs/`: each record's input (`<name>.input.json`), `sign`'s output (`<name>.signed.json`), and a withdrawal's input and output (`<name>.withdraw-input.json`, `<name>.withdrawal.json`), plus each corroboration's input (`<name>.attest-input.json`). The declaration's are `host-declaration.input.json` and `host-declaration.signed.json` (`declare`'s output, from which a withdrawal is built). The files signed live elsewhere in the repository; the plan names each one's path. |
| `host.json` | The host manifest host-core reads. `scripts/sign_records.py` writes its `records` from the plan; `origin`, `visibility` and the comments are written by hand. |
| `host-policy.json` | The display policy: which records a page shows, and as what. |
| `docs/` | What Pages serves. `bundles/`, `.well-known/typed-publisher.json` and `records.json` are `typedstandards-host build`'s output; `.well-known/typed-host.json` is the host's declaration, which `scripts/sign_records.py` writes; `attestations/` holds the corroborations and what `attest` printed on stderr; `.nojekyll`, `CNAME` and `index.html` are written by hand. |
| `verify-output.txt` | The golden: `typedstandards-host verify`'s output on `docs/`. |
| `display.mjs` | Reads every record through `host-policy.json` with host-core's `displayOf`, and exits 1 when one is refused. |
| `scripts/sign_records.py` | The owner's signing script ([below](#how-the-owner-signs)). |
| `scripts/verify_bundles.py` | `typedstandards.verify` over every bundle `docs/records.json` lists, and over the declaration with `scripts/check_declaration.mjs`. |
| `scripts/check_declaration.mjs` | The publisher index's listing rules a declaration can pass offline, read over `docs/`. |
| `scripts/new_seed.py` | Makes a signing seed and stores it in 1Password, printing only its reference ([two keys](#two-keys-both-kept)). |
| `tests/` | The example's tests: the analysis against its snapshot, the committed plan signed end to end under throwaway seeds, the signing script on a synthetic plan, the seed command with `op` stubbed, the domain, the verify script, and the guard that keeps the seed out of the code. |
| `pyproject.toml`, `uv.lock`, `.python-version` | The Python project: not a package, Python 3.12 or later, `typedstandards` pinned exactly, Marimo in the dev group. |
| `package.json`, `package-lock.json` | host-core 0.1.4 and the CLI 0.4.0, pinned exactly. |
| `.github/workflows/check.yml` | The workflow. |
| `.gitleaks.toml` | Tells gitleaks that an Ed25519 `did:key` identifier is a public key, not a secret. |
| `CLAUDE.md` | The repository's rules, for people and agents working in it. |

## What the workflow checks

On every push and pull request, two jobs, each holding no key and reading no secret:

**`check`**, on Node 24, the host template's steps unchanged:

1. `npm ci` installs the exact versions `package-lock.json` pins.
2. `npx typedstandards-host check` rebuilds `docs/` in memory from `host.json` and `records/`,
   and compares it with the committed `docs/` byte for byte.
3. `npx typedstandards-host verify` verifies every served record offline, with the network
   blocked, and its output must equal `verify-output.txt`.
4. `node display.mjs` reads every record through `host-policy.json`, and none may be refused.

**`verify-python`**, on Node 24 and Python 3.12:

1. `npm ci`, then `uv sync --locked`, which installs the exact `typedstandards` `uv.lock` pins.
2. `uv run scripts/verify_bundles.py` runs `typedstandards.verify` over every bundle
   `docs/records.json` lists, prints one line per bundle, and exits non-zero unless each reads
   `ok` with the status the index states. When `docs/.well-known/typed-host.json` is served, it
   also verifies the declaration and runs `scripts/check_declaration.mjs` over it.
3. `uv run pytest` runs the example's tests. They sign the committed plan and synthetic ones under
   seeds they generate and discard, in a temporary copy of the repository. The job checks out the
   full history (`fetch-depth: 0`), so a test can read the commit the source records' `vcsRef`
   names.

The workflow pins Node's major version, 24, for the template's reason: the first line of
`verify`'s output names no Node version, so the golden stays equal across Node 24 patches.

**Pins.** `typedstandards` 0.3.0 (which runs CLI 0.4.0), `@typedstandards/host-core` 0.1.4 and
`@typedstandards/cli` 0.4.0, each exact. They depart from the host template's pins (host-core
0.1.1, CLI 0.2.0): CLI 0.4.0 is the CLI `typedstandards` 0.3.0 runs and the first with `declare`,
which signs this host's declaration, and host-core 0.1.2 to 0.1.4 are patches that build, check
and report as 0.1.1 does, but refuse a JSON text that repeats a member name. Since 0.1.1,
`typedstandards` hands every input to the CLI as a temporary file, so a bundle of any size
verifies ([typedstandards-python#6](https://github.com/npstorey/typedstandards-python/issues/6)).

## How the owner signs

Signing runs only in the owner's terminal, never on a runner. `scripts/sign_records.py` signs
through `typedstandards.sign`, `withdraw` and `attest`; the CLI they run reads the signing seed
from the environment it inherits. The script never names, reads, prints or passes the seed.

### Two keys, both kept

The publisher's key signs the records, the withdrawal and the host's declaration. The
corroborator's key signs the corroboration, and must be a different key. Each is a seed, the
base64 of 32 random bytes, kept in 1Password. An env file outside the repository maps the CLI's
variable to the item's secret reference, never to a value.

`scripts/new_seed.py` makes both. It creates the seed from `secrets`, hands it to
`op item create` on standard input as a new Password item, and writes the env file with the
item's reference (`op://<vault id>/<item id>/password`), mode 0600. It never prints the seed,
passes it as an argument or writes it to disk. It refuses, creating nothing, when `op` is not
signed in, when the vault already holds an item with that title, or when the env file exists.
From the repository's root, dry run first:

```sh
DRY_RUN=1 uv run scripts/new_seed.py "typedstandards-notebook-example publisher seed" --env-file "$HOME/.config/typedstandards/notebook-publisher.env" --env-name TYPEDSTANDARDS_SIGNING_SEED_B64
uv run scripts/new_seed.py "typedstandards-notebook-example publisher seed" --env-file "$HOME/.config/typedstandards/notebook-publisher.env" --env-name TYPEDSTANDARDS_SIGNING_SEED_B64

DRY_RUN=1 uv run scripts/new_seed.py "typedstandards-notebook-example corroborator seed" --env-file "$HOME/.config/typedstandards/notebook-corroborator.env" --env-name TYPEDSTANDARDS_SIGNING_SEED_B64
uv run scripts/new_seed.py "typedstandards-notebook-example corroborator seed" --env-file "$HOME/.config/typedstandards/notebook-corroborator.env" --env-name TYPEDSTANDARDS_SIGNING_SEED_B64
```

Each live run ends with `new_seed: created '<title>' in op's default vault; wrote <env file>:
TYPEDSTANDARDS_SIGNING_SEED_B64=op://<vault id>/<item id>/password`. Add `--vault <vault>` to
choose the vault.

Keep both seeds. A `did:key` cannot be rotated, and a record whose key is gone can never be
withdrawn or revised: the CLI signs a withdrawal only under the record's own key.

### The two modes, dry run first

From the repository's root, on Node 24, after `npm ci`:

```sh
DRY_RUN=1 op run --env-file="$HOME/.config/typedstandards/notebook-publisher.env" -- uv run scripts/sign_records.py publisher
op run --env-file="$HOME/.config/typedstandards/notebook-publisher.env" -- uv run scripts/sign_records.py publisher

DRY_RUN=1 op run --env-file="$HOME/.config/typedstandards/notebook-corroborator.env" -- uv run scripts/sign_records.py corroborator
op run --env-file="$HOME/.config/typedstandards/notebook-corroborator.env" -- uv run scripts/sign_records.py corroborator
```

- **`publisher`** signs every plan record that has no `records/<name>.signed.json` yet, then
  withdraws every record the plan withdraws that has no withdrawal yet, then signs the
  restatements, then the host's declaration if it is not signed yet (and its withdrawal, if the
  plan withdraws it).
- **`corroborator`** signs every plan corroboration not yet served, under the second key, and
  refuses one signed under the publisher's key. It runs after the publisher's run: it refuses
  while any record or withdrawal is unsigned.

Every run then writes `host.json`'s records from the plan, removes any served bundle the plan no
longer lists, serves the declaration at `docs/.well-known/typed-host.json` (`view` of
`records/host-declaration.signed.json`, naming the registry host-core serves, carrying its
withdrawal if any), rebuilds `docs/` (`typedstandards-host build`, which leaves that file as it
is), sets `host-policy.json`'s `signer` to the records' one `did:key`, and runs
`typedstandards-host check`, `typedstandards-host verify` (whose output becomes
`verify-output.txt`), `node display.mjs`, and the declaration's checks (`typedstandards.verify`
and `scripts/check_declaration.mjs`).

**Every run works in a temporary copy of the repository.** Only when every check passes, and
`DRY_RUN` is unset, does it copy the files that differ back, listing each one. A run with nothing
to sign writes nothing. With `DRY_RUN=1` it prints what it would write, the signer's `did:key`,
and the copy's build, check, verify and display output, and leaves the repository byte-identical.
A dry run's signatures are discarded with the copy, so the live run signs afresh.

It refuses, writing nothing:

- a record whose file is no longer the file it signed (a signed record cannot change: withdraw it
  and sign a restatement);
- a record with no `steps` and no `pins`: the profile needs at least one `queries` entry
  ([each record's step](#each-records-step)), and a step whose input does not exist;
- a restatement whose predecessor the plan does not withdraw;
- a file over 10 MiB (sign a retrieval manifest instead);
- records signed by more than one key (host-core serves one signer per registry), or a
  declaration not signed by the records' key;
- a declaration whose `hostIdentifier` is not `host.json`'s `origin`, a signed declaration the
  plan no longer matches, and a dropped withdrawal;
- a corroboration signed under the publisher's key.

Exit codes: 0 ok; 1 a refusal, a failed check or a CLI error; 2 a malformed plan, or no
`node_modules` (run `npm ci`); 3 the CLI found no usable seed (`typedstandards.SeedError`),
for example when the run was not started under `op run`. No message prints the seed.

After a live run, review `git status` and `git diff`, update `docs/index.html` and this README by
hand, and commit.

### The signing plan

`signing-plan.json` is the one input. Top-level fields:

| Field | What |
|---|---|
| `producerProfile` | Signed in every record: `scripted-recomputation/notebook-example`. |
| `captureMethod` | Signed in every record: `script-run`. |
| `publisher`, `corroborator` | The `signer` each key signs under: `bindingTier` (`pseudonymous`), `displayName`, and optionally `identifier`, the key's `did:key`. With `identifier` set, the CLI refuses a seed that is not that key. |
| `records` | The records, in the order host-core serves them. |
| `corroborations` | The corroborations. |
| `declaration` | Optional: the host's declaration, signed by the publisher's key with `typedstandards.declare` ([declaring this host](#declaring-this-host)): `hostIdentifier` (`host.json`'s `origin`), `displayName` (the name an index shows), `listIn` (the indexes asked to list the host), and optionally `recordsList`, `claimTypesServed` and `withdraw` (`{reason}`). |

A record:

| Field | What |
|---|---|
| `name` | Lowercase letters, digits and `-`; unique, and not `host-declaration`. Names the bundle (`bundles/<name>.bundle.json`) and the files under `records/`. |
| `role` | One of `analysis`, `dashboard-source`, `graph-file`, `retrieval`, `claim`. |
| `title` | The bundle's `subjectTitle`. |
| `file` | The path of the file signed inline, relative to the repository's root: UTF-8, 10 MiB or less. |
| `prompt` | The record's prompt, signed in full. |
| `summary` | Optional: a short summary, signed. |
| `vcsRef` | Optional: `{repoUrl, commitSha, path, ref?}`, signed as given: the file's source revision. |
| `steps` | Optional: the steps that produced or obtained the file, each `{tool, operationType, inputs, arguments?}`: the program, what it did, the paths of the files it read, and any further arguments, signed as given. Each becomes an entry of the record's `queries[]`, with every input pinned by SHA-256 under `arguments.inputs` ([each record's step](#each-records-step)). |
| `pins` | Optional: the paths of retrieval entries that `typedstandards.pin(url, save=<file>)` wrote (`<file>.pin.json`); each becomes an entry of the record's `queries[]`, after the steps' entries. A record the plan signs needs a step or a pin. |
| `dataSources` | Optional: entries for the record's `dataSources[]`, signed as given. |
| `restates` | Optional: the name of the record this one restates. That record must be withdrawn in the same plan. |
| `withdraw` | Optional: `{reason}`. The publisher's run withdraws the record with this reason. Once signed, a withdrawal stays in the plan. |

A corroboration: `name` (unique among records and corroborations), `target` (a record's name),
`scope` (what is corroborated) and optionally `reasoning`.

**Where the role goes.** Each record's package signs its role under the reverse-DNS extensions
key `org.typedstandards.notebook` (this host's domain, reversed):
`"extensions": {"org.typedstandards.notebook": {"role": "claim"}}`. That is the signer's
assertion; no check reads it. `typedstandards.show(record, role_path=("org.typedstandards.notebook",
"role"))` renders it. The same role goes in `host.json` under the record's `extensions.role`,
which host-core copies into `records.json` and the display policy reads; that copy is the host's
statement.

**How a restatement names its predecessor.** The restatement's package signs the withdrawn
record's envelope hash twice: under `extensions` (`"restates": "<envelope hash>"`), and in its
`provenance` graph (PROV-O), where the restatement is `prov:wasRevisionOf` the node
`urn:org.typedstandards.notebook:envelope:<envelope hash>`. `host.json` names the predecessor by
record name under `extensions.restates`.

**Retrieval records.** The snapshot `pin` saved is the record's file, signed inline, so the
bundle carries its bytes and host-core's offline `verify` passes. A snapshot over 10 MiB, or one
whose terms do not allow a copy, is signed as a small manifest instead (its URL, SHA-256, byte
length and retrieval time), with the snapshot not committed; the manifest's digest is then a
signed assertion no check recomputes.

### Each record's step

Every record is `scripted-recomputation`, whose spec section (v0.1.20, §8.7.5 item 7) requires
`queries` to hold at least one entry, recording a step that produced or obtained the content (a
program run, or a retrieval), and `trace` to be `{"resourceSpans": []}` when no trace was captured.
Each entry should name the program in `tool` and pin each input it read by SHA-256. The script
writes that trace in every record, and builds each step's entry from the plan, pinning every input
by its ordinary SHA-256 (`shasum -a 256 <path>` gives the same digest). The entry each record
carries says how its file came to be:

| Role | Record | The entry | Why that step |
|---|---|---|---|
| `analysis` | `notebook-v2` | `tool` `git`, `retrieve`: the file at the analysis commit (`repoUrl`, `commitSha`, `path`), pinned. | The notebook was written by hand and committed; signing reads it as the file at that commit, and a test holds the file to the commit's bytes. |
| `dashboard-source`, `graph-file` | `dashboard-v2`, `chart-v2` | `tool` `analysis/noise_weekly.py`, `run`: `uv run analysis/noise_weekly.py`, with the notebook and the snapshot pinned. | The notebook's run over the snapshot wrote both files; a test holds them to a fresh render. |
| `retrieval` | `snapshot-v2` | Its retrieval pin: `tool` `typedstandards.pin`, `retrieve`, with the URL and the SHA-256 of what it served. | `pin` fetched the snapshot and saved it. |
| `claim` | `claim-peak-week-restated-v2`, `claim-low-week-v2`, `claim-total-v2` | `tool` `analysis/noise_weekly.py`, `call`: the call the claim names (`weekly_totals(load_daily(path))`, or `findings(...)["total"]`), with the notebook and the snapshot pinned. | Each claim file states that call's result, written by hand; a test recomputes it. |

### Why seven records are signed twice

The first signing gave seven records `queries` `[]` (the snapshot: its retrieval pin alone) and
every record `trace` `{}`, short of §8.7.5 item 7. A signed record cannot change, so the plan
withdraws each of the seven under the publisher's key, with a reason that says it is nonconformant
to its profile, and signs a replacement, `<name>-v2`, over the same file: the same bytes and content
hash, the step the table above names, and the empty OTel-shaped trace. Each replacement restates
its predecessor as `claim-peak-week-restated` restates `claim-peak-week`, naming its envelope hash
(see how a restatement names its predecessor, above). The corroborator's key corroborates
`claim-peak-week-restated-v2` with the first corroboration's scope and reasoning; the first
corroboration stays served. `claim-peak-week`, withdrawn on purpose, stays as it is: it is not
signed again, and its own `queries` `[]` and `trace` `{}` stay in its bundle beside its withdrawal.
No check reads either field, so every first-signing record still verifies; the withdrawal is the
publisher's statement that it falls short of its profile.

## The pinned files

The source records, `notebook`, `dashboard` and `chart` and their replacements `notebook-v2`,
`dashboard-v2` and `chart-v2`, name the commit that added the analysis,
[`b3140a5ec3929915d930ceafcd9e3e51ca046e49`](https://github.com/npstorey/typedstandards-notebook-example/commit/b3140a5ec3929915d930ceafcd9e3e51ca046e49), in `vcsRef`
(`repoUrl`, `commitSha`, `path`). The snapshot, a retrieval record (`snapshot`, and
`snapshot-v2`), names its source in its pin instead; the same commit added it. Each file's SHA-256 is the record's signed content hash;
recompute it from the commit with `git show b3140a5ec392:<path> | shasum -a 256`.

| Path at the commit | Role | Record | SHA-256 |
|---|---|---|---|
| `analysis/noise_weekly.py` | `analysis` | `notebook-v2` (and `notebook`, withdrawn) | `3776e343bb68b22eb5ae812fb3f95106798319308ddafa2848c9e7ca514e3dcb` |
| `analysis/dashboard.vl.json` | `dashboard-source` | `dashboard-v2` (and `dashboard`, withdrawn) | `b03d0e609a518296ad721a8c9972456371154aa68c54786979021f2ce532239f` |
| `analysis/weekly.svg` | `graph-file` | `chart-v2` (and `chart`, withdrawn) | `a49accd6a495f532f0f6fda916ad3cf761b2be3627ba23289e44ea08c0dab113` |
| `analysis/data/noise-daily-2025.json` | `retrieval` | `snapshot-v2` (and `snapshot`, withdrawn) | `61a434a1e5a0e2a957ae4c88c29f0aa757a3f9cc1322d8cd341421a94d28c300` |

The claim files are not pinned to a commit; their content hashes are in the records' bundles, and
`claims/` holds them as signed (added at `21df2308af55`).

## The mapping

The notebook's last cell states three findings with `mo.md`, from `findings(weekly_totals(daily))`.
Each claim file states one, and a test recomputes its number from the snapshot.

| The notebook's finding | Claim file | Record |
|---|---|---|
| 1. The peak week began on Monday 2025-01-06, with 31,282 complaints. | `claims/peak-week-restated.md` | `claim-peak-week-restated-v2` (restates `claim-peak-week-restated`, which restates `claim-peak-week`) |
| 2. The low week began on Monday 2025-02-10, with 9,000 complaints. | `claims/low-week.md` | `claim-low-week-v2` (restates `claim-low-week`) |
| 3. The total across the 51 weeks is 803,385 complaints. | `claims/total.md` | `claim-total-v2` (restates `claim-total`) |
| (none: Sunday-to-Saturday weeks are not the notebook's) | `claims/peak-week.md` | `claim-peak-week`, withdrawn |

## The records

As `docs/records.json` lists them, each signed by `did:key:z6Mks6RvkXUVzpv8LcEymZS8Mxe63dQzMQhZwbCAVLmVwnrr`:

| Record | Role | What it is | Status | Bundle | Envelope hash |
|---|---|---|---|---|---|
| `notebook` | `analysis` | The Marimo notebook | withdrawn (reason below) | [`bundles/notebook.bundle.json`](https://notebook.typedstandards.org/bundles/notebook.bundle.json) | `ccb94bf776f52cf89842a66792d6895b110ce24b6cebf50cde98517011c40182` |
| `dashboard` | `dashboard-source` | The Vega-Lite spec | withdrawn (reason below) | [`bundles/dashboard.bundle.json`](https://notebook.typedstandards.org/bundles/dashboard.bundle.json) | `f6df49cc64b92f13f5a54cbc15a0cb395c176f03d4c95c545592e0258331f372` |
| `chart` | `graph-file` | The weekly chart | withdrawn (reason below) | [`bundles/chart.bundle.json`](https://notebook.typedstandards.org/bundles/chart.bundle.json) | `9509b7e8df8a76bf579f27760d954398bbf6092589bf7a1fdad70d0ff3ad0a81` |
| `snapshot` | `retrieval` | The portal's daily counts, as pinned | withdrawn (reason below) | [`bundles/snapshot.bundle.json`](https://notebook.typedstandards.org/bundles/snapshot.bundle.json) | `71236bc650f6f87123e28175f16e8df8d6167c7044029cc7982c19b87620b9a0` |
| `claim-peak-week` | `claim` | The peak week, Sunday weeks | withdrawn (reason below) | [`bundles/claim-peak-week.bundle.json`](https://notebook.typedstandards.org/bundles/claim-peak-week.bundle.json) | `2e7642155ab85fa012236aac3d749bcc0af79fe65e6406fd504b6fbc1558fb5e` |
| `claim-peak-week-restated` | `claim` | The peak week, restated | withdrawn (reason below) | [`bundles/claim-peak-week-restated.bundle.json`](https://notebook.typedstandards.org/bundles/claim-peak-week-restated.bundle.json) | `20ddce7088e2ea4748c2fa4cf5623c1fbd602cfec2f7eb1e78f9b9be58b7f5e7` |
| `claim-low-week` | `claim` | The low week | withdrawn (reason below) | [`bundles/claim-low-week.bundle.json`](https://notebook.typedstandards.org/bundles/claim-low-week.bundle.json) | `003970cb04438549421e7bd79cf4725a6c5b436db57ad1c0799c30fc4a8c73c2` |
| `claim-total` | `claim` | The total | withdrawn (reason below) | [`bundles/claim-total.bundle.json`](https://notebook.typedstandards.org/bundles/claim-total.bundle.json) | `76e97c6429770baf9f96df0fda14288aa5f47dd9240ad4a2dff6ed0ff70d89ad` |
| `notebook-v2` | `analysis` | The Marimo notebook (replacement) | active | [`bundles/notebook-v2.bundle.json`](https://notebook.typedstandards.org/bundles/notebook-v2.bundle.json) | `34a2e02d91f0a72a5c57016e04e0d48bb25b637b22494234610c4aba2f6accf8` |
| `dashboard-v2` | `dashboard-source` | The Vega-Lite spec (replacement) | active | [`bundles/dashboard-v2.bundle.json`](https://notebook.typedstandards.org/bundles/dashboard-v2.bundle.json) | `86add54e10dd461ce86b854b13ba0cb270d3fdb9ca829ea33c9ac5272974d347` |
| `chart-v2` | `graph-file` | The weekly chart (replacement) | active | [`bundles/chart-v2.bundle.json`](https://notebook.typedstandards.org/bundles/chart-v2.bundle.json) | `266a3aabcfcdcba4c1b47cba12f5a0990a16c3f8be336e70bd3fb3bebf2713b9` |
| `snapshot-v2` | `retrieval` | The portal's daily counts, as pinned (replacement) | active | [`bundles/snapshot-v2.bundle.json`](https://notebook.typedstandards.org/bundles/snapshot-v2.bundle.json) | `da625432f0730e3a86c10dc2d5049d8f37b6929ae034eb00bff4ccfd1074ce2c` |
| `claim-peak-week-restated-v2` | `claim` | The peak week, restated (replacement) | active | [`bundles/claim-peak-week-restated-v2.bundle.json`](https://notebook.typedstandards.org/bundles/claim-peak-week-restated-v2.bundle.json) | `f48673c769ca4ee2e26620810f5cf5f3737ea99322a49d18c18b232c8e488f12` |
| `claim-low-week-v2` | `claim` | The low week (replacement) | active | [`bundles/claim-low-week-v2.bundle.json`](https://notebook.typedstandards.org/bundles/claim-low-week-v2.bundle.json) | `a1e6b7bb3c4dbf7ad284da88f18a28a2ab88d865d90f3f3418fc476904bd850f` |
| `claim-total-v2` | `claim` | The total (replacement) | active | [`bundles/claim-total-v2.bundle.json`](https://notebook.typedstandards.org/bundles/claim-total-v2.bundle.json) | `33391191a5f2d50501c3492239a63b939d9625245f355336a9f25db9d390646e` |

Each withdrawn record is withdrawn under the publisher's key (`records/<name>.withdrawal.json`,
carried in its bundle's `lifecycleAttestations`). The seven records of the first signing that
`-v2` records replace are withdrawn as nonconformant to their profile; each reason, in full in
`signing-plan.json` and in its withdrawal, says which fields the record was signed with and names
its replacement ([why seven records are signed twice](#why-seven-records-are-signed-twice)).
`claim-peak-week` is withdrawn on purpose, with this reason:

> Withdrawn on purpose, to show the lifecycle: this claim counts weeks Sunday to Saturday, while the notebook sums Monday weeks, so its peak week (from Sunday 2025-11-30, 24,276 complaints) is not the notebook's. Restated by claim-peak-week-restated: the week from Monday 2025-01-06, 31,282 complaints.

The host's declaration, `records/host-declaration.signed.json` (envelope hash
`1860ca2e6a8b2635910b4e2d36c4926ecf2012e9a1790304029f9416284d7579`), is served at
`https://notebook.typedstandards.org/.well-known/typed-host.json` ([declaring this host](#declaring-this-host)).

## The corroboration

| Target | nodeId | Signer | Files |
|---|---|---|---|
| `claim-peak-week-restated` (withdrawn) | `755c53f387495ebefe4dee4887873b0ebc3bc0a9ea6d9b44da05171028273dfc` | `did:key:z6MkpwqTSjFrBvZUvFvWbPnMshnv4roqMSp6umQG6GMQ7ZGT` (the corroborator's key, not the publisher's) | `docs/attestations/claim-peak-week-restated-corroboration.json`, `docs/attestations/claim-peak-week-restated-corroboration.attest-stderr.txt` |
| `claim-peak-week-restated-v2` | `473e826d37a9ec9d1c8a7225ce5160251f118824871b89123e934985cf356833` | `did:key:z6MkpwqTSjFrBvZUvFvWbPnMshnv4roqMSp6umQG6GMQ7ZGT` (the corroborator's key) | `docs/attestations/claim-peak-week-restated-v2-corroboration.json`, `docs/attestations/claim-peak-week-restated-v2-corroboration.attest-stderr.txt` |

The first corroboration attests a record that is now withdrawn, and it stays served as it was. The
corroborator re-attested the replacement with the same scope and reasoning.

The corroboration is signed with `attest` under the corroborator's key. `attest` checks the node
offline before it prints it (`checkAttestationNode`), and the signing script keeps what it
printed on stderr beside the node. It is served as a file beside the bundles, at
`docs/attestations/<name>.json`, and its `nodeId` is in the target record's `extensions` in
`host.json` and `records.json`. It is not carried in the target's bundle, because CLI 0.4.0 and
host-core 0.1.4 carry no claim-to-claim node in a view
([typedstandards#122](https://github.com/npstorey/typedstandards/issues/122)), and CLI 0.4.0
cannot verify an attestation on its own after signing
([typedstandards#120](https://github.com/npstorey/typedstandards/issues/120)). So neither
`typedstandards-host verify` nor the browser verifier reads it.

## Declaring this host

The publisher's run signs this host's declaration, a `content/host/v1` record
(`typedstandards.declare`, CLI 0.4.0's `declare`), from the plan's `declaration`:
`hostIdentifier` `https://notebook.typedstandards.org`, the display name, and `listIn`
`["https://typedstandards.org"]`. It serves the declaration's commitment view at
`https://notebook.typedstandards.org/.well-known/typed-host.json`, naming the key registry
host-core serves on the same origin, `/.well-known/typed-publisher.json`, where the publisher's
key is active. host-core's `build` writes only bundles, the registry and the index, so it leaves
the file as it is, and `check` compares only those, so it does not read it; `docs/.nojekyll` keeps
Pages serving `.well-known/`.

typedstandards.org lists a host after its publisher check passes. `scripts/check_declaration.mjs`
reads the rules that check applies which need no network, over `docs/`: the declaration names the
origin it is served from (rule 2); its registry is on that origin, over https, and is the one
host-core serves, and the declaration's signature verifies there with the key active (rule 3);
`listIn` names `https://typedstandards.org`, and a display name is given (rule 4); it carries no
timestamp or log entry that could fail (rule 5); and its status (rule 6). Rule 1 (a public name,
not on a shared domain such as `github.io`) and the fetches need the live site. The test suite
makes each offline rule fail once.

**Getting listed** is a separate step, after the site is live: a pull request to
[npstorey/typedstandards](https://github.com/npstorey/typedstandards) that adds
`"https://notebook.typedstandards.org"` to `apps/web/declared-hosts.json`. Its `publisher-check`
fetches the declaration and the registry from the site and applies every rule. The pull request
and its commit stay public in that repository's history, even after a withdrawal.

**To withdraw** the declaration, add `"withdraw": {"reason": "<why>"}` to the plan's
`declaration` and run the publisher's mode again, dry run first. It signs an
`attestation/withdraws/v1` of the declaration under the publisher's key (the declaration's own key:
a withdrawal by any other key does not change its status) and serves the file again, carrying the
withdrawal; an index then does not list the host. The CLI's equivalent, by hand, where
`records/host-declaration.withdraw-input.json` names `targetNodeId` (the declaration's
`envelopeHash`), the `reason` and the declaration's `signer`:

```sh
op run --env-file="$HOME/.config/typedstandards/notebook-publisher.env" -- npx typedstandards withdraw --input records/host-declaration.withdraw-input.json > records/host-declaration.withdrawal.json
npx typedstandards view --signed records/host-declaration.signed.json --visibility public \
  --trust-registry-url https://notebook.typedstandards.org/.well-known/typed-publisher.json \
  --withdrawal records/host-declaration.withdrawal.json > docs/.well-known/typed-host.json
npx typedstandards verify --input docs/.well-known/typed-host.json --json   # lifecycle.status: "withdrawn"
```

To be listed again, sign a new declaration.

## Rerunning a pin against a moved source

**The 2025 query, a day apart: the same digest.** On 2026-12-20 at 16:52:59.434Z,
`typedstandards.pin` reran the exact URL in `analysis/data/noise-daily-2025.json.pin.json`. It read
HTTP 200, 19,635 bytes, SHA-256
`61a434a1e5a0e2a957ae4c88c29f0aa757a3f9cc1322d8cd341421a94d28c300`: the digest the `snapshot`
record signed, from the pin of 2026-12-19 at 20:51:26.495Z. The portal's `rowsUpdatedAt` had moved
from `1797647653` (2026-12-19T02:34:13Z) to `1797733981` (2026-12-20T02:33:01Z): the dataset was
reloaded between the two pins, and the 2025 rows this query reads came back byte for byte the same.

**A query whose window ends this week: the same digest twice, then a moved one.** The same `$select`, `$where`
type filter, `$group` and `$order`, with `created_date` from 2026-12-14T00:00:00 to
2026-12-20T23:59:59:

```text
https://data.cityofnewyork.us/resource/erm2-nwe9.json?$select=date_trunc_ymd(created_date)%20AS%20day,%20count(*)%20AS%20complaints&$where=starts_with(complaint_type,%20'Noise')%20AND%20created_date%20between%20'2026-12-14T00%3A00%3A00'%20and%20'2026-12-20T23%3A59%3A59'&$group=day&$order=day&$limit=1000
```

| `fetchedAt` | HTTP | Bytes | SHA-256 | `rowsUpdatedAt` |
|---|---|---|---|---|
| 2026-12-20T16:53:07.872Z | 200 | 330 | `46bee5392bb80e13781eabaff1dada9a2f2273de01d024d0acfbbc33dca05218` | `1797733981` |
| 2026-12-20T17:09:14.821Z | 200 | 330 | `46bee5392bb80e13781eabaff1dada9a2f2273de01d024d0acfbbc33dca05218` | `1797733981` |
| 2026-12-21T03:01:37.907Z | 200 | 385 | `1bb2d7665506df889ed5cdca8f1ad870efa23041d82b6eb01f75a1dede4d28f9` | `1797820339` |

The first two read six rows, 2026-12-14 to 2026-12-19; the last day counts 381 complaints, against 1,344
to 1,700 on each of the five days before it. Those two pins fall within one load of the dataset (the
same `rowsUpdatedAt`), so they read the same bytes.

The third pin, one attempt after the next portal load, read a different digest. The portal's
`rowsUpdatedAt` had moved from `1797733981` (2026-12-20T02:33:01Z) to `1797820339`
(2026-12-21T02:32:19Z). It read seven rows, 2026-12-14 to 2026-12-20: 2026-12-19 now counts 2,116
complaints where the first two pins read 381, and a row for 2026-12-20 counts 412. The rows for
2026-12-14 to 2026-12-18 read 1,346, 1,344, 1,392, 1,496 and 1,700. The first two pins' bytes were
not kept, so these five rows are compared with them only through the range above. The source
changed under the same URL: one day's count grew, and a new day was added.

These three pins are recorded here only: they are not committed as data, and no record signs them.

**How to read a rerun.** A pin's digest belongs to one retrieval: what the source served at
`fetchedAt`, under the portal load its `rowsUpdatedAt` names. A rerun that reads a different digest
is a different retrieval, not a broken record. The signed records name the committed snapshot's
digest, and they still verify against `analysis/data/noise-daily-2025.json`, whatever the live
source serves later.

## The served URLs and the badge

Under `https://notebook.typedstandards.org`, once Pages serves `docs/`:

| Record | Status | Bundle | Verifier |
|---|---|---|---|
| `notebook` | withdrawn | https://notebook.typedstandards.org/bundles/notebook.bundle.json | [verify](https://typedstandards.org/verify?url=https%3A%2F%2Fnotebook.typedstandards.org%2Fbundles%2Fnotebook.bundle.json) |
| `dashboard` | withdrawn | https://notebook.typedstandards.org/bundles/dashboard.bundle.json | [verify](https://typedstandards.org/verify?url=https%3A%2F%2Fnotebook.typedstandards.org%2Fbundles%2Fdashboard.bundle.json) |
| `chart` | withdrawn | https://notebook.typedstandards.org/bundles/chart.bundle.json | [verify](https://typedstandards.org/verify?url=https%3A%2F%2Fnotebook.typedstandards.org%2Fbundles%2Fchart.bundle.json) |
| `snapshot` | withdrawn | https://notebook.typedstandards.org/bundles/snapshot.bundle.json | [verify](https://typedstandards.org/verify?url=https%3A%2F%2Fnotebook.typedstandards.org%2Fbundles%2Fsnapshot.bundle.json) |
| `claim-peak-week` | withdrawn | https://notebook.typedstandards.org/bundles/claim-peak-week.bundle.json | [verify](https://typedstandards.org/verify?url=https%3A%2F%2Fnotebook.typedstandards.org%2Fbundles%2Fclaim-peak-week.bundle.json) |
| `claim-peak-week-restated` | withdrawn | https://notebook.typedstandards.org/bundles/claim-peak-week-restated.bundle.json | [verify](https://typedstandards.org/verify?url=https%3A%2F%2Fnotebook.typedstandards.org%2Fbundles%2Fclaim-peak-week-restated.bundle.json) |
| `claim-low-week` | withdrawn | https://notebook.typedstandards.org/bundles/claim-low-week.bundle.json | [verify](https://typedstandards.org/verify?url=https%3A%2F%2Fnotebook.typedstandards.org%2Fbundles%2Fclaim-low-week.bundle.json) |
| `claim-total` | withdrawn | https://notebook.typedstandards.org/bundles/claim-total.bundle.json | [verify](https://typedstandards.org/verify?url=https%3A%2F%2Fnotebook.typedstandards.org%2Fbundles%2Fclaim-total.bundle.json) |
| `notebook-v2` | active | https://notebook.typedstandards.org/bundles/notebook-v2.bundle.json | [verify](https://typedstandards.org/verify?url=https%3A%2F%2Fnotebook.typedstandards.org%2Fbundles%2Fnotebook-v2.bundle.json) |
| `dashboard-v2` | active | https://notebook.typedstandards.org/bundles/dashboard-v2.bundle.json | [verify](https://typedstandards.org/verify?url=https%3A%2F%2Fnotebook.typedstandards.org%2Fbundles%2Fdashboard-v2.bundle.json) |
| `chart-v2` | active | https://notebook.typedstandards.org/bundles/chart-v2.bundle.json | [verify](https://typedstandards.org/verify?url=https%3A%2F%2Fnotebook.typedstandards.org%2Fbundles%2Fchart-v2.bundle.json) |
| `snapshot-v2` | active | https://notebook.typedstandards.org/bundles/snapshot-v2.bundle.json | [verify](https://typedstandards.org/verify?url=https%3A%2F%2Fnotebook.typedstandards.org%2Fbundles%2Fsnapshot-v2.bundle.json) |
| `claim-peak-week-restated-v2` | active | https://notebook.typedstandards.org/bundles/claim-peak-week-restated-v2.bundle.json | [verify](https://typedstandards.org/verify?url=https%3A%2F%2Fnotebook.typedstandards.org%2Fbundles%2Fclaim-peak-week-restated-v2.bundle.json) |
| `claim-low-week-v2` | active | https://notebook.typedstandards.org/bundles/claim-low-week-v2.bundle.json | [verify](https://typedstandards.org/verify?url=https%3A%2F%2Fnotebook.typedstandards.org%2Fbundles%2Fclaim-low-week-v2.bundle.json) |
| `claim-total-v2` | active | https://notebook.typedstandards.org/bundles/claim-total-v2.bundle.json | [verify](https://typedstandards.org/verify?url=https%3A%2F%2Fnotebook.typedstandards.org%2Fbundles%2Fclaim-total-v2.bundle.json) |

The index is `https://notebook.typedstandards.org/records.json`, the key registry `https://notebook.typedstandards.org/.well-known/typed-publisher.json`, the
declaration `https://notebook.typedstandards.org/.well-known/typed-host.json`, and the corroborations
`https://notebook.typedstandards.org/attestations/claim-peak-week-restated-v2-corroboration.json` and
`https://notebook.typedstandards.org/attestations/claim-peak-week-restated-corroboration.json` (of the
withdrawn first signing).

`npx typedstandards-host links` prints each record's URL, verifier link and badge, as HTML and as
Markdown. The notebook's badge, at the top of this README:

```md
[![Verify this record with Typed Standards](https://typedstandards.org/badge/typed-standards-verify.svg)](<https://typedstandards.org/verify?url=https%3A%2F%2Fnotebook.typedstandards.org%2Fbundles%2Fnotebook-v2.bundle.json>)
```

The browser verifier fetches a bundle from another origin, so each URL must answer with
`Access-Control-Allow-Origin`. GitHub Pages sends `*`; check it once the site is live:

```sh
curl -sI -H 'Origin: https://typedstandards.org' "https://notebook.typedstandards.org/bundles/notebook-v2.bundle.json" | grep -i '^access-control-allow-origin'
```

## What the records prove

This describes what the checks establish over the served bundles, and what rests on a signer's
word.

- **Attested:** checkable by anyone from the served bundle. The row names the check.
- **Asserted:** stated inside the signed bytes, resting on the signer's word. No check
  establishes it.
- **Checked at signing:** checked by the CLI when it signed, and not checkable from what is
  served.
- **Host's statement:** served by the host, unsigned. It shows what the host says, not who holds
  the key.
- **Not covered:** nothing in this repository addresses it.

| Property | Status | Why |
|---|---|---|
| The bytes of each signed file | Attested (#3, #4, #1) | The record carries the file's exact UTF-8 bytes inline, under `raw-bytes/v1` (#3). #4 recomputes `contentHash.sha256` from those bytes, and #1 recomputes the envelope hash. The digest is the file's ordinary SHA-256, so `shasum -a 256 <file>` checks it without any Typed Standards code. |
| The signature over each record | Attested (#2) | Ed25519ph over the envelope-hash hex string. |
| The identifier is the key's | Attested (#14, #6) | #14 reads `key_derived_match`: the `did:key` is derived from the public key that signed. #6: the signature's `kid` equals `metadata.signingKeyId`. |
| A record is withdrawn, with its reason | Attested (#10), for what the bundle carries | The withdrawal is a signed attestation carried in the record's bundle; `verify` checks its signature and signer, and that the status it gives equals the one `records.json` states. A host could leave a withdrawal out, and the record's own signature cannot show that it was not withdrawn. |
| A restatement names the record it restates | Asserted | The restatement's package signs the withdrawn record's envelope hash under `extensions` and in `provenance`. No check follows the link. |
| Why the claim was withdrawn | Asserted | The withdrawal's reason says the correction was made on purpose, to show the lifecycle: the first claim counts Sunday weeks where the notebook sums Monday weeks. The reason is signed; nothing checks that it is true. Both claims' numbers are recomputable from the snapshot. |
| The host's declaration | Attested (#1, #2), with the key's status the host's statement | `typedstandards.verify` checks the declaration's envelope hash and signature. Its key is active only in the registry this host serves (#5, read by `scripts/check_declaration.mjs`). Being listed by typedstandards.org is that index's decision, after its own check. |
| A record's role | Asserted; the index's copy is the host's statement | Signed under `extensions["org.typedstandards.notebook"].role`; no check reads it. `host.json` and `records.json` repeat it for the display policy. |
| The source revision (`vcsRef`) | Asserted; not fetched | The repository URL, commit and path are signed as given. No check fetches the repository or compares the file at that commit. The pin table lets a reader recompute each file's SHA-256 from the repository at that commit. |
| The retrieval pins | Asserted | Each retrieval entry in `queries[]` (URL, SHA-256, byte length, HTTP status, retrieval time, and a portal's `rowsUpdatedAt` where it gave one) is a signed assertion. No check fetches the URL or recomputes the digest (spec §8.7.5 item 7). An inline snapshot's bytes are attested as the record's output (#4); the claim that the URL served them rests on the signer's word. |
| The step that produced each file | Asserted | Each step entry in `queries[]` names a program and pins each file it read by SHA-256 ([each record's step](#each-records-step)). No check reruns the program or recomputes an input's digest; the snapshot and the notebook are themselves signed records, so a reader can compare their content hashes with the pins. The trace `{"resourceSpans": []}` states that no trace was captured. |
| Why seven records were withdrawn and restated | Asserted | Each withdrawal's reason says its record was signed nonconformant to the `scripted-recomputation` profile (spec §8.7.5 item 7). The fields it names, `queries` and `trace`, are in the withdrawn record's signed package for anyone to read; no check tests the profile's item 7, so the reason is the publisher's statement ([why seven records are signed twice](#why-seven-records-are-signed-twice)). |
| The corroboration | Checked at signing; its `nodeId` in the index is the host's statement | `attest` checked the node's integrity and signature before printing it; the script keeps its stderr. It is served beside the bundle and not carried in it ([#122](https://github.com/npstorey/typedstandards/issues/122)); CLI 0.4.0 has no standalone check for it ([#120](https://github.com/npstorey/typedstandards/issues/120)). Its signer is a second pseudonymous `did:key`; that two keys signed does not show that two people did. |
| The served files are what host-core builds | Checked by `check`, not by a verifier | `check` rebuilds `docs/` from `host.json` and `records/` and compares byte for byte. The bundle's view fields that are not copied from the package (the title, the visibility, `trustRegistryUrl` and the registry copy) are the host's. `verify` checks that every copied field equals the package's. |
| The key is active | Host's statement | `.well-known/typed-publisher.json` lists the key as active from the first record's `createdAt`, and #5 reads `active`. That shows which host publishes the statement, not who holds the key. It is this example's statement, not a Typed Standards record, and not an endorsement by the specification or by typedstandards.org, although this host is a subdomain of it. |
| Who holds the keys | Not covered | The signers are pseudonymous `did:key`s. A `displayName` is self-described. |
| Revocation of a key | Not covered | A `did:key` has no rotation, and `host.json` has no field to mark a key revoked. Anyone who holds a leaked seed can sign as its identifier. |
| Capture method and producer profile | Asserted (#15) | #15 reads `ok`: `script-run` is a value the `scripted-recomputation` profile allows. The label is signed, but no check establishes it. |
| The display policy | Host's statement | `host-policy.json` is this host's rule for what a page shows. It is not signed, and no verifier reads it. |
| When a record existed | Not covered | #7 does not apply: no RFC 3161 token was requested. `createdAt` is the signer's own claim. |
| Inclusion in a transparency log | Not covered | #8 does not apply: no transparency-log entry was submitted. |
| That any statement in a file is correct | Not covered | A signature shows the bytes are unchanged since signing, not that they are true. |

## Visibility is host-wide

`visibility` in `host.json` is every record's disclosure state: host-core 0.1.4 has no
per-record visibility. It is `public`.

## Regenerate the golden

`verify-output.txt` is `typedstandards-host verify`'s output on `docs/`. The signing script
rewrites it on every run that changes `docs/`. After any other change that alters it (a
host-core upgrade, a new Node major, a hand edit to `host.json`), regenerate it and review the
diff:

```sh
npx typedstandards-host build
npx typedstandards-host check
npx typedstandards-host verify > verify-output.txt
git diff verify-output.txt
```

## License

MIT
