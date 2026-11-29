import pytest

from quantum_engine import BARE, CORRECT, DETECT, MITIGATE, NoiseProfile
from strategy_engine import ACCURACY, FIDELITY, OBJECTIVES, Budget, assess, compare_strategies, recommend


@pytest.fixture(scope="module")
def rows():
    noise = NoiseProfile(.08, .005, .025, .09, .12)
    return compare_strategies("1", noise, shots=2048, calibration_shots=1024)


@pytest.mark.parametrize("objective", OBJECTIVES)
def test_recommendation_obeys_every_hard_constraint(rows, objective):
    budget = Budget(qubits=1, depth=4, two_qubit_gates=0, total_shots=2048, minimum_acceptance=.99)
    best = recommend(rows, budget, objective)
    assert best["strategy"] == BARE
    assert not assess(best, budget, objective)[1]


def test_budget_counts_calibration_shots(rows):
    mitigated = next(row for row in rows if row["strategy"] == MITIGATE)
    budget = Budget(5, 64, 8, 4095)
    assert assess(mitigated, budget, ACCURACY)[1] == ["shots including calibration"]
    assert "readout estimator only" in assess(mitigated, Budget(5, 64, 8, 4096), FIDELITY)[1]


def test_calibration_circuit_also_counts_toward_peak_depth():
    rows = compare_strategies("0", NoiseProfile(), shots=128, calibration_shots=128)
    mitigated = next(row for row in rows if row["strategy"] == MITIGATE)
    assert mitigated["depth"] == 2
    assert "depth" in assess(mitigated, Budget(1, 1, 0, 384), ACCURACY)[1]


def test_depth_two_qubit_gate_and_minimum_acceptance_are_binding(rows):
    budget = Budget(5, 3, 2, 4096, .95)
    for strategy in (CORRECT, DETECT):
        row = next(row for row in rows if row["strategy"] == strategy)
        assert {"depth", "2-qubit gates"} <= set(assess(row, budget, ACCURACY)[1])
    detected = next(row for row in rows if row["strategy"] == DETECT)
    assert "acceptance floor" in assess(detected, budget, ACCURACY)[1]


def test_no_feasible_strategy(rows):
    assert recommend(rows, Budget(5, 64, 8, 1024), FIDELITY) is None


def test_tied_strategies_use_fewer_resources():
    rows = compare_strategies("1", NoiseProfile(), shots=128, calibration_shots=128)
    assert recommend(rows, Budget(5, 64, 8, 4096), ACCURACY)["strategy"] == BARE
