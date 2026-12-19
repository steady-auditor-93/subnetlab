#!/usr/bin/env python3
"""SubnetLab demo: run attack scenarios, print a robustness report,
and render site/index.html with inline SVG charts.

Run: python3 demo.py
"""

import json
from pathlib import Path

from subnetlab.sim import run_scenario
from subnetlab.detect import run_all

SCENARIOS = {
    "baseline (honest only)": dict(n_lazy=0, n_copycat=0, n_colluders=0, n_sybil=0),
    "copycats join": dict(n_lazy=0, n_colluders=0, n_sybil=0),
    "collusion ring joins": dict(n_lazy=0, n_copycat=0, n_sybil=0),
    "sybil cluster joins": dict(n_lazy=0, n_copycat=0, n_colluders=0),
    "full attack mix": dict(),
}

COLORS = {"honest": "#7be3a8", "lazy": "#5a6b9c", "copycat": "#ffb86b", "colluder": "#ff7b7b", "sybil": "#c792ff"}


def bar_svg(shares: dict, width: int = 760, height: int = 34) -> str:
    x = 0.0
    parts = []
    for kind, share in shares.items():
        w = share * width
        if w > 0.5:
            parts.append(f'<rect x="{x:.1f}" y="0" width="{w:.1f}" height="{height}" fill="{COLORS.get(kind, "#888")}"><title>{kind}: {share:.1%}</title></rect>')
        x += w
    return f'<svg width="{width}" height="{height}" role="img">' + "".join(parts) + "</svg>"


def main() -> None:
    results = {}
    for name, kwargs in SCENARIOS.items():
        r = run_scenario(epochs=30, **kwargs)
        findings = run_all(r)
        results[name] = {**r, "findings": findings}
        print(f"\n== {name} ==")
        print("emission share:", r["emission_share_by_kind"])
        print(f"honest share: {r['honest_share']:.1%}  attack leakage: {r['attack_leakage']:.1%}")
        for f in findings:
            print("  finding:", f["type"], "-", f["evidence"])

    Path("report.json").write_text(json.dumps(
        {k: {kk: vv for kk, vv in v.items() if kk != "weights"} for k, v in results.items()},
        indent=2))

    rows = []
    for name, r in results.items():
        rows.append(
            f"<div class='card'><h2>{name}</h2>{bar_svg(r['emission_share_by_kind'])}"
            f"<p>Honest miners keep <b>{r['honest_share']:.1%}</b> of emissions; "
            f"attack leakage <b>{r['attack_leakage']:.1%}</b>.</p>"
            + "".join(f"<p class='finding'>⚠ {f['type']}: {f['evidence']}</p>" for f in r["findings"])
            + "</div>"
        )
    legend = " ".join(f"<span style='color:{c}'>■</span> {k}" for k, c in COLORS.items())
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SubnetLab — Bittensor incentive stress tests</title>
<style>
 body {{ font-family: system-ui, sans-serif; margin:0; background:#0b1020; color:#e8ecf8; }}
 main {{ max-width: 880px; margin: 0 auto; padding: 40px 20px 80px; }}
 h1 {{ font-size: 38px; margin-bottom: 6px; }} .sub {{ color:#9fb0d8; }}
 .card {{ background:#141b33; border:1px solid #26325c; border-radius:14px; padding:18px 20px; margin:16px 0; }}
 .finding {{ color:#ffb86b; }} code {{ font-family: ui-monospace, monospace; }}
</style></head><body><main>
<h1>SubnetLab</h1>
<p class="sub">Stress-test your Bittensor subnet's incentive mechanism locally — before you spend TAO registering it. {legend}</p>
{''.join(rows)}
<div class="card"><h2>Run it</h2><p><code>python3 demo.py</code> · <code>python3 -m pytest tests/ -q</code></p>
<p>Yuma-style consensus (stake-weighted median clipping), miner archetypes (honest / lazy / copycat / colluder / sybil), and evidence-based detectors for weight copying, collusion concentration, and sybil clusters.</p></div>
</main></body></html>"""
    Path("site").mkdir(exist_ok=True)
    Path("site/index.html").write_text(html)
    print("\nWrote report.json and site/index.html")


if __name__ == "__main__":
    main()
