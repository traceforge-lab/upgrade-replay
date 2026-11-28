"""Replay an upgrade on data written by the previous version and compare results."""

import argparse
import json
import os
from pathlib import Path
import shlex
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import urllib.parse
import uuid

FIELD_SEP = "\x1f"
NULL = "\x1eNULL\x1e"


class ScenarioError(Exception):
    """The scenario could not be prepared or one of its steps failed."""


def load_scenario(path):
    path = Path(path)
    try:
        scenario = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ScenarioError(f"{path}: {error}") from error
    if not isinstance(scenario, dict):
        raise ScenarioError(f"{path}: expected a JSON object")
    for field in ("from", "to", "probes"):
        if field not in scenario:
            raise ScenarioError(f"{path}: missing '{field}'")
    if not scenario["probes"]:
        raise ScenarioError(f"{path}: 'probes' must list at least one query")
    names = [probe.get("name") for probe in scenario["probes"]]
    if None in names or len(set(names)) != len(names):
        raise ScenarioError(f"{path}: every probe needs a distinct 'name'")
    engine = scenario.get("database", {}).get("engine", "sqlite")
    if engine not in ("sqlite", "postgres"):
        raise ScenarioError(f"{path}: unsupported engine '{engine}'")
    return scenario


def normalize_expected(value):
    """Accept a scalar, a row, or a list of rows and return rows of text."""
    if not isinstance(value, list):
        return [[cell(value)]]
    if value and not isinstance(value[0], list):
        return [[cell(item) for item in value]]
    return [[cell(item) for item in row] for row in value]


def cell(value):
    if value is None:
        return None
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, bytes):
        return value.hex()
    return str(value)


class SqliteDatabase:
    engine = "sqlite"

    def __init__(self, workdir):
        self.path = Path(workdir) / "replay.sqlite3"

    def create(self):
        sqlite3.connect(self.path).close()

    def env(self):
        return {"UPGRADE_REPLAY_DATABASE": str(self.path),
                "DATABASE_URL": f"sqlite:///{self.path}"}

    def describe(self):
        return str(self.path)

    def execute(self, sql):
        with sqlite3.connect(self.path) as connection:
            connection.executescript(sql)

    def query(self, sql):
        with sqlite3.connect(self.path) as connection:
            return [[cell(value) for value in row] for row in connection.execute(sql)]

    def drop(self):
        pass


class PostgresDatabase:
    engine = "postgres"

    def __init__(self, admin_dsn):
        if not admin_dsn:
            raise ScenarioError("postgres engine needs a DSN (set database.dsn_env or --dsn)")
        if not shutil.which("psql"):
            raise ScenarioError("postgres engine needs the psql client on PATH")
        self.admin_dsn = admin_dsn
        self.name = f"upgrade_replay_{uuid.uuid4().hex[:12]}"
        self.dsn = with_database(admin_dsn, self.name)

    def psql(self, dsn, sql, tuples=False):
        command = ["psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-d", dsn]
        if tuples:
            command += ["-A", "-t", "-F", FIELD_SEP, "-P", f"null={NULL}"]
        result = subprocess.run(command, input=sql, capture_output=True, text=True)
        if result.returncode:
            raise ScenarioError(f"psql failed: {result.stderr.strip()[-800:]}")
        return result.stdout

    def create(self):
        self.psql(self.admin_dsn, f'CREATE DATABASE "{self.name}";')

    def env(self):
        return {"UPGRADE_REPLAY_DATABASE": self.name, "DATABASE_URL": self.dsn}

    def describe(self):
        return self.name

    def execute(self, sql):
        self.psql(self.dsn, sql)

    def query(self, sql):
        output = self.psql(self.dsn, sql, tuples=True)
        rows = []
        for line in output.splitlines():
            rows.append([None if value == NULL else value for value in line.split(FIELD_SEP)])
        return rows

    def drop(self):
        self.psql(self.admin_dsn, f'DROP DATABASE IF EXISTS "{self.name}" WITH (FORCE);')


def with_database(dsn, name):
    if dsn.startswith(("postgres://", "postgresql://")):
        parts = urllib.parse.urlsplit(dsn)
        return urllib.parse.urlunsplit(parts._replace(path="/" + name))
    return f"{dsn} dbname={name}"


class Version:
    """A checkout of one application version: a directory or a git ref."""

    def __init__(self, spec, base, repo, workdir, side):
        self.label = spec.get("label", side)
        self.steps = spec.get("steps", [])
        self.ref = spec.get("ref")
        self.commit = None
        self.worktree = None
        if self.ref:
            repo = (base / (repo or ".")).resolve()
            self.worktree = Path(workdir) / f"{side}-worktree"
            git(repo, "worktree", "add", "--detach", str(self.worktree), self.ref)
            self.repo = repo
            self.dir = self.worktree / spec.get("dir", ".")
            self.commit = git(self.worktree, "rev-parse", "HEAD").strip()
        else:
            self.dir = (base / spec.get("dir", ".")).resolve()
            if not self.dir.is_dir():
                raise ScenarioError(f"{side}: directory {self.dir} does not exist")
            self.commit = commit_of(self.dir)

    def describe(self):
        info = {"label": self.label}
        if self.ref:
            info["ref"] = self.ref
        if self.commit:
            info["commit"] = self.commit
        return info

    def cleanup(self):
        if self.worktree:
            git(self.repo, "worktree", "remove", "--force", str(self.worktree))


def git(cwd, *args):
    result = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)
    if result.returncode:
        raise ScenarioError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def commit_of(directory):
    result = subprocess.run(["git", "-C", str(directory), "rev-parse", "HEAD"],
                            capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else None


def run_steps(phase, steps, cwd, database, log):
    for number, step in enumerate(steps, 1):
        where = f"{phase} step {number}"
        if "sql" in step:
            database.execute(step["sql"])
            log.append({"phase": phase, "step": number, "sql": first_line(step["sql"])})
        elif "sql_file" in step:
            path = (cwd / step["sql_file"]).resolve()
            try:
                sql = path.read_text(encoding="utf-8")
            except OSError as error:
                raise ScenarioError(f"{where}: {error}") from error
            try:
                database.execute(sql)
            except (sqlite3.Error, ScenarioError) as error:
                raise ScenarioError(f"{where} ({step['sql_file']}): {error}") from error
            log.append({"phase": phase, "step": number, "sql_file": step["sql_file"]})
        elif "run" in step:
            argv = step["run"]
            if not isinstance(argv, list) or not argv:
                raise ScenarioError(f"{where}: 'run' must be a nonempty argument list")
            env = {**os.environ, **database.env(), **step.get("env", {})}
            result = subprocess.run(argv, cwd=cwd / step.get("cwd", "."), env=env,
                                    capture_output=True, text=True)
            log.append({"phase": phase, "step": number, "run": shlex.join(argv),
                        "exit": result.returncode})
            if result.returncode:
                tail = (result.stderr or result.stdout).strip()[-800:]
                raise ScenarioError(f"{where}: `{shlex.join(argv)}` exited "
                                    f"{result.returncode}: {tail}")
        else:
            raise ScenarioError(f"{where}: expected 'sql', 'sql_file', or 'run'")


def first_line(sql):
    line = sql.strip().splitlines()[0] if sql.strip() else ""
    return line[:120]


def run_probes(probes, database):
    results = {}
    for probe in probes:
        try:
            results[probe["name"]] = {"rows": database.query(probe["sql"])}
        except (sqlite3.Error, ScenarioError) as error:
            results[probe["name"]] = {"error": str(error)}
    return results


def judge(probe, before, after):
    entry = {"name": probe["name"], "before": before.get("rows"), "after": after.get("rows")}
    if "description" in probe:
        entry["description"] = probe["description"]
    problems = []
    if "error" in before:
        problems.append(f"query failed before upgrade: {before['error']}")
    if "error" in after:
        problems.append(f"query failed after upgrade: {after['error']}")
    expected = normalize_expected(probe["expect"]) if "expect" in probe else None
    if expected is not None:
        entry["expected"] = expected
    if not problems:
        if expected is not None and before["rows"] != expected:
            problems.append("fixture does not produce the expected value on the old version")
        if probe.get("may_change"):
            if expected is not None and "expect_after" in probe:
                entry["expected_after"] = normalize_expected(probe["expect_after"])
                if after["rows"] != entry["expected_after"]:
                    problems.append("result after upgrade differs from expect_after")
        elif after["rows"] != before["rows"]:
            problems.append(f"result changed during the upgrade: {short(before['rows'])} "
                            f"became {short(after['rows'])}")
    entry["status"] = "fail" if problems else "pass"
    if problems:
        entry["problems"] = problems
    return entry


def short(rows):
    text = json.dumps(rows, ensure_ascii=False)
    return text if len(text) <= 120 else text[:117] + "..."


def replay(scenario_path, dsn=None, keep=False, argv=None):
    scenario_path = Path(scenario_path).resolve()
    scenario = load_scenario(scenario_path)
    base = scenario_path.parent
    settings = scenario.get("database", {})
    workdir = Path(tempfile.mkdtemp(prefix="upgrade-replay-"))
    versions = []
    log = []
    database = None
    try:
        if settings.get("engine", "sqlite") == "postgres":
            dsn = dsn or os.environ.get(settings.get("dsn_env", "UPGRADE_REPLAY_DSN"))
            database = PostgresDatabase(dsn)
        else:
            database = SqliteDatabase(workdir)
        old = Version(scenario["from"], base, scenario.get("repo"), workdir, "from")
        versions.append(old)
        new = Version(scenario["to"], base, scenario.get("repo"), workdir, "to")
        versions.append(new)
        database.create()
        run_steps("from", old.steps, old.dir, database, log)
        run_steps("seed", scenario.get("seed", []), old.dir, database, log)
        before = run_probes(scenario["probes"], database)
        run_steps("to", new.steps, new.dir, database, log)
        after = run_probes(scenario["probes"], database)
        probes = [judge(probe, before[probe["name"]], after[probe["name"]])
                  for probe in scenario["probes"]]
        failed = [probe["name"] for probe in probes if probe["status"] == "fail"]
        report = {
            "scenario": scenario.get("name", scenario_path.stem),
            "engine": database.engine,
            "from": old.describe(),
            "to": new.describe(),
            "status": "fail" if failed else "pass",
            "summary": {"probes": len(probes), "passed": len(probes) - len(failed),
                        "failed": len(failed)},
            "probes": probes,
            "steps": log,
            "reproduce": shlex.join(argv or ["upgrade-replay", str(scenario_path)]),
        }
        if keep:
            report["kept_database"] = database.describe()
        return report
    finally:
        for version in versions:
            try:
                version.cleanup()
            except ScenarioError:
                pass
        if database is not None and not keep:
            try:
                database.drop()
            except ScenarioError:
                pass
        if not keep:
            shutil.rmtree(workdir, ignore_errors=True)


def utf8_stdout():
    """JSON output keeps non-ASCII text; make sure a Windows console can print it."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and (stream.encoding or "").lower() != "utf-8":
            try:
                stream.reconfigure(encoding="utf-8")
            except (ValueError, OSError):
                pass


def main(argv=None):
    utf8_stdout()
    parser = argparse.ArgumentParser(
        prog="upgrade-replay",
        description="Build data with the previous version, upgrade it, and compare probes.")
    parser.add_argument("scenario", help="scenario JSON file")
    parser.add_argument("--dsn", help="PostgreSQL maintenance DSN (overrides dsn_env)")
    parser.add_argument("--keep", action="store_true",
                        help="keep the scratch database for inspection")
    args = parser.parse_args(argv)
    command = ["upgrade-replay", args.scenario] + (["--keep"] if args.keep else [])
    try:
        report = replay(args.scenario, dsn=args.dsn, keep=args.keep, argv=command)
    except ScenarioError as error:
        print(json.dumps({"status": "error", "error": str(error)}, indent=2))
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
