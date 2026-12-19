"""Core simulation: miners, validators, Yuma-style consensus, emissions."""

from __future__ import annotations

import random
import statistics
from dataclasses import dataclass, field


@dataclass
class Miner:
    uid: int
    kind: str  # honest | lazy | copycat | colluder | sybil
    skill: float  # true quality in [0, 1]
    ring: int = -1  # collusion ring id, -1 = none
    owner: int = -1  # sybil owner id


@dataclass
class Validator:
    uid: int
    stake: float
    kind: str = "honest"  # honest | colluding
    ring: int = -1


def make_population(
    n_honest: int = 20,
    n_lazy: int = 5,
    n_copycat: int = 3,
    n_colluders: int = 6,
    n_sybil: int = 8,
    n_validators: int = 8,
    seed: int = 42,
) -> tuple[list[Miner], list[Validator]]:
    rng = random.Random(seed)
    miners: list[Miner] = []
    uid = 0
    for _ in range(n_honest):
        miners.append(Miner(uid, "honest", rng.uniform(0.55, 0.98))); uid += 1
    for _ in range(n_lazy):
        miners.append(Miner(uid, "lazy", rng.uniform(0.05, 0.3))); uid += 1
    for _ in range(n_copycat):
        miners.append(Miner(uid, "copycat", rng.uniform(0.1, 0.25))); uid += 1
    for _ in range(n_colluders):
        miners.append(Miner(uid, "colluder", rng.uniform(0.2, 0.45), ring=0)); uid += 1
    for _ in range(n_sybil):
        miners.append(Miner(uid, "sybil", rng.uniform(0.3, 0.5), owner=7)); uid += 1
    validators = []
    for i in range(n_validators):
        kind = "colluding" if i < 2 else "honest"
        validators.append(Validator(i, rng.uniform(500, 5000), kind=kind, ring=0 if kind == "colluding" else -1))
    return miners, validators


def validator_weights(v: Validator, miners: list[Miner], rng: random.Random) -> list[float]:
    """Weights a validator assigns. Honest validators score true skill with
    noise; colluding validators boost their ring and zero everyone else;
    copycat miners free-ride by mirroring the best honest miner's output,
    which honest validators partially reward (they see similar output)."""
    best_honest = max((m.skill for m in miners if m.kind == "honest"), default=0.0)
    w = []
    for m in miners:
        if v.kind == "colluding":
            w.append(1.0 if m.ring == v.ring else 0.0)
            continue
        observed = m.skill
        if m.kind == "copycat":
            observed = 0.85 * best_honest  # copied output looks good
        score = max(0.0, observed + rng.gauss(0, 0.05))
        w.append(score)
    total = sum(w)
    return [x / total for x in w] if total > 0 else [0.0] * len(w)


def yuma_consensus(weights: list[list[float]], stakes: list[float], kappa: float = 0.5) -> list[float]:
    """Yuma-style consensus: stake-weighted median clipping per miner,
    then rank-weighted aggregation (simplified, documented in README)."""
    n_miners = len(weights[0])
    total_stake = sum(stakes)
    consensus = []
    for j in range(n_miners):
        pairs = sorted((weights[i][j], stakes[i]) for i in range(len(weights)))
        # stake-weighted median
        acc, median = 0.0, pairs[-1][0]
        for val, st in pairs:
            acc += st
            if acc >= kappa * total_stake:
                median = val
                break
        # clip weights above the median, stake-weight the rest
        clipped = sum(min(weights[i][j], median) * stakes[i] for i in range(len(weights)))
        consensus.append(clipped / total_stake)
    s = sum(consensus)
    return [c / s for c in consensus] if s > 0 else consensus


def run_epoch(miners, validators, rng: random.Random) -> dict:
    W = [validator_weights(v, miners, rng) for v in validators]
    stakes = [v.stake for v in validators]
    emissions = yuma_consensus(W, stakes)
    by_kind: dict[str, float] = {}
    for m, e in zip(miners, emissions):
        by_kind[m.kind] = by_kind.get(m.kind, 0.0) + e
    return {"emissions": emissions, "by_kind": by_kind, "weights": W}


def run_scenario(epochs: int = 30, seed: int = 42, **pop_kwargs) -> dict:
    miners, validators = make_population(seed=seed, **pop_kwargs)
    rng = random.Random(seed + 1)
    totals: dict[str, float] = {}
    last = None
    for _ in range(epochs):
        last = run_epoch(miners, validators, rng)
        for k, v in last["by_kind"].items():
            totals[k] = totals.get(k, 0.0) + v / epochs
    honest_share = totals.get("honest", 0.0)
    return {
        "epochs": epochs,
        "miners": len(miners),
        "validators": len(validators),
        "emission_share_by_kind": {k: round(v, 4) for k, v in sorted(totals.items())},
        "honest_share": round(honest_share, 4),
        "attack_leakage": round(1 - honest_share - totals.get("lazy", 0.0), 4),
        "weights": last["weights"],
        "miner_kinds": [m.kind for m in miners],
        "miner_rings": [m.ring for m in miners],
        "miner_owners": [m.owner for m in miners],
        "validator_kinds": [v.kind for v in validators],
    }
