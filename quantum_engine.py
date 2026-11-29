"""Circuits, Aer execution, and estimators for the repetition-code experiments."""

from dataclasses import dataclass
from math import sqrt

import numpy as np
from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
from qiskit.quantum_info import DensityMatrix, Statevector, state_fidelity
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, ReadoutError, depolarizing_error, pauli_error

STATES = ("0", "1", "+", "−", "+i", "−i")
STATE_LABELS = {state: f"|{state}⟩" for state in STATES}
# Register integer = s01 + 2*s12. Human notation explicitly lists s01 first.
RECOVERY = {0: None, 1: 0, 3: 1, 2: 2}
BARE, DETECT, CORRECT, MITIGATE = (
    "Unprotected", "Parity detection", "Active correction", "Readout mitigation"
)
STRATEGIES = (BARE, DETECT, CORRECT, MITIGATE)


@dataclass(frozen=True)
class NoiseProfile:
    bit_flip: float = 0.0
    gate_1q: float = 0.0
    gate_2q: float = 0.0
    readout_01: float = 0.0
    readout_10: float = 0.0

    def __post_init__(self):
        if any(not 0 <= value <= 1 for value in vars(self).values()):
            raise ValueError("Noise parameters must lie in [0, 1].")

    def model(self):
        model = NoiseModel()
        if self.gate_1q:
            error = depolarizing_error(self.gate_1q, 1)
            model.add_all_qubit_quantum_error(error, ["x", "z", "h", "s", "sdg", "t"])
        if self.gate_2q:
            model.add_all_qubit_quantum_error(depolarizing_error(self.gate_2q, 2), ["cx", "cz"])
        if self.readout_01 or self.readout_10:
            model.add_all_qubit_readout_error(ReadoutError([
                [1 - self.readout_01, self.readout_01],
                [self.readout_10, 1 - self.readout_10],
            ]))
        return model


@dataclass(frozen=True)
class CircuitResources:
    qubits: int
    depth: int
    two_qubit_gates: int


def resources(circuit):
    """Authored circuit costs before routing, excluding simulation instrumentation."""
    depth = circuit.depth(
        lambda item: item.operation.name not in {"barrier", "quantum_channel", "kraus"}
        and not item.operation.name.startswith("save_")
    )
    return CircuitResources(
        circuit.num_qubits, depth,
        sum(item.operation.num_qubits == 2 and item.operation.name in {"cx", "cz"}
            for item in circuit.data),
    )


def preparation(state):
    state = state.replace("-", "−")
    if state not in STATES:
        raise ValueError(f"Unknown input state {state!r}.")
    circuit = QuantumCircuit(1, name=STATE_LABELS[state])
    if state == "1":
        circuit.x(0)
    if state in ("+", "−", "+i", "−i"):
        circuit.h(0)
    if state == "−":
        circuit.z(0)
    if state == "+i":
        circuit.s(0)
    if state == "−i":
        circuit.sdg(0)
    return circuit


def state_measurement(state, basis="Z"):
    circuit = QuantumCircuit(1, 1)
    circuit.compose(preparation(state), inplace=True)
    if basis == "Y":
        circuit.sdg(0)
    if basis in ("X", "Y"):
        circuit.h(0)
    if basis not in ("X", "Y", "Z"):
        raise ValueError(f"Unknown measurement basis {basis!r}.")
    circuit.measure(0, 0)
    return circuit


def bell_circuit():
    circuit = QuantumCircuit(2, 2, name="Bell Φ+")
    circuit.h(0)
    circuit.cx(0, 1)
    circuit.measure([0, 1], [0, 1])
    return circuit


def bit_flip_channel(circuit, qubits, probability):
    if probability:
        fault = pauli_error([("X", probability), ("I", 1 - probability)]).to_instruction()
        for qubit in qubits:
            circuit.append(fault, [qubit])


def run_aer(circuit, *, shots=1024, seed=2026, noise=NoiseProfile()):
    simulator = AerSimulator(noise_model=noise.model(), max_parallel_threads=1)
    result = simulator.run(circuit, shots=shots, seed_simulator=seed).result()
    if not result.success:
        raise RuntimeError(f"Aer execution failed: {result.status}")
    return result


def count_probabilities(counts, width):
    total = sum(counts.values())
    return {f"{value:0{width}b}": counts.get(f"{value:0{width}b}", 0) / total
            for value in range(2 ** width)}


def _protected_prefix(state, bit_flip=0.0, errors=()):
    data = QuantumRegister(3, "data")
    checks = QuantumRegister(2, "check")
    syndrome = ClassicalRegister(2, "s")
    circuit = QuantumCircuit(data, checks, syndrome)
    circuit.compose(preparation(state), [0], inplace=True)
    circuit.cx(0, 1)
    circuit.cx(0, 2)
    circuit.barrier()
    bit_flip_channel(circuit, range(3), bit_flip)
    for qubit in errors:
        if qubit not in (0, 1, 2):
            raise ValueError("An injected error must target a data qubit.")
        circuit.x(qubit)
    circuit.barrier()
    # Ancillas 3 and 4 record data-0 ⊕ data-1 and data-1 ⊕ data-2.
    for left, right, ancilla in ((0, 1, 3), (1, 2, 4)):
        circuit.cx(left, ancilla)
        circuit.cx(right, ancilla)
    circuit.measure([3, 4], syndrome)
    return circuit, syndrome


def syndrome_text(value):
    return f"{value & 1}{(value >> 1) & 1}"


def measure_syndrome(state, errors=(), *, seed=2026):
    circuit, _ = _protected_prefix(state, errors=errors)
    counts = run_aer(circuit, shots=1, seed=seed).get_counts()
    return int(next(iter(counts)), 2)


def _decode(circuit):
    circuit.barrier()
    circuit.cx(0, 2)
    circuit.cx(0, 1)


def player_recovery(state, errors, action, *, seed=2026):
    """Execute the chosen physical recovery and return the actual decoded fidelity."""
    circuit, _ = _protected_prefix(state, errors=errors)
    if action is not None:
        circuit.x(action)
    _decode(circuit)
    measured = circuit.copy()
    measured.save_density_matrix([0], label="decoded")
    decoded = run_aer(measured, shots=32, seed=seed).data()["decoded"]
    fidelity = _state_fidelity(decoded, Statevector.from_instruction(preparation(state)))
    return fidelity, circuit


def strategy_circuit(strategy, state="1", noise=NoiseProfile(), *, snapshot=False):
    if strategy not in STRATEGIES:
        raise ValueError(f"Unknown strategy {strategy!r}.")
    output = ClassicalRegister(1, "out")
    conditional = strategy == DETECT
    if strategy in (DETECT, CORRECT):
        circuit, syndrome = _protected_prefix(state, bit_flip=noise.bit_flip)
        circuit.add_register(output)
        if strategy == CORRECT:
            for value in (1, 3, 2):
                with circuit.if_test((syndrome, value)):
                    circuit.x(RECOVERY[value])
        _decode(circuit)
    else:
        circuit = QuantumCircuit(QuantumRegister(1, "data"), output)
        circuit.compose(preparation(state), [0], inplace=True)
        bit_flip_channel(circuit, [0], noise.bit_flip)
    if snapshot:
        circuit.save_density_matrix([0], label="decoded", conditional=conditional)
    circuit.compose(preparation(state).inverse(), [0], inplace=True)
    circuit.measure(0, output[0])
    return circuit


def calibration_circuit(value):
    circuit = QuantumCircuit(1, 1)
    if value:
        circuit.x(0)
    circuit.measure(0, 0)
    return circuit


def calibration_counts(noise, shots, seed):
    """Run independent |0> and |1> calibration jobs with trusted preparation."""
    readout = NoiseProfile(readout_01=noise.readout_01, readout_10=noise.readout_10)
    results = []
    for value in (0, 1):
        circuit = calibration_circuit(value)
        results.append(run_aer(circuit, shots=shots, seed=seed + value, noise=readout).get_counts())
    return results


def assignment_matrix(counts):
    """Rows are recorded bits, columns are prepared bits."""
    return np.array([[column.get(str(row), 0) / sum(column.values()) for column in counts]
                     for row in (0, 1)])


def mitigate_binary(raw, matrix):
    """Binary constrained least squares: solve for P(1), then project to [0, 1]."""
    contrast = matrix[1, 1] - matrix[1, 0]
    if abs(contrast) < 1e-12:
        return None
    p1 = float(np.clip((raw[1] - matrix[1, 0]) / contrast, 0, 1))
    return 1 - p1, p1


def tvd(first, second):
    return float(np.abs(np.asarray(first) - np.asarray(second)).sum() / 2)


def wilson(successes, samples):
    if not samples:
        return None, None
    z = 1.959963984540054
    proportion = successes / samples
    width = 1 + z * z / samples
    center = (proportion + z * z / (2 * samples)) / width
    half = z * sqrt(proportion * (1 - proportion) / samples + z * z / (4 * samples ** 2)) / width
    return max(0.0, center - half), min(1.0, center + half)


def _state_fidelity(actual, reference):
    return float(np.clip(state_fidelity(DensityMatrix(actual), reference), 0, 1))


def experiment(strategy, state, noise, *, shots=4096, seed=2026, calibration_shots=1024):
    """Benchmark one strategy on a known-state survival task in its preparation basis."""
    if shots < 1 or (strategy == MITIGATE and calibration_shots < 1):
        raise ValueError("Shot counts must be positive.")
    circuit = strategy_circuit(strategy, state, noise, snapshot=True)
    result = run_aer(circuit, shots=shots, seed=seed, noise=noise)
    protected = strategy in (DETECT, CORRECT)
    good = bad = 0
    for key, occurrences in result.get_counts().items():
        bits = int(key.replace(" ", ""), 2)
        if strategy == DETECT and bits & 3:
            continue
        if bits >> (2 if protected else 0):
            bad += occurrences
        else:
            good += occurrences
    accepted = good + bad
    raw = (good / accepted, bad / accepted) if accepted else None
    estimate = raw
    ideal = (1.0, 0.0)
    calibration = None
    overhead = 0
    circuit_cost = resources(circuit)
    if strategy == MITIGATE:
        calibration = calibration_counts(noise, calibration_shots, seed + 100003)
        estimate = mitigate_binary(raw, assignment_matrix(calibration))
        overhead = 2 * calibration_shots
        calibration_depth = resources(calibration_circuit(1)).depth
        circuit_cost = CircuitResources(
            circuit_cost.qubits, max(circuit_cost.depth, calibration_depth),
            circuit_cost.two_qubit_gates,
        )
    density = result.data()["decoded"]
    if strategy == DETECT:
        density = density.get("0x0")
    fidelity = None if density is None else _state_fidelity(
        density, Statevector.from_instruction(preparation(state))
    )
    error_lo, error_hi = wilson(bad, accepted)
    accept_lo, accept_hi = wilson(accepted, shots)
    return {
        "strategy": strategy, "state": state, **vars(noise), "seed": seed,
        **vars(circuit_cost), "shots": shots, "calibration_shots": overhead,
        "total_shots": shots + overhead, "accepted": accepted, "successes": good,
        "acceptance": accepted / shots, "accept_low": accept_lo, "accept_high": accept_hi,
        "conditional_success": raw[0] if raw else None,
        "success_per_attempt": good / shots, "success_per_total_shot": good / (shots + overhead),
        "observed_error": raw[1] if raw else None, "error_low": error_lo, "error_high": error_hi,
        "fidelity": fidelity,
        "pre_readout_error": 1 - fidelity if fidelity is not None else None,
        "logical_error": 1 - fidelity if state in ("0", "1") and fidelity is not None else None,
        "raw_p1": raw[1] if raw else None, "estimated_p1": estimate[1] if estimate else None,
        "raw_tvd": tvd(raw, ideal) if raw is not None else None,
        "tvd": tvd(estimate, ideal) if estimate is not None else None,
        "cal_0_read_0": calibration[0].get("0", 0) if calibration else None,
        "cal_0_read_1": calibration[0].get("1", 0) if calibration else None,
        "cal_1_read_0": calibration[1].get("0", 0) if calibration else None,
        "cal_1_read_1": calibration[1].get("1", 0) if calibration else None,
    }


def repetition_error(probability):
    return 3 * probability ** 2 - 2 * probability ** 3
