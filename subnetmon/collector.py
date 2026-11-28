"""Collectors: produce a tidy sample table of subnet metrics.

Two sources:
  * ``mock``  — deterministic synthetic data (default; always works, no network)
  * ``rpc``   — best-effort read of the public Subtensor websocket via the
                optional ``bittensor`` SDK. If the SDK or the network is
                unavailable the collector degrades to ``mock`` and says so.

Output schema (CSV, one row per subnet per sample):
    ts, netuid, name, category, emission, stake_total, stake_top1,
    validators, miners, incentive_mean, tempo
"""
from __future__ import annotations

import csv
import math
import random
import time
from dataclasses import dataclass, asdict
from pathlib import Path

from .config import SUBNET_CATALOGUE

FIELDS = [
    "ts", "netuid", "name", "category", "emission", "stake_total",
    "stake_top1", "validators", "miners", "incentive_mean", "tempo",
]


@dataclass
class Row:
    ts: int
    netuid: int
    name: str
    category: str
    emission: float
    stake_total: float
    stake_top1: float
    validators: int
    miners: int
    incentive_mean: float
    tempo: int

    def as_dict(self) -> dict:
        return asdict(self)


def _catalogue(netuid: int) -> tuple[str, str]:
    return SUBNET_CATALOGUE.get(netuid, (f"Subnet{netuid}", "other"))


def mock_rows(seed: int = 7, samples: int = 3, step_seconds: int = 60) -> list[Row]:
    """Deterministic synthetic samples with a couple of planted anomalies.

    Determinism matters: reviewers must get the same demo numbers we show.
    """
    rng = random.Random(seed)
    now = int(time.time())
    base: dict[int, dict] = {}
    for netuid in SUBNET_CATALOGUE:
        name, category = _catalogue(netuid)
        base[netuid] = {
            "emission": rng.uniform(0.2, 9.5),
            "stake_total": rng.uniform(8_000, 900_000),
            "stake_top1": rng.uniform(0.10, 0.55),
            "validators": rng.randint(2, 64),
            "miners": rng.randint(4, 240),
            "incentive_mean": rng.uniform(0.001, 0.05),
            "tempo": rng.choice([99, 100, 360]),
        }

    rows: list[Row] = []
    for s in range(samples):
        ts = now - (samples - 1 - s) * step_seconds
        for netuid, b in base.items():
            jitter = lambda v, p=0.04: v * (1 + rng.uniform(-p, p))
            emission = jitter(b["emission"])
            # planted anomaly: netuid 8 spikes on the last sample, netuid 21 collapses
            if s == samples - 1 and netuid == 8:
                emission *= 3.4
            if s == samples - 1 and netuid == 21:
                emission *= 0.15
            name, category = _catalogue(netuid)
            rows.append(Row(
                ts=ts, netuid=netuid, name=name, category=category,
                emission=round(emission, 6),
                stake_total=round(jitter(b["stake_total"], 0.02), 2),
                stake_top1=round(min(0.95, jitter(b["stake_top1"], 0.06)), 4),
                validators=max(1, int(round(jitter(b["validators"], 0.05)))),
                miners=max(1, int(round(jitter(b["miners"], 0.05)))),
                incentive_mean=round(jitter(b["incentive_mean"], 0.08), 8),
                tempo=b["tempo"],
            ))
    return rows


def rpc_rows(samples: int = 1, step_seconds: int = 30) -> tuple[list[Row], str]:
    """Best-effort live read. Returns (rows, note).

    Requires the optional ``bittensor`` package (``pip install bittensor``).
    We never pass a wallet: read-only queries only, no funds, no TAO.
    """
    try:
        import bittensor as bt  # type: ignore
    except Exception as exc:  # pragma: no cover - optional dependency
        return [], f"bittensor SDK not installed ({exc.__class__.__name__}); fell back to mock"

    try:
        sub = bt.subtensor(network="finney")  # type: ignore[attr-defined]
        rows: list[Row] = []
        for _ in range(samples):
            ts = int(time.time())
            for netuid in SUBNET_CATALOGUE:
                try:
                    dyn = sub.subnet(netuid)  # dynamic info: emission, tempo...
                    emission = float(getattr(dyn, "emission", 0.0) or 0.0)
                    tempo = int(getattr(dyn, "tempo", 0) or 0)
                    rows.append(Row(
                        ts=ts, netuid=netuid, name=_catalogue(netuid)[0],
                        category=_catalogue(netuid)[1],
                        emission=round(emission, 6), stake_total=0.0,
                        stake_top1=0.0, validators=0, miners=0,
                        incentive_mean=0.0, tempo=tempo,
                    ))
                except Exception:
                    continue
            time.sleep(step_seconds)
        if not rows:
            return [], "RPC reachable but returned no subnet rows; fell back to mock"
        return rows, f"live RPC sample: {len(rows)} rows"
    except Exception as exc:  # pragma: no cover - network dependent
        return [], f"RPC failed ({exc.__class__.__name__}: {exc}); fell back to mock"


def write_csv(rows: list[Row], out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow(r.as_dict())
    return out


def collect(source: str, out: Path, samples: int = 3, seed: int = 7) -> tuple[Path, str]:
    note = ""
    if source == "rpc":
        rows, note = rpc_rows(samples=max(1, samples))
        if not rows:
            rows = mock_rows(seed=seed, samples=samples)
    else:
        rows = mock_rows(seed=seed, samples=samples)
        note = f"mock source: {len(rows)} rows, deterministic seed={seed}"
    path = write_csv(rows, out)
    return path, note
