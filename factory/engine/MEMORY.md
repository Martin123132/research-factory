# Searchable factory memory

**What has already been tried on this bench? What blocked it? Where can I pick up?**

Import a [closed shift handover](SHIFTS.md), not an open session, a plain report
or a whole inbox. The engine copies the selected package and searches all its
earlier shifts too. It never runs imported code or commands, starts a shift,
uploads records, or reads the governed ledger. No website, model or account is
needed. Use `negative-results` separately for governed experiments.

## First search

From the repository root, after [setting up Python](../environments/README.md)
and exporting the example in [Engine-only shifts](SHIFTS.md):

```powershell
$python = 'factory/state/environments/engine-v3/.venv/Scripts/python.exe'
& $python factory/enginectl.py memory import --package factory/state/alice-handover-001
& $python factory/enginectl.py memory search --workbench WB-013
& $python factory/enginectl.py memory search --query 'TSP fixture' --operator demo:alice
& $python factory/enginectl.py memory search --outcome BLOCKED --blocker 'cache' --json
& $python factory/enginectl.py memory verify
```

On Linux use `factory/state/environments/engine-v3/.venv/bin/python` in place of
`& $python`. The pilot-002 interpreter also works. All four commands accept
`--json` and `--library PATH`. By default the first import creates
`factory/state/memory` (ignored by Git). Choose a **new, dedicated** directory
outside each source package for a separate library; use the same path on later
commands. Keep it local and private. Reports may contain sensitive text, and
the original packages may include paths and commands. This is not redaction.

Repeat import for each package you select. Search without filters lists the
latest reports first by reported creation time, with the report hash as a
deterministic tie-breaker. The default limit is 50; use `--limit 1` to `500`.
All supplied filters must match:

- `--workbench` accepts a catalogue code, number or slug. `--operator` is exact.
- `--outcome`: `PROGRESS`, `NO_GAIN`, `BLOCKED` or `UNRUNNABLE`.
- `--blocker` matches a case-insensitive substring of a blocker description.
- `--query` requires every word, case-insensitively, across the summary,
  blockers, next leads, bench, operator, outcome, work order, report ID or hash.
  It does not search arbitrary evidence files or private holdouts.

## Inspect a hit

Human output points to the stored `close.json` containing the report and file
inventory. To verify the handover behind a hit, use its package path:

```powershell
$hits = & $python factory/enginectl.py memory search --workbench WB-013 --json | ConvertFrom-Json
if ($hits.returned -gt 0) {
    $package = Join-Path $hits.library $hits.results[0].sources[0].package
    & $python factory/enginectl.py shift verify --package $package
}
```

Each source records its package hash, evidence hash, session ID, execution state
and environment. A report can record useful work with `NOT_RUN`. Check the
state before interpreting a summary. A next lead is a suggestion, not a finding.
To continue, deliberately [resume](SHIFTS.md#handover-and-resume) a compatible
package into a fresh directory outside the library. Retired environments remain
inspectable only. Changing a demo label is not proof of a different person.

The same package hash is imported once. A re-export or shared ancestor can
have several source paths but only one row per report hash. Separate shifts
with identical text stay separate. Follow-ups link to their parent and siblings
by hash; search those hashes to trace a fork. No branch wins automatically.
Different evidence for the same report is flagged and retained for inspection.
Construction records never count as scientific evidence or reproduction.

## Verification and recovery

The library stores complete copies in `packages/<package SHA-256>/`. Back up the
whole library, including `library.version` and `.lock`. The search index is
disposable. Every search and verification checks **all** stored handovers and
compares the expected index byte for byte, even for filtered-out reports.
This costs time proportional to the evidence checked; use separate libraries
for large collections. The index is limited to 16 MiB. [Per-package limits](SHIFTS.md#limits-and-recovery)
still apply. A local OS lock serializes cooperating commands. Use a local disk.

If the index is lost, corrupt or stale after an interruption, check that the
expected handover directories are present and restore missing copies from
backup **before** rebuilding:

```powershell
& $python factory/enginectl.py memory rebuild
& $python factory/enginectl.py memory verify
```

Rebuild reads only complete handovers in `packages/` and replaces only
`index.json`. Invalid packages block it. It cannot reconstruct deleted packages
or detect removal of a whole history once its index is also gone. Restore the
original packages or import backups into a fresh library; do not edit a report
to make verification pass. Hashes detect inconsistency, not authorship or a
complete rewrite by someone with access to the library.
