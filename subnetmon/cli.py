"""CLI entrypoint: collect -> metrics -> panel.

    python -m subnetmon all            # full pipeline, mock source
    python -m subnetmon collect --source mock --out data/samples.csv
    python -m subnetmon metrics --in data/samples.csv --out data/report.json
    python -m subnetmon panel  --in data/report.json --out panel.html
    python -m subnetmon status         # one-line summary, machine readable
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .collector import collect
from .metrics import compute, write_json
from .panel import render

DEFAULT_DATA = Path("data")


def _cmd_collect(a) -> int:
    path, note = collect(a.source, Path(a.out), samples=a.samples, seed=a.seed)
    print(f"collect: {path}  ({note})")
    return 0


def _cmd_metrics(a) -> int:
    report = compute(Path(a.inp))
    out = write_json(report, Path(a.out))
    print(f"metrics: {out}  subnets={report['subnet_count']} anomalies={len(report['anomalies'])}")
    return 0


def _cmd_panel(a) -> int:
    report = json.loads(Path(a.inp).read_text(encoding="utf-8"))
    out = render(report, Path(a.out))
    print(f"panel: {out}")
    return 0


def _cmd_all(a) -> int:
    d = Path(a.dir)
    samples = d / "samples.csv"
    report_p = d / "report.json"
    panel_p = Path(a.panel_out)

    path, note = collect(a.source, samples, samples=a.samples, seed=a.seed)
    print(f"collect: {path}  ({note})")

    report = compute(samples)
    write_json(report, report_p)
    print(f"metrics: {report_p}  subnets={report['subnet_count']} "
          f"anomalies={len(report['anomalies'])}")

    render(report, panel_p)
    print(f"panel: {panel_p}")

    top = report["subnets"][0] if report["subnets"] else None
    if top:
        print(f"top: {top['name']} (netuid {top['netuid']}) emission={top['emission']:.5f} "
              f"share={top['emission_share'] * 100:.1f}% health={top['health']:.2f}")
    for an in report["anomalies"]:
        print(f"anomaly: {an['name']} {an['direction']} {an['delta_pct']:+.1f}% z={an['z']:+.2f}")
    return 0


def _cmd_status(a) -> int:
    print(json.dumps({
        "tool": "subnetmon", "version": __version__,
        "commands": ["collect", "metrics", "panel", "all", "status"],
        "sources": ["mock", "rpc"],
        "dependencies": "stdlib only (bittensor SDK optional for --source rpc)",
    }, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="subnetmon", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version=f"subnetmon {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("collect", help="sample subnet metrics into CSV")
    c.add_argument("--source", choices=["mock", "rpc"], default="mock")
    c.add_argument("--out", default=str(DEFAULT_DATA / "samples.csv"))
    c.add_argument("--samples", type=int, default=3)
    c.add_argument("--seed", type=int, default=7)
    c.set_defaults(func=_cmd_collect)

    m = sub.add_parser("metrics", help="compute health/emissions/rank/anomalies")
    m.add_argument("--in", dest="inp", default=str(DEFAULT_DATA / "samples.csv"))
    m.add_argument("--out", default=str(DEFAULT_DATA / "report.json"))
    m.set_defaults(func=_cmd_metrics)

    pn = sub.add_parser("panel", help="render static HTML panel")
    pn.add_argument("--in", dest="inp", default=str(DEFAULT_DATA / "report.json"))
    pn.add_argument("--out", default="panel.html")
    pn.set_defaults(func=_cmd_panel)

    al = sub.add_parser("all", help="collect + metrics + panel in one go")
    al.add_argument("--source", choices=["mock", "rpc"], default="mock")
    al.add_argument("--dir", default=str(DEFAULT_DATA))
    al.add_argument("--panel-out", default="panel.html")
    al.add_argument("--samples", type=int, default=3)
    al.add_argument("--seed", type=int, default=7)
    al.set_defaults(func=_cmd_all)

    st = sub.add_parser("status", help="print tool capabilities as JSON")
    st.set_defaults(func=_cmd_status)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
