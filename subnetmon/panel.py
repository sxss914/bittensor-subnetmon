"""Panel: render the metrics report into a single self-contained HTML file.

No CDN, no JS framework, no external fonts — it must open from disk, offline.
Charts are hand-rolled inline SVG so the file stays dependency-free.
"""
from __future__ import annotations

import html
import json
from pathlib import Path


def _spark(values: list[float], w: int = 110, h: int = 28) -> str:
    if not values:
        return ""
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1.0
    n = len(values)
    pts = []
    for i, v in enumerate(values):
        x = (i / max(1, n - 1)) * w
        y = h - ((v - lo) / span) * (h - 4) - 2
        pts.append(f"{x:.1f},{y:.1f}")
    colour = "#2e7d32" if values[-1] >= values[0] else "#c62828"
    return (f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'aria-label="emission trend">'
            f'<polyline fill="none" stroke="{colour}" stroke-width="1.6" points="{" ".join(pts)}"/>'
            f'</svg>')


def _bar(share: float, w: int = 120) -> str:
    pct = max(0.0, min(1.0, share))
    return (f'<svg width="{w}" height="10" viewBox="0 0 {w} 10" aria-label="share">'
            f'<rect x="0" y="0" width="{w}" height="10" fill="#eeeeee" rx="2"/>'
            f'<rect x="0" y="0" width="{pct * w:.1f}" height="10" fill="#1565c0" rx="2"/></svg>')


def render(report: dict, out: Path, title: str = "Bittensor Subnet Monitor") -> Path:
    rows = []
    for s in report["subnets"]:
        anomaly = s.get("anomaly")
        badge = ""
        if anomaly:
            cls = "bad" if anomaly["direction"] == "collapse" else "warn"
            badge = f'<span class="badge {cls}">{anomaly["direction"]} {anomaly["z"]:+.1f}σ</span>'
        reasons = "; ".join(s["health_reasons"]) or "—"
        rows.append(f"""
        <tr>
          <td class="num">{s['rank']}</td>
          <td><b>{html.escape(s['name'])}</b><div class="sub">netuid {s['netuid']} · {html.escape(s['category'])}</div></td>
          <td class="num">{s['emission']:.5f}</td>
          <td>{_bar(s['emission_share'])}<div class="sub">{s['emission_share'] * 100:.1f}%</div></td>
          <td>{_spark(s['emission_series'])}</td>
          <td class="num">{s['validators']}</td>
          <td class="num">{s['miners']}</td>
          <td class="num">{s['stake_top1'] * 100:.0f}%</td>
          <td><span class="score {'ok' if s['health'] >= 0.6 else 'mid' if s['health'] >= 0.35 else 'low'}">{s['health']:.2f}</span></td>
          <td class="why">{html.escape(reasons)} {badge}</td>
        </tr>""")

    anomalies = report["anomalies"]
    if anomalies:
        anom_html = "".join(
            f"<li><b>{html.escape(a['name'])}</b> (netuid {a['netuid']}) — "
            f"{a['direction']} {a['delta_pct']:+.1f}% · z={a['z']:+.2f} · "
            f"{a['emission_prev']:.5f} → {a['emission_last']:.5f}</li>"
            for a in anomalies
        )
    else:
        anom_html = "<li>No anomaly above threshold in this sample.</li>"

    doc = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<style>
  :root {{ --fg:#1a1a1a; --muted:#666; --line:#e5e5e5; }}
  * {{ box-sizing:border-box; }}
  body {{ font:14px/1.5 -apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;
         color:var(--fg); margin:0; padding:28px; background:#fafafa; }}
  h1 {{ font-size:20px; margin:0 0 4px; }}
  .meta {{ color:var(--muted); font-size:12px; margin-bottom:20px; }}
  .cards {{ display:flex; gap:12px; flex-wrap:wrap; margin-bottom:22px; }}
  .card {{ background:#fff; border:1px solid var(--line); border-radius:8px; padding:12px 16px; min-width:140px; }}
  .card .k {{ color:var(--muted); font-size:11px; text-transform:uppercase; letter-spacing:.04em; }}
  .card .v {{ font-size:20px; font-weight:600; }}
  table {{ width:100%; border-collapse:collapse; background:#fff; border:1px solid var(--line); border-radius:8px; overflow:hidden; }}
  th, td {{ padding:8px 10px; text-align:left; border-bottom:1px solid var(--line); vertical-align:middle; }}
  th {{ background:#f4f4f4; font-size:11px; text-transform:uppercase; letter-spacing:.04em; color:var(--muted); }}
  tr:last-child td {{ border-bottom:none; }}
  .num {{ text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap; }}
  .sub {{ color:var(--muted); font-size:11px; }}
  .why {{ color:var(--muted); font-size:11px; max-width:280px; }}
  .score {{ padding:2px 8px; border-radius:10px; font-weight:600; font-size:12px; }}
  .score.ok {{ background:#e8f5e9; color:#2e7d32; }}
  .score.mid {{ background:#fff8e1; color:#f57f17; }}
  .score.low {{ background:#ffebee; color:#c62828; }}
  .badge {{ padding:1px 6px; border-radius:8px; font-size:10px; margin-left:4px; }}
  .badge.warn {{ background:#fff3e0; color:#e65100; }}
  .badge.bad {{ background:#ffebee; color:#c62828; }}
  .panel {{ background:#fff; border:1px solid var(--line); border-radius:8px; padding:14px 18px; margin-top:20px; }}
  code {{ background:#f0f0f0; padding:1px 5px; border-radius:4px; font-size:12px; }}
</style></head>
<body>
  <h1>{html.escape(title)}</h1>
  <div class="meta">report generated from <code>{report['samples_per_subnet']}</code> samples/subnet ·
    {report['subnet_count']} subnets · total emission {report['total_emission']:.4f} ·
    thresholds in <code>config.py</code></div>

  <div class="cards">
    <div class="card"><div class="k">Subnets</div><div class="v">{report['subnet_count']}</div></div>
    <div class="card"><div class="k">Anomalies</div><div class="v">{len(report['anomalies'])}</div></div>
    <div class="card"><div class="k">Median health</div>
      <div class="v">{sorted(s['health'] for s in report['subnets'])[len(report['subnets']) // 2]:.2f}</div></div>
    <div class="card"><div class="k">Top emission</div>
      <div class="v">{report['subnets'][0]['name'] if report['subnets'] else '—'}</div></div>
  </div>

  <table>
    <thead><tr>
      <th>#</th><th>Subnet</th><th>Emission</th><th>Share</th><th>Trend</th>
      <th>Vals</th><th>Miners</th><th>Top1 stake</th><th>Health</th><th>Why</th>
    </tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table>

  <div class="panel">
    <h2 style="font-size:14px;margin:0 0 8px">Consensus / emission anomalies</h2>
    <ul style="margin:0;padding-left:18px">{anom_html}</ul>
  </div>
</body></html>
"""
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    return out


def render_from_json(report_path: Path, out: Path, title: str = "Bittensor Subnet Monitor") -> Path:
    report = json.loads(report_path.read_text(encoding="utf-8"))
    return render(report, out, title=title)
