"""Offline, rebuildable search over explicitly imported construction handovers."""
from __future__ import annotations

from collections import defaultdict
from contextlib import contextmanager
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from control_plane.common import ContractError, canonical_json_bytes, validate_sha256
from .portable import MAX_JSON_BYTES, _is_link_like
from .shifts import BOUNDARY, OUTCOMES, ShiftWorkflow, safe_path, session_lock, timestamp

LIBRARY_MARKER = b"FACTORY_CONSTRUCTION_MEMORY_V1\n"


def _project(packages: dict[str, list[dict]]) -> dict:
    """Use reports, not filenames, timestamps or operator labels, as identity."""
    rows = {}
    children = defaultdict(set)
    for digest, history in sorted(packages.items()):
        for depth, item in enumerate(reversed(history)):
            shift = item["shift"]
            session = shift["session"]
            report = shift["reports"][-1]
            key = report["reportSha256"]
            parent = report["previousReportSha256"]
            children[report["workOrderId"], parent].add(key)
            row = rows.setdefault(key, {
                "report_sha256": key, "report_id": report["reportId"],
                "work_order_id": report["workOrderId"], "sequence": report["reportSequence"],
                "previous_report_sha256": parent, "created_at": report["createdAt"],
                "workbench": session["workbench"], "operator": session["operator"],
                "outcome": report["outcomeClass"],
                "summary": " ".join(attempt["result"] for attempt in report["attemptedWork"]),
                "blockers": [b["description"] for b in report["blockers"]],
                "next_leads": [lead["lead"] for lead in report["nextLeads"]],
                "sources": [],
            })
            # Relative to the library: both direct and embedded packages are
            # independently inspectable via shift verify, even after relocation.
            row["sources"].append({
                "package": f"packages/{digest}" + "/evidence/files/previous" * depth,
                "package_sha256": item["package"]["package_sha256"],
                "evidence_sha256": item["package"]["evidence_sha256"],
                "session_id": session["session_id"], "run_state": shift["run_state"],
                "environment": session["environment"]["environment_id"],
            })
    for key, row in rows.items():
        order = row["work_order_id"]
        row["children"] = sorted(children.get((order, key), set()))
        siblings = children[order, row["previous_report_sha256"]]
        row["siblings"] = sorted(siblings - {key})
        row["sources"].sort(key=lambda source: (len(source["package"]), source["package"]))
        row["multiple_evidence_versions"] = len({s["evidence_sha256"] for s in row["sources"]}) > 1
    ordered = sorted(rows.values(), key=lambda r: (timestamp(r["created_at"]), r["report_sha256"]), reverse=True)
    return {"schema_version": 1, "packages": sorted(packages), "reports": ordered,
            "forks": sum(len(group) > 1 for group in children.values()), "boundary": dict(BOUNDARY)}


class ShiftMemory:
    """The stored packages are authoritative. Never trust paths or text from the cache."""

    def __init__(self, factory_root: Path, library: Path):
        self.root = safe_path(library)
        self.packages = self.root / "packages"
        self.index = self.root / "index.json"
        self.workflow = ShiftWorkflow(factory_root)

    @contextmanager
    def _locked(self, *, create: bool = False):
        safe_path(self.root)
        marker = self.root / "library.version"
        if create and not self.root.exists():
            self.root.mkdir(mode=0o700, parents=True)
            self.packages.mkdir()
            with (self.root / ".lock").open("xb") as stream:
                stream.write(b"0")
            with marker.open("xb") as stream:
                stream.write(LIBRARY_MARKER)
        if (not self.root.is_dir() or not safe_path(self.packages).is_dir()
                or not safe_path(marker).is_file() or marker.stat().st_nlink != 1
                or marker.stat().st_size != len(LIBRARY_MARKER) or marker.read_bytes() != LIBRARY_MARKER):
            raise ContractError("missing memory library; import into a new dedicated directory")
        with session_lock(self.root, label="memory library"):
            if _is_link_like(self.index) or (self.index.exists() and (
                not self.index.is_file() or self.index.stat().st_nlink != 1
            )):
                raise ContractError("memory index must be a regular, unlinked file")
            yield

    def _scan(self) -> dict[str, list[dict]]:
        histories = {}
        paths = sorted(self.packages.iterdir())
        if not paths:
            return histories
        for path in paths:
            validate_sha256(path.name, field="stored package directory")
        for path, history in self.workflow.verified_histories(paths).items():
            if history[-1]["package"]["package_sha256"] != path.name:
                raise ContractError(f"stored handover does not match directory {path.name}")
            histories[path.name] = history
        return histories

    def _checked(self, histories: dict) -> dict:
        # Check completeness as well as each hit: a forged index must not be
        # able to silently suppress a negative result or an entire branch.
        expected = _project(histories)
        data = canonical_json_bytes(expected) + b"\n"
        if not self.index.is_file() or self.index.stat().st_size != len(data) or self.index.read_bytes() != data:
            raise ContractError("memory index missing, changed or stale; check stored packages and run memory rebuild")
        return expected

    def _publish(self, projection: dict, staging: Path, *, package: str | None = None) -> None:
        draft = staging / "index.json"
        data = canonical_json_bytes(projection) + b"\n"
        if len(data) > MAX_JSON_BYTES:
            raise ContractError("memory index exceeds 16 MiB; use a separate library")
        with draft.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        # Publish evidence first. A crash in between leaves a complete
        # handover recoverable by rebuild, never a dangling search hit.
        if package is not None:
            (staging / "handover").rename(self.packages / package)
        os.replace(draft, self.index)

    def _summary(self, view: dict) -> dict:
        return {"schema_version": 1, "library": str(self.root), "packages": len(view["packages"]),
                "reports": len(view["reports"]), "forks": view["forks"], "boundary": dict(BOUNDARY)}

    def add(self, package: Path) -> dict:
        package = safe_path(package)
        if self.root.is_relative_to(package) or package.is_relative_to(self.root):
            raise ContractError("import source and memory library must be separate directories")
        original = self.workflow.verify_handover(package)
        digest = original["package"]["package_sha256"]
        with self._locked(create=True):
            histories = self._scan()
            if histories or self.index.exists():
                before = self._checked(histories)
            else:
                before = _project({})
            if digest in histories:
                return {**self._summary(before), "imported": False, "new_reports": 0, "package_sha256": digest}
            with TemporaryDirectory(dir=self.root, prefix=".import-") as temporary:
                staging = Path(temporary)
                copy = staging / "handover"
                shutil.copytree(package, copy, symlinks=True, copy_function=shutil.copyfile)
                history = self.workflow.verified_histories([copy])[copy]
                if history[-1]["package"]["package_sha256"] != digest:
                    raise ContractError("handover changed during import")
                histories[digest] = history
                view = _project(histories)
                self._publish(view, staging, package=digest)
            return {**self._summary(view), "imported": True, "package_sha256": digest,
                    "new_reports": len(view["reports"]) - len(before["reports"])}

    def verify(self) -> dict:
        with self._locked():
            return {**self._summary(self._checked(self._scan())), "valid": True}

    def rebuild(self) -> dict:
        with self._locked():
            view = _project(self._scan())
            with TemporaryDirectory(dir=self.root, prefix=".rebuild-") as temporary:
                self._publish(view, Path(temporary))
            return {**self._summary(view), "rebuilt": True}

    def search(self, *, workbench: str | None = None, operator: str | None = None,
               outcome: str | None = None, blocker: str | None = None, query: str | None = None,
               limit: int = 50) -> dict:
        if not 1 <= limit <= 500:
            raise ContractError("memory search limit must be between 1 and 500")
        if outcome is not None and outcome not in OUTCOMES:
            raise ContractError("unknown shift outcome")
        if workbench is not None:
            workbench = self.workflow.portable.catalogue.resolve(workbench)["workbench_code"]
        terms = (query or "").casefold().split()
        with self._locked():
            view = self._checked(self._scan())
        matches = []
        for row in view["reports"]:
            if any(value is not None and row[key] != value for key, value in (
                ("workbench", workbench), ("operator", operator), ("outcome", outcome),
            )):
                continue
            if blocker is not None and not any(blocker.casefold() in b.casefold() for b in row["blockers"]):
                continue
            text = "\n".join([row["workbench"], row["operator"], row["outcome"], row["work_order_id"],
                              row["report_id"], row["report_sha256"], row["summary"],
                              *row["blockers"], *row["next_leads"]]).casefold()
            if all(term in text for term in terms):
                matches.append(row)
        return {**self._summary(view), "total_matches": len(matches), "returned": min(limit, len(matches)),
                "results": matches[:limit]}


def display(view: dict) -> str:
    action = "Verified"
    if "imported" in view:
        action = f"Imported ({view['new_reports']} new reports)" if view["imported"] else "Already imported"
    elif "rebuilt" in view:
        action = "Rebuilt"
    lines = [f"{action} | Handovers: {view['packages']} | Reports: {view['reports']} | Forks: {view['forks']}",
             f"Library: {view['library']}"]
    if "results" in view:
        lines.append(f"Showing {view['returned']} of {view['total_matches']} matches (newest first)")
    for row in view.get("results", []):
        lines.extend(["", f"{row['workbench']} | {row['outcome']} | {row['operator']} | {row['created_at']}",
                      f"{row['work_order_id']} #{row['sequence']} | {row['report_id']} | {row['report_sha256']}",
                      row["summary"], *[f"Blocker: {b}" for b in row["blockers"]],
                      *[f"Next: {lead}" for lead in row["next_leads"]]])
        if row["siblings"]:
            lines.append("Other branches: " + ", ".join(row["siblings"]))
        if row["children"]:
            lines.append("Follow-ups: " + ", ".join(row["children"]))
        if row["multiple_evidence_versions"]:
            lines.append("Different evidence for the same report; inspect each source.")
        for source in row["sources"]:
            path = Path(view["library"]) / source["package"] / "evidence/files/close.json"
            lines.append(f"Evidence ({source['run_state']}, {source['environment']}): {path}")
    lines.append("Construction only. No scientific standing or proof of independent operators.")
    # Untrusted handover text must not inject terminal control sequences.
    return "\n".join("".join(c if c.isprintable() else " " for c in line) for line in lines)
