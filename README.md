# subnetmon

**Real-time subnetwork visibility for Bittensor** — health, emissions, rank and consensus anomalies,
in one command, with **zero third-party dependencies**.

> Track 2 (Tools & Infrastructure) proof-of-concept for the **2026 Bittensor Global Hackathon**.
> Runs offline out of the box. No API keys. No wallet. No TAO. No miner.

---

## Why this exists

Track 2's "Monitoring and analytics" asks for *"real-time visibility into subnet health, emissions,
rankings, and consensus anomalies."* Most dashboards answer that by shipping a React app that needs a
hosted backend and an API key — which means a reviewer cannot run it, and an operator cannot audit it.

`subnetmon` inverts that: **a stdlib-only Python package** that produces

1. a tidy sample table (CSV) — auditable, diffable, replayable;
2. a metrics report (JSON) — explicit formulas, documented thresholds;
3. a **single self-contained HTML panel** — opens from disk, works offline, no CDN.

Every number in the panel traces back to a formula in `subnetmon/metrics.py` and a threshold in
`subnetmon/config.py`. Nothing is hidden in a frontend.

---

## Quick start (this is the whole install)

```bash
git clone <this-repo> && cd subnetmon
python -m subnetmon all
```

Then open `panel.html`.

That is it — **no `pip install`**, no virtualenv, no network. Python 3.9+.

### Step by step

```bash
python -m subnetmon collect --source mock --out data/samples.csv
python -m subnetmon metrics --in data/samples.csv --out data/report.json
python -m subnetmon panel   --in data/report.json --out panel.html
python -m subnetmon status            # machine-readable capability dump
```

### Live data (optional)

```bash
pip install bittensor        # optional, only for --source rpc
python -m subnetmon all --source rpc
```

`--source rpc` is **read-only** and talks to public Subtensor entrypoints listed in
`subnetmon/config.py`. It never loads a wallet, never signs, never spends. If the SDK or the network
is unavailable it **degrades to mock and says so** — it never silently fails.

---

## What it computes

| Metric | Where | Formula (see `metrics.py`) |
|---|---|---|
| **Emission share** | `emission_share` | `subnet.emission / Σ emission` |
| **Rank** | `rank` | sort by emission, descending |
| **Health score** | `health` | weighted 0–1: validators 0.25 · miners 0.25 · stake spread 0.25 · emission stability 0.25 |
| **Stake concentration** | `stake_top1` | top-1 validator share; flagged above 50% |
| **Emission anomaly** | `anomalies[]` | **robust z-score** on Δemission: `(d − median) / (1.4826 · MAD)` |

### The one design decision worth defending

Anomaly detection uses **median + MAD**, not mean + stdev.

With mean+stdev, a single 3.9σ spike inflates the spread enough to hide every *other* outlier — our
planted demo (one +260% spike, one −86% collapse) detected **only 1 of 2** anomalies. Switching to a
robust estimator detects **both**:

```
before (mean+stdev):  anomalies=1   → Taoshi spike  z=+3.55
after  (median+MAD) :  anomalies=2   → Taoshi spike  z=+67.18
                                    → FileTAO collapse z=-22.50
```

This is the difference between a dashboard that *shows* numbers and one that is *right* about them.

---

## Demo output (deterministic, seed=7)

```
collect: data/samples.csv  (mock source: 45 rows, deterministic seed=7)
metrics: data/report.json  subnets=15 anomalies=2
panel:   panel.html
top:     Taoshi (netuid 8) emission=31.72900 share=36.7% health=0.66
anomaly: Taoshi   spike    +260.5%  z=+67.18
anomaly: FileTAO  collapse  -85.8%  z=-22.50
```

Same seed → same numbers, every run. A reviewer can reproduce the screenshot exactly.

---

## Layout

```
subnetmon/
  config.py      # subnet catalogue, public endpoints, THRESHOLDS (all documented)
  collector.py   # mock (default) + optional rpc; writes tidy CSV
  metrics.py     # health / share / rank / robust-z anomalies
  panel.py       # inline-SVG static HTML, no JS, no CDN
  cli.py         # collect | metrics | panel | all | status
data/            # generated: samples.csv, report.json
panel.html       # generated
```

## Honest limitations

- **`--source rpc` is best-effort.** It depends on the optional `bittensor` SDK and public endpoints;
  the default `mock` path is what guarantees "clone and it runs".
- The subnet catalogue in `config.py` is a **curated subset**, not the full 64+ netuid set.
- Health weights are a **starting heuristic**, not a validated index. They are in `config.py` precisely
  so you can argue with them.
- No historical storage yet (each run overwrites `data/`). A time-series backend is the obvious next step.

## License

MIT.
