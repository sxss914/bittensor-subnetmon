"""Metrics: turn raw samples into health / emissions / rank / anomalies.

All formulas are explicit and unitless-ish so the panel can render them
without extra context. Nothing here needs network access.
"""
from __future__ import annotations

import csv
import json
import statistics
from pathlib import Path

from .config import SUBNET_CATALOGUE, THRESHOLDS


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def load_samples(path: Path) -> dict[int, list[dict]]:
    """Read the collector CSV into {netuid: [rows sorted by ts]}."""
    by_net: dict[int, list[dict]] = {}
    with path.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            r = {
                "ts": int(row["ts"]),
                "netuid": int(row["netuid"]),
                "name": row["name"],
                "category": row["category"],
                "emission": float(row["emission"]),
                "stake_total": float(row["stake_total"]),
                "stake_top1": float(row["stake_top1"]),
                "validators": int(row["validators"]),
                "miners": int(row["miners"]),
                "incentive_mean": float(row["incentive_mean"]),
                "tempo": int(row["tempo"]),
            }
            by_net.setdefault(r["netuid"], []).append(r)
    for rows in by_net.values():
        rows.sort(key=lambda r: r["ts"])
    return by_net


def _health(latest: dict, emissions: list[float]) -> tuple[float, list[str]]:
    w = THRESHOLDS["health_weights"]
    reasons: list[str] = []

    v_score = _clamp(latest["validators"] / 16.0)
    if latest["validators"] < THRESHOLDS["min_validators"]:
        reasons.append(f"thin validator set ({latest['validators']})")

    m_score = _clamp(latest["miners"] / 64.0)
    if latest["miners"] < THRESHOLDS["min_miners"]:
        reasons.append(f"thin miner set ({latest['miners']})")

    conc = latest["stake_top1"]
    spread_score = _clamp(1.0 - conc)
    if conc > THRESHOLDS["stake_concentration"]:
        reasons.append(f"stake concentrated (top1 {conc:.0%})")

    if len(emissions) >= 2 and statistics.mean(emissions) > 0:
        cv = statistics.pstdev(emissions) / statistics.mean(emissions)
        stab_score = _clamp(1.0 - cv / 0.5)
        if cv > 0.5:
            reasons.append(f"emission unstable (CV {cv:.2f})")
    else:
        stab_score = 1.0

    score = (
        w["validators"] * v_score
        + w["miners"] * m_score
        + w["stake_spread"] * spread_score
        + w["emission_stability"] * stab_score
    )
    return round(score, 4), reasons


def _anomalies(by_net: dict[int, list[dict]]) -> list[dict]:
    """Delta-emission *robust* z-score across subnets on the last two samples.

    Uses median + MAD instead of mean + stdev: a single 3-sigma outlier
    otherwise inflates the spread enough to hide every other outlier.
    """
    deltas: dict[int, float] = {}
    for netuid, rows in by_net.items():
        if len(rows) < 2:
            continue
        prev, last = rows[-2], rows[-1]
        if prev["emission"] <= 0:
            continue
        deltas[netuid] = (last["emission"] - prev["emission"]) / prev["emission"]

    if len(deltas) < 3:
        return []

    values = list(deltas.values())
    med = statistics.median(values)
    mad = statistics.median([abs(v - med) for v in values])
    # 1.4826 scales MAD to be comparable with a standard deviation
    scale = 1.4826 * mad or 1e-9

    out = []
    for netuid, d in sorted(deltas.items()):
        z = (d - med) / scale
        if abs(z) >= THRESHOLDS["emission_z"]:
            rows = by_net[netuid]
            out.append({
                "netuid": netuid,
                "name": rows[-1]["name"],
                "delta_pct": round(d * 100, 2),
                "z": round(z, 2),
                "direction": "spike" if d > 0 else "collapse",
                "emission_prev": round(rows[-2]["emission"], 6),
                "emission_last": round(rows[-1]["emission"], 6),
            })
    out.sort(key=lambda a: -abs(a["z"]))
    return out


def compute(path: Path) -> dict:
    by_net = load_samples(path)
    subnets = []
    for netuid, rows in by_net.items():
        latest = rows[-1]
        emissions = [r["emission"] for r in rows]
        health, reasons = _health(latest, emissions)
        subnets.append({
            "netuid": netuid,
            "name": latest["name"],
            "category": latest["category"],
            "emission": round(latest["emission"], 6),
            "stake_total": latest["stake_total"],
            "stake_top1": latest["stake_top1"],
            "validators": latest["validators"],
            "miners": latest["miners"],
            "incentive_mean": latest["incentive_mean"],
            "tempo": latest["tempo"],
            "health": health,
            "health_reasons": reasons,
            "emission_series": [round(e, 6) for e in emissions],
        })

    total_emission = sum(s["emission"] for s in subnets) or 1e-9
    for s in subnets:
        s["emission_share"] = round(s["emission"] / total_emission, 4)

    ranked = sorted(subnets, key=lambda s: -s["emission"])
    for i, s in enumerate(ranked, start=1):
        s["rank"] = i

    anomalies = _anomalies(by_net)
    for s in subnets:
        s["anomaly"] = next((a for a in anomalies if a["netuid"] == s["netuid"]), None)

    return {
        "generated_at": max(r[-1]["ts"] for r in by_net.values()) if by_net else 0,
        "samples_per_subnet": len(next(iter(by_net.values()))) if by_net else 0,
        "subnet_count": len(subnets),
        "total_emission": round(total_emission, 6),
        "thresholds": THRESHOLDS,
        "subnets": sorted(subnets, key=lambda s: s["rank"]),
        "anomalies": anomalies,
        "catalogue_size": len(SUBNET_CATALOGUE),
    }


def write_json(report: dict, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return out
