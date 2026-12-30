"""Issue 724 experiment only. Controller-side state modeled with SQLite.
Run python test_recovery.py. No live Jenkins or scheduling calls.
"""
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier


class Recovery(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "journal.db"
        self.calls = []
        with closing(sqlite3.connect(self.db)) as db:
            db.executescript("""
                CREATE TABLE run (revision INTEGER, phase TEXT);
                INSERT INTO run VALUES (0, 'paused');
                CREATE TABLE events (step TEXT, kind TEXT, PRIMARY KEY(step,kind));
                PRAGMA user_version=1;
            """)

    def transition(self, expected, phase, next_phase, event):
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("PRAGMA user_version").fetchone()[0] != 1:
                raise ValueError("unsupported journal")
            changed = db.execute(
                "UPDATE run SET revision=revision+1, phase=? WHERE revision=? AND phase=?",
                (next_phase, expected, phase),
            ).rowcount
            if changed:
                db.execute("INSERT INTO events VALUES ('s1', ?)", (event,))
            return bool(changed)

    def restart(self, allowed=True, expired=False):
        with closing(sqlite3.connect(self.db)) as db:
            if db.execute("PRAGMA user_version").fetchone()[0] != 1:
                raise ValueError("unsupported journal")
            revision, phase = db.execute("SELECT revision, phase FROM run").fetchone()
        if phase in ("cancelled", "done"):
            return phase
        if not allowed or expired:
            return "review"
        if phase == "dispatched":
            return "unknown"
        if phase == "recorded":
            if not self.transition(revision, phase, "done", "checkpoint"):
                return self.restart(allowed, expired)
            return "done"
        return phase

    def dispatch(self):
        if self.transition(1, "resumed", "dispatched", "step_started"):
            self.calls.append("read_build")

    def test_two_tabs_and_crash_before_checkpoint(self):
        barrier = Barrier(2)
        def submit(_):
            barrier.wait(timeout=5)
            return self.transition(0, "paused", "resumed", "reply")
        with ThreadPoolExecutor(2) as workers:
            self.assertEqual(sorted(workers.map(submit, range(2))), [False, True])
        self.dispatch()
        self.assertTrue(self.transition(2, "dispatched", "recorded", "result"))
        self.assertEqual(self.restart(), "done")
        self.dispatch()
        self.assertEqual(self.restart(), "done")
        self.assertEqual(self.calls, ["read_build"])
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual([r[0] for r in db.execute("SELECT kind FROM events ORDER BY rowid")],
                             ["reply", "step_started", "result", "checkpoint"])

    def test_missing_result_does_not_retry(self):
        self.transition(0, "paused", "resumed", "reply")
        self.dispatch()
        self.assertEqual(self.restart(), "unknown")
        self.dispatch()
        self.assertEqual(len(self.calls), 1)

    def test_late_result_cannot_revive_cancelled_run(self):
        self.transition(0, "paused", "resumed", "reply")
        self.dispatch()
        self.assertTrue(self.transition(2, "dispatched", "cancelled", "cancel"))
        self.assertFalse(self.transition(2, "dispatched", "recorded", "result"))
        self.assertEqual(self.restart(), "cancelled")

    def test_no_evidence_reuse_if_revoked_or_expired(self):
        self.transition(0, "paused", "resumed", "reply")
        self.dispatch()
        self.transition(2, "dispatched", "recorded", "result")
        self.assertEqual(self.restart(allowed=False), "review")
        self.assertEqual(self.restart(expired=True), "review")
        self.assertEqual(self.restart(), "done")

    def test_unknown_schema_stops_replay(self):
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("PRAGMA user_version=2")
        with self.assertRaises(ValueError):
            self.restart()
        with self.assertRaises(ValueError):
            self.transition(0, "paused", "resumed", "reply")


if __name__ == "__main__":
    unittest.main(verbosity=2)

