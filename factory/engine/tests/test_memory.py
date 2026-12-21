from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from control_plane.common import ContractError, canonical_json_bytes, sha256_bytes, sha256_file, write_json
from engine.cli import main
from engine.environments import LEGACY_PROFILE, check_runtime
from engine.fixture_packets import FixturePacketController
from engine.memory import ShiftMemory, display
from engine.shifts import ShiftWorkflow, inventory, now, sealed, session_lock

ROOT = Path(__file__).resolve().parents[2]


class MemoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixtures = tempfile.TemporaryDirectory()
        cls.addClassCleanup(fixtures.cleanup)
        cls.base = Path(fixtures.name)
        cls.workflow = ShiftWorkflow(ROOT)

        def handover(name, outcome, *, previous=None, operator="demo:alice", bench="WB-013"):
            session, package = cls.base / name, cls.base / (name + "-export")
            cls.workflow.start(output=session, previous=previous, workbench=bench, operator=operator)
            cls.workflow.finish(session, outcome=outcome, summary="Inspected the fixture.",
                                blocker="Missing local cache." if outcome in {"BLOCKED", "UNRUNNABLE"} else None,
                                next_lead="Check the pinned version.")
            cls.workflow.export(session, package)
            return package

        cls.first = handover("first", "BLOCKED")
        cls.bob = handover("bob", "NO_GAIN", previous=cls.first, operator="demo:bob")
        cls.eve = handover("eve", "PROGRESS", previous=cls.first, operator="demo:eve")
        cls.other = handover("other", "UNRUNNABLE", bench="WB-001")
        cls.repeat = handover("repeat", "BLOCKED")

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.library = self.root / "memory"
        self.memory = ShiftMemory(ROOT, self.library)

    def invoke(self, *args, status=0):
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(["memory", *args, "--library", str(self.library)])
        self.assertEqual(status, code, stderr.getvalue())
        if status:
            self.assertEqual("", stdout.getvalue())
            return stderr.getvalue()
        return stdout.getvalue()

    def test_resumed_first_shared_history_branches_and_separate_attempts(self):
        with patch.object(FixturePacketController, "execute", side_effect=AssertionError("ran imported work")):
            self.assertEqual(2, self.memory.add(self.bob)["new_reports"])
            self.assertEqual(1, self.memory.add(self.eve)["new_reports"])
            self.assertEqual(0, self.memory.add(self.first)["new_reports"])
            self.assertEqual(1, self.memory.add(self.repeat)["new_reports"])
            self.assertEqual(1, self.memory.add(self.other)["new_reports"])
            result = self.memory.search(workbench="13")
        self.assertFalse(any(result["boundary"].values()))
        self.assertEqual((5, 5, 1, 4), tuple(result[k] for k in ("packages", "reports", "forks", "total_matches")))
        repeat, eve, bob, first = result["results"]
        self.assertNotEqual(first["report_sha256"], repeat["report_sha256"])
        self.assertEqual(first["summary"], repeat["summary"])
        self.assertEqual([bob["report_sha256"]], eve["siblings"])
        self.assertEqual([eve["report_sha256"]], bob["siblings"])
        self.assertCountEqual(first["children"], [bob["report_sha256"], eve["report_sha256"]])
        self.assertEqual(first["report_sha256"], bob["previous_report_sha256"])
        self.assertEqual(3, len(first["sources"]))
        self.assertFalse(first["multiple_evidence_versions"])
        for source in first["sources"]:
            package = self.library / source["package"]
            self.assertEqual("NOT_RUN", source["run_state"])
            self.assertEqual(first["report_sha256"], json.loads(
                (package / "evidence/files/close.json").read_text())["report"]["reportSha256"])
            self.assertEqual(source["package_sha256"], json.loads((package / "package.json").read_text())["package_sha256"])
        self.assertIn("Other branches:", display(result))
        self.assertIn("Follow-ups:", display(result))

    def test_cli_filters_relocation_copy_idempotence_and_read_only_search(self):
        source = shutil.copytree(self.bob, self.root / "inbox")
        added = json.loads(self.invoke("import", "--package", str(source), "--json"))
        self.assertTrue(added["imported"])
        source.rename(self.root / "moved")
        before = inventory(self.library)
        self.assertIn("Already imported", self.invoke("import", "--package", str(self.bob)))
        result = json.loads(self.invoke("search", "--workbench", "wb013", "--operator", "demo:alice",
                                       "--outcome", "blocked", "--blocker", "CaChE",
                                       "--query", "pinned INSPECTED missing", "--json"))
        self.assertEqual(1, result["total_matches"])
        row = result["results"][0]
        self.assertEqual("BLOCKED", row["outcome"])
        self.assertIn("/previous", row["sources"][0]["package"])
        self.assertEqual(0, self.memory.search(query="cache unknown")["total_matches"])
        self.assertEqual(0, self.memory.search(operator="demo:bob", blocker="cache")["total_matches"])
        self.assertEqual(0, self.memory.search(outcome="PROGRESS")["total_matches"])
        self.assertIn("Showing 1 of 2", self.invoke("search", "--limit", "1"))
        self.assertIn("Next: Check the pinned version.", self.invoke("search", "--query", row["report_sha256"]))
        self.assertTrue(json.loads(self.invoke("verify", "--json"))["valid"])
        self.assertEqual(before, inventory(self.library))
        moved = self.library.rename(self.root / "relocated")
        self.assertTrue(ShiftMemory(ROOT, moved).verify()["valid"])

    def test_rebuild_after_index_loss_or_forgery_is_deterministic(self):
        self.memory.add(self.bob)
        expected = self.memory.index.read_bytes()
        old = inventory(self.memory.packages)
        self.memory.index.unlink()
        self.assertIn("rebuild", self.invoke("search", status=2))
        self.assertIn("Rebuilt", self.invoke("rebuild"))
        self.assertEqual(expected, self.memory.index.read_bytes())
        fake = json.loads(expected)
        fake["reports"][0]["summary"] = "Invented"
        fake["reports"].pop()
        self.memory.index.write_bytes(canonical_json_bytes(fake) + b"\n")
        for operation in (self.memory.verify, self.memory.search, lambda: self.memory.add(self.other)):
            with self.assertRaisesRegex(ContractError, "stale"):
                operation()
        self.memory.rebuild()
        self.assertEqual(expected, self.memory.index.read_bytes())
        self.assertEqual(old, inventory(self.memory.packages))

    def test_tampered_package_rejected_even_when_excluded_by_query(self):
        self.memory.add(self.first)
        bad = shutil.copytree(self.other, self.root / "bad")
        (bad / "evidence/files/close.json").write_bytes(b"{}")
        before = inventory(self.library)
        with self.assertRaises(ContractError):
            self.memory.add(bad)
        self.assertEqual(before, inventory(self.library))
        stored = next(self.memory.packages.iterdir())
        (stored / "evidence/files/session.json").write_bytes(b"{}")
        damaged = inventory(self.library)
        for operation in (self.memory.verify, self.memory.rebuild, lambda: self.memory.search(workbench="WB-001")):
            with self.assertRaisesRegex(ContractError, "invalid handover"):
                operation()
        self.assertEqual(damaged, inventory(self.library))

    def test_stale_missing_or_renamed_package_fails_closed(self):
        self.memory.add(self.first)
        stored = next(self.memory.packages.iterdir())
        moved = stored.rename(self.root / "outside")
        with self.assertRaisesRegex(ContractError, "stale"):
            self.memory.search()
        moved.rename(self.memory.packages / ("0" * 64))
        with self.assertRaisesRegex(ContractError, "directory"):
            self.memory.rebuild()

    def test_wrong_kind_and_overlapping_directories_do_not_publish(self):
        wrong = self.root / "not-a-shift"
        self.workflow.portable.create(workbench="WB-013", attempt_id="demo:other", operator_id="demo:other",
            operating_mode="HANGAR_CONSTRUCTION", evidence_kind="CONSTRUCTION", summary="Not a handover.",
            commands=["never execute"], seeds=[], stochastic=False, source=self.first / "package.json", output=wrong)
        with self.assertRaisesRegex(ContractError, "not a construction shift"):
            self.memory.add(wrong)
        with self.assertRaisesRegex(ContractError, "separate"):
            ShiftMemory(ROOT, self.first / "library").add(self.first)
        with self.assertRaisesRegex(ContractError, "separate"):
            self.memory.add(self.library / "incoming")
        self.assertFalse(self.library.exists())

    def test_unrelated_folder_cannot_be_repurposed_or_overwritten(self):
        self.library.mkdir()
        self.memory.packages.mkdir()
        (self.library / ".lock").write_bytes(b"0")
        self.memory.index.write_bytes(b"not a memory index")
        before = inventory(self.library)
        with self.assertRaisesRegex(ContractError, "dedicated"):
            self.memory.rebuild()
        with self.assertRaisesRegex(ContractError, "dedicated"):
            self.memory.add(self.first)
        self.assertEqual(before, inventory(self.library))

    def test_reexport_one_report_preserves_all_sources_without_a_fork(self):
        second = self.root / "reexport"
        self.workflow.export(self.base / "first", second)
        self.memory.add(self.first)
        added = self.memory.add(second)
        self.assertEqual((2, 1, 0, 0), tuple(added[k] for k in ("packages", "reports", "new_reports", "forks")))
        row = self.memory.search()["results"][0]
        self.assertEqual(2, len(row["sources"]))
        self.assertFalse(row["multiple_evidence_versions"])

    def test_index_limit_rejects_import_before_publishing_evidence(self):
        self.memory.add(self.first)
        before = inventory(self.library)
        with patch("engine.memory.MAX_JSON_BYTES", 64):
            with self.assertRaisesRegex(ContractError, "exceeds"):
                self.memory.add(self.other)
        self.assertEqual(before, inventory(self.library))

    def test_interrupted_index_publish_recovers_and_failed_copy_does_not_publish(self):
        self.memory.add(self.first)
        old = inventory(self.library)
        with patch("engine.memory.shutil.copytree", side_effect=OSError("copy stopped")):
            with self.assertRaises(OSError):
                self.memory.add(self.bob)
        self.assertEqual(old, inventory(self.library))
        with patch("engine.memory.os.replace", side_effect=OSError("publish stopped")):
            with self.assertRaises(OSError):
                self.memory.add(self.bob)
        with self.assertRaisesRegex(ContractError, "stale"):
            self.memory.search()
        self.assertEqual(2, self.memory.rebuild()["reports"])
        self.assertFalse(self.memory.add(self.bob)["imported"])

    def test_import_rechecks_the_staged_copy(self):
        copytree = shutil.copytree

        def substitute(source, destination, *args, **kwargs):
            return copytree(self.other if Path(destination).name == "handover" else source,
                            destination, *args, **kwargs)

        # Copy a different, valid handover in place of the selected package.
        with patch("engine.memory.shutil.copytree", side_effect=substitute):
            with self.assertRaisesRegex(ContractError, "changed during import"):
                self.memory.add(self.first)
        self.assertEqual([], list(self.memory.packages.iterdir()))
        self.assertFalse(self.memory.index.exists())

    def test_busy_library_and_invalid_limits_never_write(self):
        for limit in (0, 501):
            self.assertIn("between 1 and 500", self.invoke("search", "--limit", str(limit), status=2))
        self.assertIn("missing memory library", self.invoke("verify", status=2))
        self.assertFalse(self.library.exists())
        self.memory.add(self.first)
        before = inventory(self.library)
        with session_lock(self.library):
            with self.assertRaisesRegex(ContractError, "busy"):
                self.memory.rebuild()
        self.assertEqual(before, inventory(self.library))

    def test_linked_index_or_library_refused(self):
        self.memory.add(self.first)
        alias = self.root / "alias.json"
        os.link(self.memory.index, alias)
        with self.assertRaisesRegex(ContractError, "unlinked"):
            self.memory.rebuild()
        alias.unlink()
        try:
            (self.root / "link").symlink_to(self.library, target_is_directory=True)
        except OSError:
            self.skipTest("host does not permit creating test symlinks")
        with self.assertRaisesRegex(ContractError, "links"):
            ShiftMemory(ROOT, self.root / "link").search()

    def test_external_schema_reference_cannot_call_network(self):
        package = shutil.copytree(self.first, self.root / "remote")
        schema_path = package / "contract/schema.json"
        write_json(schema_path, {"$ref": "https://example.invalid/never-fetch"})
        envelope = json.loads((package / "package.json").read_text())
        envelope["workbench"]["contract_schema_sha256"] = sha256_file(schema_path)
        del envelope["package_sha256"]
        envelope["package_sha256"] = sha256_bytes(canonical_json_bytes(envelope))
        write_json(package / "package.json", envelope)
        with patch("socket.getaddrinfo", side_effect=AssertionError("network requested")) as network:
            with self.assertRaisesRegex(ContractError, "offline"):
                self.memory.add(package)
            network.assert_not_called()
        self.assertFalse(self.library.exists())

    def test_legacy_case_order_remains_read_only_and_checks_every_byte(self):
        session = self.root / "legacy"
        self.workflow.start(output=session, operator="demo:legacy", workbench="WB-013")
        document = json.loads((session / "session.json").read_text())
        del document["sha256"]
        document["environment"] = check_runtime(ROOT, LEGACY_PROFILE)
        historical = sealed(document)
        write_json(session / "session.json", historical)
        # An interrupted shift can retain partial fixture output.
        write_json(session / "run/intent.json", sealed({"session_sha256": historical["sha256"], "started_at": now()}))
        packet = session / "run/packet"
        packet.mkdir()
        (packet / "START.txt").write_bytes(b"old")
        (packet / "example.txt").write_bytes(b"fixture")
        self.workflow.finish(session, outcome="BLOCKED", summary="Inspected old evidence.",
                             blocker="Old environment.", next_lead="Start a new task.")
        closing = json.loads((session / "close.json").read_text())
        del closing["sha256"]
        closing["files"].sort(key=lambda f: f["path"].casefold())
        write_json(session / "close.json", sealed(closing))
        package = self.root / "legacy-package"
        self.workflow.export(session, package)
        self.memory.add(package)
        result = self.memory.search()["results"][0]
        self.assertEqual(LEGACY_PROFILE, result["sources"][0]["environment"])
        with self.assertRaisesRegex(ContractError, "historical"):
            self.workflow.start(output=self.root / "next", operator="demo:new",
                                previous=self.library / result["sources"][0]["package"])
        (packet / "START.txt").write_bytes(b"bad")
        with self.assertRaisesRegex(ContractError, "artifacts changed"):
            self.workflow.inspect(session)
