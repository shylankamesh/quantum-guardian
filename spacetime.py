"""Two-qubit payloads with ancilla-based conjugated Pauli checks."""

import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import Operator, Pauli, Statevector

from quantum_engine import (
    NoiseProfile, _state_fidelity, bit_flip_channel, resources, run_aer, wilson,
)

PLACEMENTS = ("Unchecked", "Early window", "Late window", "Full span")


def _payload(t_count, cx_repetitions):
    if t_count < 0 or cx_repetitions < 1 or cx_repetitions % 2 == 0:
        raise ValueError("Use a nonnegative T count and a positive odd CX count.")
    early = QuantumCircuit(2)
    early.h(0)
    center = QuantumCircuit(2)
    for _ in range(cx_repetitions):
        center.cx(0, 1)
    for _ in range(t_count):
        center.t(0)
    late = QuantumCircuit(2)
    return early, center, late


def _paired_check(segment, before, after):
    unitary = Operator(segment).data
    conjugate = unitary @ Pauli(before).to_matrix() @ unitary.conj().T
    if not np.allclose(conjugate, Pauli(after).to_matrix()):
        raise ValueError("The Pauli check pair does not preserve this ideal payload.")


def _control_pauli(circuit, label):
    for target, pauli in enumerate(reversed(label)):
        if pauli == "Z":
            circuit.cz(2, target)


def spacetime_circuit(placement, t_count, cx_repetitions, bit_flip=0.0, *, snapshot=False):
    """Bracket a selected payload segment with an operator pair Q = U P U†."""
    if placement not in PLACEMENTS:
        raise ValueError(f"Unknown check placement {placement!r}.")
    early, center, late = _payload(t_count, cx_repetitions)
    if placement == "Unchecked":
        circuit = QuantumCircuit(2)
    else:
        circuit = QuantumCircuit(3, 1)
        circuit.h(2)
    if placement == "Full span":
        _paired_check(early.compose(center).compose(late), "ZI", "ZZ")
        _control_pauli(circuit, "ZI")
    if placement == "Early window":
        _paired_check(early, "ZI", "ZI")
        _control_pauli(circuit, "ZI")
    circuit.barrier()
    circuit.compose(early, [0, 1], inplace=True)
    bit_flip_channel(circuit, [0, 1], bit_flip)
    if placement == "Early window":
        _control_pauli(circuit, "ZI")
    circuit.compose(center, [0, 1], inplace=True)
    if placement == "Late window":
        _paired_check(late, "ZZ", "ZZ")
        _control_pauli(circuit, "ZZ")
    circuit.barrier()
    bit_flip_channel(circuit, [0, 1], bit_flip)
    if placement in ("Late window", "Full span"):
        _control_pauli(circuit, "ZZ")
    if placement != "Unchecked":
        circuit.h(2)
        circuit.measure(2, 0)
    if snapshot:
        circuit.save_density_matrix([0, 1], label="payload", conditional=placement != "Unchecked")
    return circuit


def spacetime_experiment(placement, t_count, cx_repetitions, noise, *, shots=4096, seed=2026):
    circuit = spacetime_circuit(placement, t_count, cx_repetitions, noise.bit_flip, snapshot=True)
    result = run_aer(circuit, shots=shots, seed=seed, noise=noise)
    reference = Statevector.from_instruction(spacetime_circuit("Unchecked", t_count, cx_repetitions))
    density = result.data()["payload"]
    accepted = shots
    if placement != "Unchecked":
        accepted = result.get_counts().get("0", 0)
        density = density.get("0x0")
    fidelity = _state_fidelity(density, reference) if density is not None else None
    accept_low, accept_high = wilson(accepted, shots)
    return {
        "placement": placement, "t_count": t_count, "payload_cx": cx_repetitions,
        "seed": seed, **vars(noise), **vars(resources(circuit)),
        "shots": shots, "accepted": accepted, "acceptance": accepted / shots,
        "accept_low": accept_low, "accept_high": accept_high, "fidelity": fidelity,
    }


def spacetime_sweep(*, shots=8192, noise=NoiseProfile(0.08, 0.005, 0.02, 0.02, 0.035)):
    for t_count, cx_repetitions in ((0, 1), (1, 1), (3, 1), (0, 3), (1, 3), (3, 3)):
        for placement in PLACEMENTS:
            yield spacetime_experiment(placement, t_count, cx_repetitions, noise, shots=shots)
