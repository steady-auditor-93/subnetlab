import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from subnetlab.sim import run_scenario, yuma_consensus
from subnetlab.detect import detect_collusion, detect_sybil_clusters, detect_weight_copying, run_all


def test_consensus_sums_to_one():
    out = yuma_consensus([[0.5, 0.5], [0.2, 0.8]], [100.0, 300.0])
    assert abs(sum(out) - 1.0) < 1e-9


def test_honest_share_dominates_without_attacks():
    r = run_scenario(epochs=10, n_lazy=0, n_copycat=0, n_colluders=0, n_sybil=0)
    assert r["honest_share"] > 0.99


def test_attacks_leak_emissions():
    r = run_scenario(epochs=10)
    assert r["attack_leakage"] > 0.05


def test_weight_copying_detected():
    w = [[0.1, 0.2, 0.7], [0.1, 0.2, 0.7], [0.6, 0.3, 0.1]]
    f = detect_weight_copying(w)
    assert len(f) == 1 and f[0]["validators"] == [0, 1]


def test_collusion_detected():
    w = [[0.5, 0.5] + [0.0] * 10]
    f = detect_collusion(w)
    assert len(f) == 1


def test_sybil_cluster_detected():
    f = detect_sybil_clusters([0.3, 0.25, 0.2], ["honest", "sybil", "sybil"], [-1, 7, 7])
    assert len(f) == 1 and f[0]["owner"] == 7


def test_full_scenario_findings_nonempty():
    r = run_scenario(epochs=5)
    assert len(run_all(r)) >= 1
