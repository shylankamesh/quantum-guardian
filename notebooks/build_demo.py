"""Build and execute the standalone demo, or replay the checked-in notebook."""

import argparse
import asyncio
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import nbformat as nbf
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / "notebooks" / "demo.ipynb"
MODULES = ("quantum_engine", "spacetime", "strategy_engine", "benchmark")
LIBRARIES = ("qiskit", "qiskit-aer", "numpy", "pandas", "matplotlib", "pylatexenc")


def build():
    requirements = [
        line for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
        if line.partition("==")[0] in LIBRARIES
    ]
    sources = {f"{name}.py": (ROOT / f"{name}.py").read_text(encoding="utf-8")
               for name in MODULES}
    markdown = nbf.v4.new_markdown_cell
    code = nbf.v4.new_code_cell
    return nbf.v4.new_notebook(
        metadata={"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}},
        cells=[
            markdown("""# Quantum Guardian

**Adaptive Quantum Error Defense and Resource-Aware Strategy Game**

QuantumGrad Qiskit Fall Fest 2026 · Beyond · McGill challenge

An error can change a measured bit or a relative phase. Quantum Guardian teaches three responses. A detection check can flag an attempt for discard. A correction circuit uses syndrome bits to repair the encoded state. Readout mitigation uses calibration data to estimate measurement probabilities. Each response spends a different resource.

This notebook contains the project’s calculation modules and can run on its own in Jupyter or Colab. The setup cell installs pinned dependencies when they are missing or differ. For local setup with Jupyter, first run `python -m pip install -r requirements.txt` from the repository root. All results use Qiskit Aer and seed 2026 unless noted."""),
            code(f"""from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

required = {requirements!r}
missing = []
for requirement in required:
    package, expected = requirement.split("==")
    try:
        if version(package) != expected:
            missing.append(requirement)
    except PackageNotFoundError:
        missing.append(requirement)
if missing:
    subprocess.check_call([sys.executable, "-m", "pip", "install", *missing])
print("Python", sys.version.split()[0])
print("Experiment dependencies:", ", ".join(required))"""),
            code(
                f"""# Embedded source, regenerated from the repository's four experiment modules.
demo_files = TemporaryDirectory(prefix="quantum-guardian-")
demo_root = Path(demo_files.name)
sources = {sources!r}
for filename, source in sources.items():
    (demo_root / filename).write_text(source, encoding="utf-8")
sys.path.insert(0, str(demo_root))""",
                metadata={"jupyter": {"source_hidden": True}, "tags": ["hide-input"]},
            ),
            markdown("""## Prepare and measure an entangled state

Hadamard on qubit 0 followed by CX from qubit 0 to 1 prepares $|\\Phi^+\\rangle=(|00\\rangle+|11\\rangle)/\\sqrt 2$. The Z-basis experiment samples the correlated outcomes."""),
            code("""from io import BytesIO
from IPython.display import Image, display
from qiskit import QuantumCircuit
from quantum_engine import (
    BARE, CORRECT, DETECT, MITIGATE, RECOVERY, NoiseProfile, assignment_matrix,
    experiment, measure_syndrome, player_recovery, run_aer, syndrome_text,
)

def show_circuit(circuit):
    import matplotlib.pyplot as plt
    figure = circuit.draw("mpl")
    with BytesIO() as buffer:
        figure.savefig(buffer, format="png", dpi=125, bbox_inches="tight")
        display(Image(data=buffer.getvalue()))
    plt.close(figure)

bell = QuantumCircuit(2, 2)
bell.h(0)
bell.cx(0, 1)
bell.measure([0, 1], [0, 1])
show_circuit(bell)
print(run_aer(bell, shots=4096, seed=2026).get_counts())"""),
            markdown("""## Extract a syndrome and restore the signal

Encoding maps $\\alpha|0\\rangle+\\beta|1\\rangle$ to $\\alpha|000\\rangle+\\beta|111\\rangle$. The ancillas measure $Z_0Z_1$ and $Z_1Z_2$ without revealing the encoded amplitudes. Here we deliberately inject $X_1$ after encoding the $|+i\\rangle$ state. Qiskit prints classical bit 1 before bit 0. Our display explicitly orders the syndrome as $(s_{01},s_{12})$.

| Syndrome in display order | Recovery |
|---|---|
| 00 | Identity |
| 10 | $X_0$ |
| 11 | $X_1$ |
| 01 | $X_2$ |

The inverse of the encoder returns the logical information to data qubit 0. Aer saves its reduced density matrix. Qiskit calculates its fidelity against the ideal prepared state. The wrong recovery below leaves an output error. Two injected errors can share a syndrome with one error."""),
            code("""initial = "+i"
fault = (1,)
syndrome = measure_syndrome(initial, fault)
recovery = RECOVERY[syndrome]
right, corrected = player_recovery(initial, fault, recovery)
wrong, _ = player_recovery(initial, fault, 0)
double_syndrome = measure_syndrome(initial, (0, 2))
double, _ = player_recovery(initial, (0, 2), RECOVERY[double_syndrome])
print(f"(s01,s12) = {syndrome_text(syndrome)} · recovery X on q{recovery}")
print(f"Correct recovery F = {right:.6f} · wrong recovery F = {wrong:.6f}")
print(f"Double-error syndrome {syndrome_text(double_syndrome)} · decoded F = {double:.6f}")
assert right > .999 and wrong < .001 and double < .001
show_circuit(corrected)"""),
            markdown("""## Analytical prediction and empirical simulation

A single unprotected bit flips with probability $p$. The majority decoder fails for two or three independent flips. Their probability is $3p^2(1-p)+p^3=3p^2-2p^3$. Parity postselection keeps zero and three flips, so $A=(1-p)^3+p^3$ and the conditional error is $p^3/A$.

The next cell runs the benchmark suites, saves CSV observations in a temporary directory, and draws the plots from those CSVs. The original ideal sweep used 8,192 attempts per point and reused a seed across probabilities. The replication uses 16,384 attempts per point and the fixed schedule `2026 + 1009 × index` with a one-based index. Both datasets are retained. Wilson 95% intervals are pointwise, with no simultaneous coverage guarantee."""),
            code("""import pandas as pd
from benchmark import run_suite

results = demo_root / "results"
run_suite(results, shots=8192, calibration_shots=4096)
display(Image(filename=str(results / "analytical_replication.png")))
analytic = pd.read_csv(results / "analytical.csv")
replication = pd.read_csv(results / "analytical_replication.csv")
for label, frame in (("Original", analytic), ("Replication", replication)):
    misses = frame.loc[(frame.theory_error < frame.error_low - 1e-12)
                       | (frame.theory_error > frame.error_high + 1e-12)]
    print(f"{label}: {len(misses)} of {len(frame)} theory values outside pointwise 95% intervals")
    if len(misses):
        display(misses[["strategy", "bit_flip", "theory_error", "observed_error"]].round(5))
display(replication.loc[replication.bit_flip.eq(.1), [
    "strategy", "theory_error", "observed_error", "error_low", "error_high",
    "acceptance", "conditional_success", "success_per_attempt",
]].round(5))"""),
            markdown("""## Readout mitigation under imperfect operations

Each column of the $2\\times2$ calibration matrix is learned from a separate Aer job on a trusted basis state. Its rows are recorded outcomes. We fit the true binary probabilities in the simplex using least squares with clipping. A calibration matrix with identical columns cannot recover the distribution.

Both raw and fitted distributions are compared against the ideal verification distribution $(1,0)$ by total variation distance. Low TVD indicates accurate output statistics. Readout mitigation leaves the underlying quantum state untouched and spends 8,192 extra calibration shots in this experiment."""),
            code("""imperfect = pd.read_csv(results / "imperfect.csv")
calibrated = imperfect.query("profile == 'Readout dominated' and strategy == @MITIGATE").iloc[0]
calibration = [
  {"0": calibrated.cal_0_read_0, "1": calibrated.cal_0_read_1},
  {"0": calibrated.cal_1_read_0, "1": calibrated.cal_1_read_1},
]
print("Sampled assignment matrix")
display(pd.DataFrame(assignment_matrix(calibration), index=["read 0", "read 1"],
                     columns=["prep 0", "prep 1"]).round(5))
display(pd.DataFrame(
    {"P(0)": [1, 1-calibrated.raw_p1, 1-calibrated.estimated_p1],
     "P(1)": [0, calibrated.raw_p1, calibrated.estimated_p1],
     "TVD": [0, calibrated.raw_tvd, calibrated.tvd]},
    index=["Ideal", "Raw", "Mitigated"],
).round(5))
display(Image(filename=str(results / "imperfect.png")))"""),
            markdown("""## McGill track study: conjugated Pauli checks

An ancilla in $|+\\rangle$ controls the pre-check $P$ and the post-check $Q=UPU^\\dagger$ around the selected segment $U$. If no fault or faulty check occurs, $QUP=U$. Faults that anticommute with the check can place the ancilla in $|-\\rangle$, which becomes outcome 1 after Hadamard. We postselect on observed outcome 0 and calculate its conditional payload fidelity against that variant’s noiseless two-qubit reference.

The full-span pair is $Z_1\\rightarrow Z_0Z_1$, which remains a Pauli pair even when a T gate follows the Bell entangler on qubit 0. The same compatibility test is evaluated numerically when each circuit is built. Early and late check pairs bracket different fault windows. The sweep covers 0, 1, or 3 T gates, and 1 or 3 payload CX gates."""),
            code("""from spacetime import spacetime_circuit

show_circuit(spacetime_circuit("Full span", t_count=1, cx_repetitions=1))
spacetime = pd.read_csv(results / "spacetime.csv")
comparison = spacetime.loc[spacetime.payload_cx.eq(1), [
    "t_count", "placement", "depth", "two_qubit_gates", "acceptance", "fidelity",
]]
display(comparison.round(5))
display(Image(filename=str(results / "spacetime.png")))"""),
            markdown("""## Compare defenses under a budget

The advisor uses observed strategies for this task and noise profile. It filters by qubits, authored circuit depth, two-qubit gates, total shots, and acceptance. The objective determines the winner. Below we maximize distribution accuracy at the same budget and show why the result changes when we remove the calibration budget. The successful-outcomes metric comes from raw verified counts and does not treat fitted probabilities as new successful shots."""),
            code("""from strategy_engine import ACCURACY, Budget, recommend

rows = imperfect.loc[imperfect.profile.eq("Readout dominated")].to_dict("records")
display(pd.DataFrame(rows)[[
    "strategy", "qubits", "depth", "two_qubit_gates", "shots", "calibration_shots",
    "total_shots", "acceptance", "conditional_success", "success_per_attempt", "tvd",
]].round(5))
for total_shots in (8192, 16384):
    budget = Budget(5, 20, 8, total_shots, .60)
    winner = recommend(rows, budget, ACCURACY)
    print(f"Budget {total_shots:,} total shots: {winner['strategy']}" if winner else "No eligible defense")"""),
            markdown("""## Conclusions and limitations

- The repetition code corrects any single X fault under ideal operations. Ideal performance tracks the majority-decoding formula, while gate and readout noise can erase the advantage.
- Postselection trades yield for conditional quality. Evaluation also needs successful outcomes per attempted shot.
- Calibration can improve an estimated probability distribution when assignment noise is identifiable. The fit cannot remove faults that already altered the quantum state.
- The spacetime experiment implements a small, restricted conjugated-check detector. It covers compatible Pauli pairs and synthetic faults, with no hardware execution, general non-Clifford check synthesis, or surface-code decoder.
- Pointwise Wilson intervals cover count metrics. State fidelity and mitigation estimates have finite-shot or calibration uncertainty that this notebook does not propagate.

Quantum Guardian is an educational prototype. Future work includes repeated syndrome rounds, correlated noise, and device-transpiled comparisons under measured calibration.

[Official challenge directory](https://github.com/quantumgrad/Qiskit-Fall-Fest-2026/tree/main/QFF26-hackathon-prompts) · [Qiskit SDK](https://docs.quantum.ibm.com/) · [Aer noise models](https://qiskit.github.io/qiskit-aer/apidocs/aer_noise.html)"""),
        ],
    )


def execute(notebook):
    with TemporaryDirectory(prefix="quantum-guardian-nb-") as directory:
        client = NotebookClient(notebook, timeout=240, kernel_name="python3",
                                resources={"metadata": {"path": directory}})
        client.execute()
    executed = [cell for cell in notebook.cells if cell.cell_type == "code"]
    if any(cell.execution_count is None for cell in executed):
        raise RuntimeError("A notebook code cell did not execute.")
    return len(executed)


if __name__ == "__main__":
    if sys.platform == "win32":
        # pyzmq's polling API needs add_reader support on Windows.
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="replay the checked-in notebook")
    args = parser.parse_args()
    notebook = nbf.read(DESTINATION, as_version=4) if args.verify else build()
    count = execute(notebook)
    if not args.verify:
        nbf.write(notebook, DESTINATION)
    print(f"{DESTINATION.name}: {count} cells executed successfully in a temporary working directory.")
