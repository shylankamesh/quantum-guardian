# Quantum Guardian

**Adaptive Quantum Error Defense and Resource-Aware Strategy Game**

QuantumGrad Qiskit Fall Fest 2026 · Beyond · Team Quantum Guardian
## Team Members

**Team Name:** Quantum Guardian

| S.No | Name |
|------|------|
| 1 | Shylan Kamesh S (Leader) |
| 2 | Derin Godson |
| 3 | Dharun Karthick K |

**Institution:** Amrita Vishwa Vidyapeetham, Nagercoil

**Track:** Beyond (Advanced)
Start with the [executed scientific demo](notebooks/demo.ipynb) or run the Streamlit game below. The notebook contains the experiment code and can run independently of the app.

![Quantum Guardian Mission Control showing the Bell circuit and measured repetition-code results](assets/mission-control.png)

[Circuit laboratory screenshot](assets/circuit-lab.png) · [Mobile screenshot](assets/mission-control-mobile.png)

## Problem and educational contribution

Quantum errors can corrupt a computation while a measurement still returns a plausible answer. A defense has a cost. Detection can discard most of a useful dataset, correction introduces noisy gates, and measurement mitigation spends calibration shots.

An isolated syndrome exercise teaches which gate to apply. Quantum Guardian extends that exercise to the decision an experimenter faces when the same problem has several possible defenses. Players choose a goal, see the measurements and resources that support it, and learn when a different choice would win. The advisor ranks observed candidates under explicit limits. Its decision is reproducible from the exported rows.

## Run it

Use Python 3.10–3.12. From the project root, create and activate a virtual environment.

~~~sh
python -m venv .venv
# macOS or Linux
source .venv/bin/activate
# Windows PowerShell instead
# .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py
~~~

Open the local address printed by Streamlit. On Windows, you can also invoke `.venv\Scripts\python.exe` directly in the last two commands. To reproduce the saved experiments and verify the notebook, run the following from the same environment.

~~~sh
python -m pytest -q
python benchmark.py
python notebooks/build_demo.py --verify
~~~

The benchmark writes CSV files, then reads them back to generate the figures. Run `python notebooks/build_demo.py` to regenerate the notebook and save a fresh execution. In Jupyter or Colab, open the notebook and run all cells. The first cell installs the pinned experiment packages when needed.

## Play the missions

| Mission | What to do | What to look for |
|---|---|---|
| Quantum Awakening | Prepare one of six single-qubit states and choose X, Y, or Z measurement, or sample a Bell pair. | The same prepared state gives different statistics in different bases. |
| Quantum Detective | Generate a signal and diagnose the measured two-bit syndrome. | Each single X error flips a distinct subset of the parity checks. |
| Restore the Signal | Submit a recovery pulse, then inspect the revealed circuit and decoded-state fidelity. | A logical qubit can survive some incorrect actions that leave a fault on a redundant qubit. |
| Quantum Commander | Choose a logical-qubit defense or place a spacetime check on a Clifford or T-doped Bell payload. | A high-quality conditional result can have low throughput. The best eligible choice depends on the task. |

The Circuit Laboratory also executes the matched Clifford and T-doped spacetime experiments. The Benchmark Dashboard exposes the complete CSVs. Use Strategy Advisor to revisit the decision with different constraints.

## Challenge alignment

The complete McGill brief defines three tracks for free exploration. This project selects **error detection with spacetime codes** and implements the slide 5 experiment with ancilla-based conjugated Pauli checks, measured postselection, and quantitative Clifford-versus-T comparisons across check location, T count, and payload depth. The two other defenses in the game use a three-qubit bit-flip repetition code and independently calibrated binary readout correction. The [compliance checklist](CHALLENGE_COMPLIANCE.md) covers the brief page by page and identifies the boundaries of the implementation. [Official hackathon rules](https://www.quantumgrad.com/qiskit-fall-fest-2026/hackathon) · [McGill brief directory](https://github.com/quantumgrad/Qiskit-Fall-Fest-2026/tree/main/QFF26-hackathon-prompts)

## Architecture

~~~mermaid
flowchart LR
    UI["Streamlit missions and laboratory"] --> Game["Hidden error and player recovery"]
    UI --> Advisor["Strategy advisor"]
    UI --> Space["Conjugated Pauli checks"]
    Game --> Engine["Qiskit repetition circuits and estimators"]
    Advisor --> Engine
    Engine --> Aer["Qiskit Aer"]
    Space --> Aer
    Suite["Benchmark runner"] --> Engine
    Suite --> Space
    Suite --> CSV["CSV observations and figures"]
    CSV --> UI
    Notebook["Standalone executed notebook"] --> Suite
~~~

## Scientific method

### Repetition code and postselection

Encoding sends $|\psi\rangle=\alpha|0\rangle+\beta|1\rangle$ to $\alpha|000\rangle+\beta|111\rangle$. Ancilla measurements record the eigenvalues of $Z_0Z_1$ and $Z_1Z_2$ as parity bits. In display order $(s_{01},s_{12})$, the syndrome is $00$ for no detected error, $10$ for $X_0$, $11$ for $X_1$, and $01$ for $X_2$. In Qiskit the register value is $s_{01}+2s_{12}$, so the printed register reverses the display order. Active recovery applies the corresponding X in a classical if_test branch, then reverses encoding. Parity detection keeps measured syndrome $00$. [Qiskit bit ordering](https://quantum.cloud.ibm.com/docs/en/qiskit/bit-ordering) · [Qiskit circuit API](https://quantum.cloud.ibm.com/docs/en/api/qiskit/qiskit.circuit.QuantumCircuit)

An independent X channel acts once on every data qubit. With otherwise ideal operations, the unprotected error is $p$. Active recovery fails when at least two bits flip, giving $3p^2(1-p)+p^3=3p^2-2p^3$. Detection keeps zero or three flips. Acceptance is $A=(1-p)^3+p^3$, conditional failure is $p^3/A$, and successful outcomes per data attempt are $(1-p)^3$.

### Readout estimator

Two independent calibration jobs prepare trusted $|0\rangle$ and $|1\rangle$. The sampled assignment matrix $A$ has recorded outcomes as rows and prepared states as columns. For measured frequency $r_1$, solve $r_1=A_{10}+(A_{11}-A_{10})p_1$, then clip $p_1$ to $[0,1]$. This is the two-outcome constrained least-squares fit. An equal-column calibration makes the estimate unavailable. Total variation distance is $\tfrac12\sum_i|r_i-q_i|$ against the noiseless target distribution. The data circuit uses the selected gate and memory noise. The calibration circuits assume trusted state preparation and sample the configured asymmetric assignment noise. [Aer custom noise models](https://qiskit.github.io/qiskit-aer/apidocs/aer_noise.html)

### Spacetime checks

Prepare the check ancilla in $|+\rangle$, apply controlled $P$ before the selected segment $U$, then controlled $Q=UPU^\dagger$ afterward. The identity $QUP=U$ preserves the ideal payload and makes the final ancilla outcome 0 deterministic. A fault can change that outcome if it anticommutes with the propagated check. The circuit validates each selected Pauli pair by operator conjugation. Each check uses Z-type operators. The full-span pair $Z_1\to Z_0Z_1$ remains compatible when T gates follow the Bell entangler on qubit 0. Early, late, and full-span checks bracket different parts of the payload. The model applies independent X channels in two designated windows and optional one- and two-qubit depolarization. [IBM spacetime codes tutorial](https://qiskit.qotlabs.org/docs/tutorials/spacetime-codes) · [Qiskit Paulice](https://github.com/Qiskit/qiskit-paulice)

### Decision and metrics

The advisor compares unprotected execution, parity detection, active correction, and binary readout mitigation. It rejects any option over its qubit, depth, two-qubit-gate, or total-shot limit or below its acceptance floor. It maximizes the selected goal of output accuracy $1-\mathrm{TVD}$, pre-verification state fidelity, or observed successful outcomes per total shot. Ties prefer lower total shots, qubits, two-qubit-gate count, then depth. Mitigation is eligible for distribution objectives and its verified throughput is calculated from the raw data counts and all attempted shots.

Resource depth is the peak authored circuit depth across data and calibration. It excludes Aer instrumentation and barriers and accounts for the authored classical control dependencies. Two-qubit gates count CX and CZ. The lab reports logical error as pre-readout decoded error for $|0\rangle$ or $|1\rangle$ in the known-state task. State fidelity uses Qiskit's state_fidelity on the saved decoded or payload density matrix. Counts separately measure conditional success and yield. Final verification gates and assignment errors can change those counts. Samples are fixed-seed and uncertainties shown for count metrics are pointwise 95% Wilson intervals.

## Measured results

All rows below came from Aer. The independent-seed replication used 16,384 data shots per point. At $p=0.10$ under ideal operations:

| Strategy | Qubits / layers / 2Q gates | Error among accepted | Acceptance | Successful outcomes per data attempt |
|---|---:|---:|---:|---:|
| Unprotected | 1 / 3 / 0 | 10.03% | 100.00% | 89.97% |
| Parity detection | 5 / 12 / 8 | 0.13% | 72.74% | 72.65% |
| Active correction | 5 / 15 / 8 | 2.76% | 100.00% | 97.24% |

Theory predicts 10.00% and 2.80% for the unprotected and actively corrected branches at this point. The replicated correction value's pointwise 95% interval was 2.52–3.03%. The original 8,192-shot sweep reused seed 2026 at all probabilities and placed seven of 27 predictions outside their pointwise intervals. The replication seeded each probability with 2026 + 1009 × its one-based index and placed two of 27 predictions outside their intervals. Both sweeps retain every result. [Original sweep](results/analytical.csv) · [Replication](results/analytical_replication.csv) · [Replication figure](results/analytical_replication.png)

Under the readout-dominated profile, the observed output TVD was **9.34% raw and 1.60% after fitting**. The fit spent 8,192 additional calibration shots. In the gate-dominated profile, active correction's output TVD reached **23.51%** compared with **11.71%** unprotected. In the memory-dominated profile, correction returned **91.60%** successful outcomes per total shot against **86.66%** unprotected. [Noisy CSV](results/imperfect.csv) · [Figure](results/imperfect.png)

For the one-CX spacetime payloads, **full span gave the highest conditional fidelity among tested placements** in both variants. The Clifford fidelity went from **78.35% unchecked to 95.44%** at **76.78% acceptance**. With one T gate it went from **77.51% unchecked to 94.57%** at **76.26% acceptance**. Full span adds an ancilla and three CZ gates. [Spacetime CSV](results/spacetime.csv) · [Figure](results/spacetime.png)

## Limitations and next steps

- The repetition code corrects one X per encoded block under ideal operations. Double faults alias single faults, and a phase flip can pass both checks. Phase-flip mode and a surface-code decoder are future work.
- The spacetime lab searches a small set of authored compatible checks on two payload qubits. General Paulice-based check search, arbitrary non-Clifford synthesis, and layout optimization are open extensions.
- The synthetic noise profiles omit drift, device topology, feedback latency, and correlated noise. No quantum hardware results are included. Fidelity and mitigation-fit uncertainty are outside the reported count intervals.
- The advisor selects the best measured eligible option for a known-state verification task. It does not extrapolate to arbitrary applications or certify a difference between close candidates. A useful next step is uncertainty-aware ranking with independent replications and real device calibration.

Quantum Guardian is an educational prototype. A production fault-tolerant architecture would require substantially more encoding, repeated syndrome extraction, a suitable decoder, and device validation.

## References and AI disclosure

- Qiskit SDK, Qiskit Aer, and the challenge sources cited above. [IBM Quantum learning on quantum error correction](https://quantum.cloud.ibm.com/learning/en/courses/foundations-of-quantum-error-correction)
- Related work includes a Qiskit game about spacetime checks and T gates. Quantum Guardian focuses on comparing multiple defenses and score objectives under budgets. [Spacetime Sentinels preprint](https://arxiv.org/abs/2610.35924)
- ChatGPT assisted with research, framing, and prompt preparation, as stated in the project brief. Codex assisted with source review, implementation, debugging, documentation, experiment execution, and verification. [Full AI disclosure](AI_DISCLOSURE.md)

[MIT license](LICENSE)
