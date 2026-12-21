# Local-first factory engine

The repository is the durable factory. The Hangar website is an optional view
over it, not a runtime dependency. A clean clone can inspect all 100 stations,
verify their contracts, create hash-bound work packages and operate the existing
append-only workflow without a hosted site, GitHub API, OpenAI account or any
other model provider.

## Engine shape

```text
100-station catalogue + generated contracts
                    |
                    v
          enginectl / factoryctl
             |             |
             v             v
  portable work package   governed event ledger
  (construction only)     (claims, attempts, reruns, disputes)
             |             |
             +------ optional adapters ------+
                    GitHub / Hangar / CI
```

There is one governed state machine. The engine front door delegates lifecycle
commands to `control_plane`; it does not maintain a competing database. GitHub
is useful for distributing source, issues and reviews, but a pull request is not
a scientific result and GitHub is not the scientific system of record.

The frozen pilot dispatches through Work Order Envelope v2. Before an attempt
can start, an administrator binds its exact local command, working directory,
interfaces, wall-time/output/cost limits and stop rules to the work claim; the
human then releases it with a capability kept out of the public ledger.

Every new agent runner also faces the separate universal dispatch-budget gate.
It admits a runner only if all 18 time, compute, spend, tool, filesystem,
network, hazard and stop dimensions are enforced. `LOCAL_MONITORED_V1` proves
only four and is therefore rejected for process execution. The frozen pilot is
not modified, silently upgraded or made promotion-grade.

Disputed public decisions can also enter a separate conflict-independent appeal
ledger. It rejects any named requester, author, validator or materially involved
reviewer from the panel, requires separate reviewer evidence commitments and
allows only unanimity or a return to diagnosis. It cannot change scientific
standing automatically; a correction still requires the separate correction
ledger.

## Start from a clean clone

The examples below use the patched successor pilot. Follow
[`environments/README.md`](environments/README.md) for the separate research and
maintenance interpreters, state locations and historical inspection rules.
The old `factory/requirements.lock` and pilot remain unchanged. The engine checks
the successor profile before governed workflow or fixture execution.

From the repository root on Windows PowerShell:

```powershell
python -m venv factory\state\environments\pilot-002\.venv
factory\state\environments\pilot-002\.venv\Scripts\python.exe -m pip install -r factory\environments\versions\wb001-pilot-002-v1\requirements.lock
factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py doctor
factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py quality
factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py list --entry-ready
factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py inspect WB-013
```

On Linux or macOS, replace `factory\state\environments\pilot-002\.venv\Scripts\python.exe` with
`factory/state/environments/pilot-002/.venv/bin/python` and use `/` in paths.

`doctor` verifies the source catalogue commitment, root station manifest, all
100 contract commitments, their closed JSON Schema and every generated kit file.
It also reports the operating boundary: currently 100 stations, three runnable
entry gates and zero stations authorised for live research.

These discovery commands do not create local state. To verify a ledger as part
of the same diagnostic, pass it explicitly:

```powershell
factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py doctor `
  --ledger factory\state\pilot_events.jsonl
```

## Inspect Factory quality

`quality` verifies the 28-control Open Factory profile, its exact standard,
every cited evidence hash, derived outcome counts, current station readiness and
certification prerequisites:

```powershell
factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py quality
factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py quality --json
```

The current result is `FOUNDATION_ONLY`: 21 controls meet their declared
minimum, five remain partial and two are blocked. Operational, scientific and
independent-audit certification remain false. Passing the command verifies that
this self-assessment is internally honest; it does not certify the Factory.

## Search retained negative results

Failed hypotheses, measured boundaries, no-gain results and unrunnable paths
are useful factory output. Search their public metadata without opening private
evidence or changing the append-only ledger:

```powershell
factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py negative-results `
  --ledger factory\state\pilot_events.jsonl `
  --query "small block header" `
  --classification HYPOTHESIS_REJECTED
```

Exact filters are also available for `--round`, `--work-unit` and
`--reason-code`; use `--json` for machine-readable output. Query words are
case-insensitive and all must occur somewhere in the public attempt ID, round,
work unit, author, classification, reason, hypothesis or summary. Results are
newest first and expose content hashes rather than private evidence contents.
The command verifies the ledger hash chain before searching it and performs no
writes.

## Correct public artifacts without erasing history

`correction-append` writes a universal correction record to a separate public
hash chain. Its target is an immutable artifact ID and SHA-256, not a mutable
database row. Corrigenda, rights corrections and supersessions must name
different replacement bytes. Invalidations and retractions cannot carry a
replacement, and terminal standing cannot be restored in v1.

```powershell
factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py correction-append `
  --ledger factory\state\public\corrections.jsonl `
  --draft factory\corrections\correction-draft.example.json

factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py correction-verify `
  --ledger factory\state\public\corrections.jsonl

factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py correction-history `
  --ledger factory\state\public\corrections.jsonl
```

The history view reports the standing recorded at every step and the current
standing derived from the whole verified chain. Original bytes are never
rewritten. Identity and authority fields are accountable assertions, not proof
that an actor is independent or legally entitled to act. Correction records
carry zero scientific standing and cannot promote an artifact.

## Route a disputed decision without self-review

`appeal-append` records a final public procedural appeal only after a
conflict-exclusion check. The requester and all named materially involved
authors, validators and reviewers are structurally excluded from the panel.
Every assigned reviewer declares no material conflict and commits a distinct
evidence hash. A split returns to diagnosis; it is never turned into a majority
vote. A unanimous procedural uphold still requires a separate correction or
remedy record.

```powershell
factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py appeal-append `
  --ledger factory\state\public\appeals.jsonl `
  --draft factory\appeals\appeal-draft.example.json

factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py appeal-verify `
  --ledger factory\state\public\appeals.jsonl

factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py appeal-history `
  --ledger factory\state\public\appeals.jsonl `
  --outcome RETURN_FOR_DIAGNOSIS
```

The ledger verifies the shape and declared exclusion boundary; it cannot prove
that a local identity record represents a distinct human, proves impartiality
or supplies legal authority. Appeal records carry zero scientific standing and
never automatically change an artifact's standing.

## Disclose material support without changing truth gates

`support-append` records a public factual declaration of funding, compute
credits, provider subsidies, donated materials, institutional relationships or
decision conflicts at a Factory, workbench or governance-decision scope.

```powershell
factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py support-append `
  --ledger factory\state\public\support-disclosures.jsonl `
  --draft factory\disclosures\support-disclosure.example.json

factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py support-verify `
  --ledger factory\state\public\support-disclosures.jsonl

factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py support-history `
  --ledger factory\state\public\support-disclosures.jsonl `
  --scope-id research-factory
```

The ledger is append-only: `DECLARE` opens a relationship, `AMEND` changes a
material public fact and `END` closes it without deleting history. It stores no
private contracts or secrets. Its locked boundary says plainly that no record
changes measurement, scientific gates or promotion; it also cannot establish
validator independence, authority, legal clearance or scientific validity.

## Admit agent work only inside a complete budget

`dispatch-budget-verify` checks a closed, self-hashed budget tied to one work
order, one accountable human and one retained release capability. The agent
cannot add tools, broaden paths, change network access, spend more, extend its
shift or alter its evidence class.

```powershell
factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py dispatch-profiles

factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py dispatch-budget-verify `
  --budget factory\dispatch\dispatch-budget.example.json

factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py dispatch-preflight `
  --budget factory\dispatch\dispatch-budget.example.json `
  --profile profile:no-execution-dry-run-v1 `
  --output factory\state\dispatch-dry-run-ticket.json `
  --require-authorized

factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py dispatch-ticket-verify `
  --budget factory\dispatch\dispatch-budget.example.json `
  --ticket factory\state\dispatch-dry-run-ticket.json
```

The dry-run profile grants no execution. The frozen local process profile
returns a hash-bound rejection naming each unenforced dimension. A separate
container-commissioning profile can issue a ticket, subject to the adapter's
additional host checks and explicit human release; see
[`dispatch/README.md`](dispatch/README.md). None of these profiles grants
scientific evidence, independent reproduction or promotion standing.

## Allowlisted fixture packet adapters

`packet` is the factory-level control plane for the few packets that are safe
to commission from a clean checkout. It is deliberately an allowlist, not a
generic command runner: an operator may select `WB-001` or `WB-013`, but cannot
substitute a script, candidate, dataset or command-line argument. The only
permitted rehearsals use a `demo:` identity and their checked-in known-safe
fixtures.

The two initial adapters live in the hash-bound
[`fixture_packets/`](fixture_packets/) registry. A future workbench joins by
copying its versioned adapter template, locking its reviewed runner and inputs,
adding that manifest to the registry and proving the complete fixture path in a
test; it does not require an engine-code change. The registry format accepts
only the fixed `build`, `verify` and `rehearse` command grammar, and it is still
subject to normal source review.

```powershell
factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py packet list

# Validates a prospective manifest; it neither registers nor runs it.
factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py packet draft-check `
  --adapter factory\fixture_packets\adapters\wb001-reference-fixture.json

# After validating a new unregistered adapter, produce a registry entry only.
# The planner refuses replacements and writes nothing.
factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py packet registration-plan `
  --adapter factory\fixture_packets\adapters\wb002-proposed-fixture.json

# Exercises every registered known-safe fixture. It is construction commissioning only.
factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py packet commission-all `
  --operator demo:local-commissioning `
  --output state\fixture-packet-commissioning

factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py packet build `
  --workbench WB-001 `
  --output packages\wb001-reference-fixture
factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py packet verify `
  --workbench WB-001 `
  --package packages\wb001-reference-fixture
factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py packet rehearse `
  --workbench WB-001 `
  --package packages\wb001-reference-fixture `
  --operator demo:alice `
  --output packages\wb001-reference-fixture-rehearsal.json
```

The same three commands work for `WB-013`. Every packet response carries a
construction boundary: it is not scientific evidence, not an independent
reproduction, not promotion-eligible and not authorisation for live research.
GitHub Actions runs both checked-in fixtures from a fresh checkout so a broken
adapter is caught before it is relied upon by a real contributor.

## Clock in and hand over without the website

`enginectl.py shift` joins the registered fixtures, environment checks,
existing shift-report contract and portable packages into a local construction
journey: `tasks`, `start`, `run`, `finish`, `inspect`, `export`, `verify`, `resume`.
Start with [`engine/SHIFTS.md`](engine/SHIFTS.md) for commands and recovery limits.

This is not a new scientific state machine or an exclusive work queue. It offers
only the reviewed WB-001 and WB-013 fixtures, preserves failed/interrupted work,
and keeps every scientific/promotion field false. Another operator can inspect
and resume the verified handover without the Hangar or an AI provider. Different
demo labels never establish two independent humans.

## Search construction handovers

Use [`enginectl.py memory`](engine/MEMORY.md) to import closed shift packages,
search across their histories, verify the library or rebuild its index. The
library is local and separate from the governed `negative-results` ledger.
Search keeps shared history, distinct attempts and divergent continuations
traceable to their stored evidence. It never runs a fixture or changes standing.

## Portable construction packages

The portable package command copies a local evidence file or directory into a
closed bundle. It records exact commands, seeds, a bounded environment record,
the current station contract and schema, a per-file manifest and top-level
SHA-256 commitments.

```powershell
factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py package `
  --workbench WB-013 `
  --attempt attempt:alice-first-fixture `
  --operator human:alice `
  --summary "Ran the published known-answer TSP fixture." `
  --command "python factory/workbenches/wb013_travelling_salesperson_route_kernel/scripts/run_entry_gate.py --fixture --output work/result.json" `
  --source work `
  --output packages\alice-first-fixture

factory\state\environments\pilot-002\.venv\Scripts\python.exe factory\enginectl.py verify `
  packages\alice-first-fixture
```

Package verification does not trust filenames or the author's claim. It rejects
changed bytes, missing or extra files, symbolic links, path escapes, duplicate
JSON keys, schema drift and broken commitments. It separately reports whether
the embedded contract matches the repository's current station commitment; a
structurally valid historical bundle with `current_contract_match: false` must
not be treated as current work.

Packaging is not redaction. Review the selected files and command strings before
sharing a bundle; never package credentials, hidden evaluator inputs, private
identity records or confidential invention details.

Portable packages deliberately carry `scientific_evidence: false`,
`counts_as_independent_reproduction: false` and `eligible_for_promotion: false`.
They are useful shift hand-offs and construction records. They cannot bypass
station readiness, human independence, blind commitment, the two-rerun gate or
the central evaluator. Once a station is genuinely live, its scientific artifact
must enter through a versioned round and the governed lifecycle described in
[`control_plane/README.md`](control_plane/README.md).

## Governed lifecycle compatibility

Installing the project in editable mode exposes the combined command:

```powershell
Push-Location factory
.\state\environments\pilot-002\.venv\Scripts\python.exe -m pip install --no-deps --editable .
.\state\environments\pilot-002\.venv\Scripts\factoryctl.exe doctor
.\state\environments\pilot-002\.venv\Scripts\factoryctl.exe status --round WB001-PILOT-002
Pop-Location
```

The version-pinned `factory/factoryctl.py` wrapper and the files under
`control_plane/` remain byte-for-byte compatible with frozen Pilot Round 1.
`enginectl.py` is the new clean-clone front door: local commands are handled by
the engine facade and all established lifecycle commands are passed to that same
frozen control plane, with the successor environment/round guard and separate
state under `state/WB001-PILOT-002/`. Use the successor round document when
opening new work; historical ledgers remain readable by explicit path.

## What survives loss of hosted services

If the current paid site is cancelled, the public repository, station contracts,
entry fixtures, CLI, local ledgers, evidence stores and test suite continue to
work. Only that hosted visual interface disappears. A future website can be
rebuilt from repository data or attached as another read-only adapter without
changing the evidence rules.
