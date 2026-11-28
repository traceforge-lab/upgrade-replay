"""Rebuild the README figure from the inventory example: python docs/make_charts.py"""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "docs")]

import svgchart  # noqa: E402
from upgrade_replay import replay  # noqa: E402

good = replay(ROOT / "examples/inventory/inventory.json")
broken = replay(ROOT / "examples/inventory/inventory-broken.json")
value = lambda report, key: int(report["probes"][0][key][0][0])  # noqa: E731

svgchart.hbar(
    ROOT / "docs/balance.svg",
    "Stock of A-100 after the upgrade (10 in, 3 out, 1 return)",
    "Both migrations run without errors on an empty database. Only replaying real history shows the difference.",
    [
        ("Version 1.0, before upgrade", value(good, "before"), "s1", "expected 8"),
        ("Upgraded to 2.0", value(good, "after"), "good", "✓ unchanged"),
        ("Upgraded to 2.0-broken", value(broken, "after"), "bad", "✗ return lost"),
    ],
    maximum=10,
    note=f"UpgradeReplay: 2.0 {good['summary']['passed']}/{good['summary']['probes']} probes hold · "
         f"2.0-broken {broken['summary']['failed']}/{broken['summary']['probes']} probes fail",
)
print("wrote docs/balance.svg")
