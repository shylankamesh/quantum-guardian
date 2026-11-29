from math import sqrt

import numpy as np
import pytest
from qiskit.quantum_info import Statevector, state_fidelity

from quantum_engine import (
    BARE, CORRECT, DETECT, MITIGATE, RECOVERY, STATES, STRATEGIES, NoiseProfile,
    assignment_matrix, bell_circuit, count_probabilities, experiment, measure_syndrome,
    mitigate_binary, player_recovery, preparation, repetition_error, run_aer,
    state_measurement, syndrome_text,
)
from spacetime import PLACEMENTS, spacetime_experiment


@pytest.mark.parametrize("error,expected", [(None, "00"), (0, "10"), (1, "11"), (2, "01")])
def test_little_endian_syndrome(error, expected):
    observed = measure_syndrome("+i", () if error is None else (error,))
    assert syndrome_text(observed) == expected
    assert RECOVERY[observed] == error


@pytest.mark.parametrize("state", STATES)
@pytest.mark.parametrize("error", [None, 0, 1, 2])
def test_recovery_restores_all_states(state, error):
    errors = () if error is None else (error,)
    action = RECOVERY[measure_syndrome(state, errors)]
    fidelity, _ = player_recovery(state, errors, action)
    assert fidelity == pytest.approx(1)


def test_wrong_action_can_fail():
    fidelity, _ = player_recovery("0", (0,), 2)
    assert fidelity == pytest.approx(0)


@pytest.mark.parametrize("pair", [(0, 1), (0, 2), (1, 2)])
def test_double_errors_alias_single_and_create_logical_x(pair):
    action = RECOVERY[measure_syndrome("0", pair)]
    assert action == ({0, 1, 2} - set(pair)).pop()
    fidelity, _ = player_recovery("0", pair, action)
    assert fidelity == pytest.approx(0)


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_zero_noise(strategy):
    row = experiment(strategy, "−i", NoiseProfile(), shots=128, calibration_shots=128)
    assert row["acceptance"] == pytest.approx(1)
    assert row["tvd"] == pytest.approx(0)
    assert row["fidelity"] == pytest.approx(1)


def test_preparation_matches_expected_complex_amplitudes():
    target = ([1, 0], [0, 1], [1, 1], [1, -1], [1, 1j], [1, -1j])
    for state, amplitudes in zip(STATES, target):
        expected = np.array(amplitudes, dtype=complex)
        expected /= np.linalg.norm(expected)
        assert state_fidelity(Statevector(preparation(state)), Statevector(expected)) == pytest.approx(1)
    assert run_aer(state_measurement("+i", "Y"), shots=32).get_counts() == {"0": 32}
    assert run_aer(state_measurement("-i", "Y"), shots=32).get_counts() == {"1": 32}


def test_bell_measurement_distribution():
    counts = run_aer(bell_circuit(), shots=4096, seed=2026).get_counts()
    dist = count_probabilities(counts, 2)
    assert sum(dist.values()) == pytest.approx(1)
    assert all(0 <= probability <= 1 for probability in dist.values())
    assert dist["01"] == dist["10"] == 0
    assert dist["00"] == pytest.approx(.5, abs=.04)


@pytest.mark.parametrize("p", [0, .025, .05, .1, .2, .35, .5, 1])
def test_formula_matches_independent_binomial_tail(p):
    assert repetition_error(p) == pytest.approx(3 * p * p * (1 - p) + p ** 3)


@pytest.mark.parametrize("p", [.05, .1, .2, .35])
@pytest.mark.parametrize("strategy", [BARE, CORRECT, DETECT])
def test_simulation_matches_theory_at_sampling_resolution(p, strategy):
    acceptance = p ** 3 + (1 - p) ** 3
    expected = {BARE: p, CORRECT: repetition_error(p), DETECT: p ** 3 / acceptance}[strategy]
    row = experiment(strategy, "1", NoiseProfile(p), shots=8192, seed=2026)
    uncertainty = sqrt(expected * (1 - expected) / row["accepted"])
    assert abs(row["observed_error"] - expected) <= 4 * uncertainty + 1 / row["accepted"]
    if strategy == DETECT:
        assert abs(row["acceptance"] - acceptance) < 4 * sqrt(acceptance * (1 - acceptance) / row["shots"])
    assert row["success_per_attempt"] == pytest.approx(row["acceptance"] * row["conditional_success"])


def test_detection_with_no_accepted_shots_has_no_conditional_quality():
    row = experiment(DETECT, "1", NoiseProfile(readout_01=1), shots=128)
    assert row["accepted"] == 0
    assert row["conditional_success"] is row["fidelity"] is row["tvd"] is None


def test_mitigation_uses_independent_calibration_and_valid_probabilities():
    row = experiment(MITIGATE, "0", NoiseProfile(readout_01=.12, readout_10=.24),
                     shots=4096, seed=2026, calibration_shots=2048)
    calibration = [
        {"0": row["cal_0_read_0"], "1": row["cal_0_read_1"]},
        {"0": row["cal_1_read_0"], "1": row["cal_1_read_1"]},
    ]
    matrix = assignment_matrix(calibration)
    assert matrix.sum(axis=0) == pytest.approx([1, 1])
    assert matrix[1, 0] == pytest.approx(.12, abs=.03)
    assert row["estimated_p1"] == pytest.approx(0, abs=.03)
    assert row["tvd"] < row["raw_tvd"]
    assert row["success_per_attempt"] == row["conditional_success"]
    assert row["total_shots"] == 8192
    assert sum(mitigate_binary((-.1, 1.1), matrix)) == pytest.approx(1)
    assert mitigate_binary((.5, .5), np.full((2, 2), .5)) is None


@pytest.mark.parametrize("placement", PLACEMENTS)
@pytest.mark.parametrize("t_count", [0, 1, 3])
def test_conjugated_checks_preserve_clifford_and_doped_payloads(placement, t_count):
    row = spacetime_experiment(placement, t_count, 3, NoiseProfile(), shots=128)
    assert row["acceptance"] == 1
    assert row["fidelity"] == pytest.approx(1)


def test_spacetime_reports_fidelity_yield_and_overhead():
    noise = NoiseProfile(.08, .005, .02, .02, .035)
    bare = spacetime_experiment("Unchecked", 1, 1, noise, shots=4096)
    checked = spacetime_experiment("Full span", 1, 1, noise, shots=4096)
    assert 0 < checked["acceptance"] < bare["acceptance"] == 1
    assert 0 <= bare["fidelity"] < checked["fidelity"] <= 1
    assert checked["qubits"] == bare["qubits"] + 1
    assert checked["two_qubit_gates"] == bare["two_qubit_gates"] + 3
