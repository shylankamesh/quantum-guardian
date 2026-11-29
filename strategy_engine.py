"""Rank measured strategy rows under hard resource constraints."""

from dataclasses import dataclass

from quantum_engine import MITIGATE, STRATEGIES, experiment

ACCURACY = "Measurement accuracy"
THROUGHPUT = "Verified outcomes per total shot"
FIDELITY = "State fidelity"
OBJECTIVES = (ACCURACY, THROUGHPUT, FIDELITY)


@dataclass(frozen=True)
class Budget:
    qubits: int
    depth: int
    two_qubit_gates: int
    total_shots: int
    minimum_acceptance: float = 0.0


def compare_strategies(state, noise, *, shots, calibration_shots, seed=2026):
    return [experiment(strategy, state, noise, shots=shots, calibration_shots=calibration_shots,
                       seed=seed) for strategy in STRATEGIES]


def assess(row, budget, objective):
    if objective not in OBJECTIVES:
        raise ValueError(f"Unknown objective {objective!r}.")
    failures = [label for key, label in (
        ("qubits", "qubits"), ("depth", "depth"), ("two_qubit_gates", "2-qubit gates"),
        ("total_shots", "shots including calibration"),
    ) if row[key] > getattr(budget, key)]
    if row["acceptance"] < budget.minimum_acceptance:
        failures.append("acceptance floor")
    if row["accepted"] == 0:
        failures.append("zero accepted shots")
    if objective == ACCURACY:
        score = 1 - row["tvd"] if row["tvd"] is not None else None
    elif objective == FIDELITY:
        score = row["fidelity"]
        if row["strategy"] == MITIGATE:
            failures.append("readout estimator only")
    else:
        score = row["success_per_total_shot"]
    if score is None:
        failures.append("objective unavailable")
    return score, failures


def recommend(rows, budget, objective):
    candidates = []
    for row in rows:
        score, failures = assess(row, budget, objective)
        if not failures:
            candidates.append((score, row))
    if not candidates:
        return None
    return min(candidates, key=lambda entry: (
        -round(entry[0], 12), entry[1]["total_shots"], entry[1]["qubits"],
        entry[1]["two_qubit_gates"], entry[1]["depth"],
    ))[1]
