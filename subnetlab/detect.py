"""Attack detectors over validator weight matrices.

Each detector returns findings with evidence numbers, so a subnet owner
can see *why* something was flagged instead of trusting a black box.
"""

from __future__ import annotations

import math


def _corr(a: list[float], b: list[float]) -> float:
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
    return num / den if den > 0 else 0.0


def detect_weight_copying(weights: list[list[float]], threshold: float = 0.98) -> list[dict]:
    """Flag validator pairs whose weight vectors are near-identical
    (classic weight-copying signature)."""
    findings = []
    for i in range(len(weights)):
        for j in range(i + 1, len(weights)):
            c = _corr(weights[i], weights[j])
            if c >= threshold:
                findings.append({
                    "type": "weight_copying",
                    "validators": [i, j],
                    "correlation": round(c, 4),
                    "evidence": f"weight vectors correlate at {c:.4f} (>= {threshold})",
                })
    return findings


def detect_collusion(weights: list[list[float]], concentration: float = 0.9) -> list[dict]:
    """Flag validators concentrating >= `concentration` of weight on a
    small miner subset while zeroing the rest."""
    findings = []
    for i, w in enumerate(weights):
        top = sorted(w, reverse=True)
        k = max(1, len(w) // 6)
        share = sum(top[:k])
        zeros = sum(1 for x in w if x == 0.0)
        if share >= concentration and zeros >= len(w) // 2:
            findings.append({
                "type": "collusion_concentration",
                "validator": i,
                "top_subset_share": round(share, 4),
                "zeroed_miners": zeros,
                "evidence": f"top {k} miners hold {share:.1%} of weight; {zeros} miners zeroed",
            })
    return findings


def detect_sybil_clusters(emissions: list[float], kinds: list[str], owners: list[int]) -> list[dict]:
    """Flag owners controlling multiple miner UIDs whose combined emission
    exceeds the best single honest miner."""
    best_honest = max((e for e, k in zip(emissions, kinds) if k == "honest"), default=0.0)
    by_owner: dict[int, list[int]] = {}
    for idx, o in enumerate(owners):
        if o >= 0:
            by_owner.setdefault(o, []).append(idx)
    findings = []
    for owner, idxs in by_owner.items():
        combined = sum(emissions[i] for i in idxs)
        if len(idxs) > 1 and combined > best_honest:
            findings.append({
                "type": "sybil_cluster",
                "owner": owner,
                "uids": idxs,
                "combined_emission": round(combined, 4),
                "best_honest_emission": round(best_honest, 4),
                "evidence": f"{len(idxs)} UIDs earn {combined:.4f} combined vs best honest {best_honest:.4f}",
            })
    return findings


def run_all(scenario: dict) -> list[dict]:
    weights = scenario["weights"]
    emissions = [0.0] * len(scenario["miner_kinds"])
    # recompute emissions share per miner from consensus of last epoch weights
    stakes = [1.0] * len(weights)
    from .sim import yuma_consensus
    emissions = yuma_consensus(weights, stakes)
    findings = []
    findings += detect_weight_copying(weights)
    findings += detect_collusion(weights)
    findings += detect_sybil_clusters(emissions, scenario["miner_kinds"], scenario["miner_owners"])
    return findings
