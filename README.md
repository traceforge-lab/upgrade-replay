<!-- traceforge:header:start -->
<p align="center"><img src=".github/assets/banner.svg" alt="UpgradeReplay: Replays an upgrade on data created by the previous version and compares the business results." width="100%"></p>

<p align="center">
  <a href="https://github.com/traceforge-lab/upgrade-replay/actions/workflows/ci.yml"><img src="https://github.com/traceforge-lab/upgrade-replay/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python 3.10+">
  <a href="#install"><img src="https://img.shields.io/badge/Claude%20Code-plugin-D97757?logo=claude&logoColor=white" alt="Claude Code plugin"></a>
</p>

<p align="center"><a href="#how-it-works">How it works</a> · <a href="#install">Install</a> · <a href="#example">Example</a> · <a href="#scenario">Scenario</a> · <a href="#support">Support</a></p>
<!-- traceforge:header:end -->

An upgrade can pass every test on an empty database and still change totals or lose history on installations with years of data. UpgradeReplay runs the previous version against a synthetic dataset, upgrades the same database with the new version, and compares business results. The report names the versions and commits tested and includes the command that reproduces the run.

It works with SQLite out of the box and with PostgreSQL through `psql`. The tool has no Python dependencies.

## Results on the example

![Stock of A-100 after the upgrade: 8 before, 8 after version 2.0, 7 after version 2.0-broken](docs/balance.svg)

Both migrations apply cleanly to an empty database, so a schema-only test passes for both. Replaying 10 units received, 3 shipped, and 1 returned exposes the broken one: it drops the return while moving rows to the new table.

| Run | `balance_a100` before | after | Probes failing |
| --- | --- | --- | --- |
| 1.0 → 2.0 | 8 | 8 | 0 of 3 |
| 1.0 → 2.0-broken | 8 | 7 | 3 of 3 |

## How it works

```mermaid
flowchart LR
    A[Scratch database<br/>SQLite file or new PostgreSQL DB] --> B[Old version steps<br/>schema or migrate command]
    B --> C[Seed: synthetic history]
    C --> D[(Probes before)]
    D --> E[New version steps<br/>the real upgrade path]
    E --> F[(Probes after)]
    F --> G{Same result?<br/>matches expect?}
    G -- yes --> H[pass]
    G -- no --> I[fail + versions, commits,<br/>reproduce command]
```

Versions come from directories or from git refs checked out in temporary worktrees, so the report names the exact commits tested. The scratch database is dropped at the end unless you pass `--keep`.

## Install

Use Python 3.10 or newer.

```sh
git clone https://github.com/traceforge-lab/upgrade-replay.git
cd upgrade-replay
python -m pip install .
```

In Claude Code:

```text
/plugin marketplace add traceforge-lab/upgrade-replay
/plugin install upgrade-replay@traceforge-upgrade-replay
/reload-plugins
```

Run `/upgrade-replay:replay path/to/scenario.json`, or `/upgrade-replay:replay` alone to draft a scenario for the current project.

## Example

The inventory example records 10 units received, 3 shipped and 1 returned, so the balance is 8. Version 2 moves movements into a signed `stock_moves` table.

```sh
upgrade-replay examples/inventory/inventory.json         # passes: balance stays at 8
upgrade-replay examples/inventory/inventory-broken.json  # fails: the return is lost, balance becomes 7
```

```json
{
  "name": "balance_a100",
  "before": [["8"]],
  "after": [["7"]],
  "status": "fail",
  "problems": ["result changed during the upgrade: [[\"8\"]] became [[\"7\"]]"]
}
```

## Scenario

```json
{
  "name": "inventory-upgrade",
  "database": {"engine": "postgres", "dsn_env": "UPGRADE_REPLAY_DSN"},
  "repo": ".",
  "from": {"label": "1.4", "ref": "v1.4.0", "steps": [{"run": ["npm", "run", "migrate"]}]},
  "seed": [{"sql_file": "test/upgrade/seed.sql"}],
  "to": {"label": "2.0", "ref": "HEAD", "steps": [{"run": ["npm", "run", "migrate"]}]},
  "probes": [
    {"name": "balance", "sql": "SELECT balance FROM stock_balance WHERE sku = 'A-100'", "expect": 8}
  ]
}
```

| Field | Meaning |
| --- | --- |
| `database.engine` | `sqlite` (default) or `postgres`. |
| `database.dsn_env` | Environment variable holding a PostgreSQL maintenance DSN (default `UPGRADE_REPLAY_DSN`). `--dsn` overrides it. A scratch database `upgrade_replay_<id>` is created and dropped; the DSN's own database is not modified. |
| `repo` | Git repository for `ref` entries, relative to the scenario file. |
| `from`, `to` | A version: `ref` (checked out in a temporary git worktree) or `dir` (relative to the scenario), optional `label`, and `steps`. |
| `seed` | Steps run after the old version, in the old version's directory. |
| steps | `{"sql": "..."}`, `{"sql_file": "path"}`, or `{"run": ["argv", "..."], "cwd": "sub/dir", "env": {}}`. Commands receive `DATABASE_URL` and `UPGRADE_REPLAY_DATABASE` (SQLite path or PostgreSQL database name). |
| `probes` | Queries run before and after the upgrade. A probe fails when its result changes, when `expect` does not match the old version (the fixture is wrong), or when a `may_change` probe misses its `expect_after`. |

Results are compared as text, row by row, so queries returning several rows need `ORDER BY`. `sql_file` and `sql` steps run through `psql` for PostgreSQL and `sqlite3.executescript` for SQLite.

The command returns 0 when every probe holds, 1 when a probe fails, and 2 when the scenario cannot run. `--keep` leaves the scratch database in place and prints its location.

## Contribute

`python docs/make_charts.py` reruns the example and rebuilds the figure in `docs/`. Run `python -m unittest discover -s tests -v`. Set `UPGRADE_REPLAY_TEST_DSN` to a disposable PostgreSQL server to include the PostgreSQL tests. Use `claude plugin validate .` to check the marketplace metadata.

<!-- traceforge:footer:start -->

## Project layout

| Path | Contents |
| --- | --- |
| [`.claude-plugin/`](.claude-plugin) | Claude Code marketplace manifest |
| [`.github/`](.github) | CI workflows, issue and pull request templates |
| [`docs/`](docs) | Guides, README figures and the script that rebuilds them |
| [`examples/`](examples) | Runnable examples and fixtures used in this README |
| [`plugins/upgrade-replay/`](plugins/upgrade-replay) | Claude Code plugin: manifest, skills, and its README |
| [`src/`](src) | Library and command-line source |
| [`tests/`](tests) | Test suite |
| [`pyproject.toml`](pyproject.toml) | Python package metadata |

## Support

Questions, bugs and ideas are welcome in English or Portuguese.

- 🐞 [Report a bug or request a feature](https://github.com/traceforge-lab/upgrade-replay/issues/new/choose)
- 🤝 [Contributing guide](CONTRIBUTING.md) · [Code of conduct](CODE_OF_CONDUCT.md)
- 🔒 [Security policy](SECURITY.md). Report vulnerabilities privately; never in a public issue.

## More from TraceForge Lab

| Project | What it does |
| --- | --- |
| [**ImportPreview**](https://github.com/traceforge-lab/import-preview) | Previews inserts, updates, duplicate keys and ambiguous dates before you import a CSV. |
| [**SheetContract**](https://github.com/traceforge-lab/sheet-contract) | Checks XLSX data against a versioned contract and reports every failure with its cell address. |
| [**ProofGate**](https://github.com/traceforge-lab/proof-gate) | Stops Claude Code from claiming tests pass or a bug is fixed unless a check ran after the last edit and succeeded. |
| [**VerifyStamp**](https://github.com/traceforge-lab/verify-stamp) | Shows which verification results still apply to the code in your Git worktree, and marks the rest stale. |
| [**SourceLedger**](https://github.com/traceforge-lab/source-ledger) | Keeps each claim tied to its source file, page and excerpt, and lists the claims to review when a source changes. |

→ [All TraceForge Lab projects](https://github.com/traceforge-lab)

## License

Released under the [MIT](LICENSE) license.

---

<p align="center"><sub>Maintained by <a href="https://github.com/traceforge-lab">TraceForge Lab</a> · UpgradeReplay</sub></p>
<!-- traceforge:footer:end -->
