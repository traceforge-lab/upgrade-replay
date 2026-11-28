import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from upgrade_replay import ScenarioError, main, replay  # noqa: E402

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "inventory"
PG_DSN = os.environ.get("UPGRADE_REPLAY_TEST_DSN")


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class SqliteTests(unittest.TestCase):
    def test_correct_migration_keeps_balance(self):
        report = replay(EXAMPLES / "inventory.json")
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["probes"][0]["after"], [["8"]])

    def test_broken_migration_reports_lost_return(self):
        report = replay(EXAMPLES / "inventory-broken.json")
        self.assertEqual(report["status"], "fail")
        balance = report["probes"][0]
        self.assertEqual((balance["before"], balance["after"]), ([["8"]], [["7"]]))
        self.assertIn("became", balance["problems"][0])
        self.assertTrue(report["reproduce"].startswith("upgrade-replay "))

    def test_exit_codes(self):
        with open(os.devnull, "w") as sink:
            stdout, sys.stdout = sys.stdout, sink
            try:
                self.assertEqual(main([str(EXAMPLES / "inventory.json")]), 0)
                self.assertEqual(main([str(EXAMPLES / "inventory-broken.json")]), 1)
                self.assertEqual(main([str(EXAMPLES / "missing.json")]), 2)
            finally:
                sys.stdout = stdout

    def test_wrong_fixture_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            scenario = json.loads((EXAMPLES / "inventory.json").read_text())
            scenario["probes"][0]["expect"] = 9
            for side in ("from", "to"):
                scenario[side]["dir"] = str(EXAMPLES / scenario[side]["dir"])
            scenario["seed"] = [{"sql_file": str(EXAMPLES / "seed.sql")}]
            path = Path(directory) / "s.json"
            write(path, json.dumps(scenario))
            report = replay(path)
        self.assertIn("fixture", report["probes"][0]["problems"][0])

    def test_may_change_with_expect_after(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            write(base / "v1" / "a.sql", "CREATE TABLE t (price TEXT); INSERT INTO t VALUES ('12,50');")
            write(base / "v2" / "b.sql", "UPDATE t SET price = REPLACE(price, ',', '.');")
            write(base / "s.json", json.dumps({
                "from": {"dir": "v1", "steps": [{"sql_file": "a.sql"}]},
                "to": {"dir": "v2", "steps": [{"sql_file": "b.sql"}]},
                "probes": [{"name": "price", "sql": "SELECT price FROM t", "expect": "12,50",
                            "may_change": True, "expect_after": "12.50"}],
            }))
            self.assertEqual(replay(base / "s.json")["status"], "pass")

    def test_run_step_receives_database_and_failures_stop(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            script = ("import os, sqlite3; c = sqlite3.connect(os.environ['UPGRADE_REPLAY_DATABASE']);"
                      "c.execute('CREATE TABLE t (n INTEGER)'); c.execute('INSERT INTO t VALUES (3)');"
                      "c.commit()")
            write(base / "s.json", json.dumps({
                "from": {"steps": [{"run": [sys.executable, "-c", script]}]},
                "to": {"steps": [{"sql": "UPDATE t SET n = n"}]},
                "probes": [{"name": "n", "sql": "SELECT n FROM t", "expect": 3}],
            }))
            self.assertEqual(replay(base / "s.json")["status"], "pass")
            write(base / "bad.json", json.dumps({
                "from": {"steps": [{"run": [sys.executable, "-c", "raise SystemExit(4)"]}]},
                "to": {}, "probes": [{"name": "x", "sql": "SELECT 1"}],
            }))
            with self.assertRaisesRegex(ScenarioError, "exited 4"):
                replay(base / "bad.json")

    @unittest.skipUnless(shutil.which("git"), "git is required")
    def test_git_refs_are_checked_out_and_recorded(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)

            def run(*args):
                subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)

            run("init", "-q")
            run("config", "user.email", "test@example.com")
            run("config", "user.name", "Test")
            write(repo / "db" / "up.sql", "CREATE TABLE t (n INTEGER); INSERT INTO t VALUES (1);")
            run("add", ".")
            run("commit", "-qm", "v1")
            run("tag", "v1")
            write(repo / "db" / "up.sql", "UPDATE t SET n = 2;")
            run("commit", "-qam", "v2")
            write(repo / "scenario.json", json.dumps({
                "repo": ".",
                "from": {"ref": "v1", "dir": "db", "steps": [{"sql_file": "up.sql"}]},
                "to": {"ref": "HEAD", "dir": "db", "steps": [{"sql_file": "up.sql"}]},
                "probes": [{"name": "n", "sql": "SELECT n FROM t"}],
            }))
            report = replay(repo / "scenario.json")
            self.assertEqual(report["status"], "fail")
            self.assertEqual(report["from"]["ref"], "v1")
            self.assertEqual(len(report["to"]["commit"]), 40)
            listed = subprocess.run(["git", "-C", str(repo), "worktree", "list"],
                                    capture_output=True, text=True).stdout
            self.assertEqual(len(listed.strip().splitlines()), 1)


@unittest.skipUnless(PG_DSN and shutil.which("psql"), "set UPGRADE_REPLAY_TEST_DSN to test PostgreSQL")
class PostgresTests(unittest.TestCase):
    def scenario(self, name, directory):
        scenario = json.loads((EXAMPLES / name).read_text())
        scenario["database"] = {"engine": "postgres", "dsn_env": "UPGRADE_REPLAY_TEST_DSN"}
        for side in ("from", "to"):
            scenario[side]["dir"] = str(EXAMPLES / scenario[side]["dir"])
        scenario["seed"] = [{"sql_file": str(EXAMPLES / "seed.sql")}]
        path = Path(directory) / name
        write(path, json.dumps(scenario))
        return path

    def test_examples_on_postgres(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(replay(self.scenario("inventory.json", directory))["status"], "pass")
            report = replay(self.scenario("inventory-broken.json", directory))
        self.assertEqual(report["engine"], "postgres")
        self.assertEqual(report["probes"][0]["after"], [["7"]])
        leftover = subprocess.run(
            ["psql", "-At", "-d", PG_DSN, "-c",
             "SELECT count(*) FROM pg_database WHERE datname LIKE 'upgrade_replay_%'"],
            capture_output=True, text=True).stdout.strip()
        self.assertEqual(leftover, "0")


if __name__ == "__main__":
    unittest.main()
