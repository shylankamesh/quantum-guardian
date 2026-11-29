"""Quantum Guardian Streamlit application."""

from io import BytesIO
from pathlib import Path
from threading import Lock

import altair as alt
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from game_engine import new_round
from quantum_engine import (
    BARE, CORRECT, DETECT, MITIGATE, STATES, STATE_LABELS, STRATEGIES, NoiseProfile,
    bell_circuit, count_probabilities, resources, run_aer, state_measurement,
    strategy_circuit, syndrome_text,
)
from spacetime import PLACEMENTS, spacetime_circuit, spacetime_experiment
from strategy_engine import FIDELITY, OBJECTIVES, Budget, assess, compare_strategies, recommend

ROOT = Path(__file__).resolve().parent
PAGES = (
    "Mission Control", "Interactive Quantum Game", "Quantum Circuit Laboratory",
    "Benchmark Dashboard", "Strategy Advisor", "About and Scientific Methodology",
)
MISSIONS = (
    "Quantum Awakening", "Quantum Detective", "Restore the Signal", "Quantum Commander",
)
RECOVERY_LABELS = {None: "No recovery", 0: "Data qubit 0", 1: "Data qubit 1", 2: "Data qubit 2"}
CIRCUIT_STYLE = {
    "name": "iqp-dark", "backgroundcolor": "#101c2e", "linecolor": "#c5d6e9",
    "creglinecolor": "#8ca3ba", "barrierfacecolor": "#576e88",
    "gatefacecolor": "#77482f", "gatetextcolor": "#fff0df",
    "displaytext": {"quantum_channel": "X noise"},
    "displaycolor": {
        "h": ("#55e1c5", "#08262a"),
        "x": ("#82c8ff", "#0b243c"),
        "cx": ("#82c8ff", "#0b243c"),
        "cz": ("#b9afff", "#211d3a"),
        "t": ("#b9afff", "#211d3a"),
        "measure": ("#9bb1c9", "#102034"),
    },
}
FIGURE_LOCK = Lock()


def percentage(value):
    return "—" if value is None or pd.isna(value) else f"{value:.2%}"


def heading(title, detail):
    st.title(title, anchor=False)
    st.caption(detail)
    st.divider()


def navigate(page, mission=None):
    st.session_state.page = page
    if mission is not None:
        st.session_state.mission = mission


def mark_complete(mission):
    st.session_state.completed = st.session_state.get("completed", set()) | {mission}


@st.cache_data(show_spinner=False)
def load_results(name):
    return pd.read_csv(ROOT / "results" / f"{name}.csv")


@st.cache_data(show_spinner=False)
def samples(circuit_type, state="0", basis="Z", shots=1024, seed=2026):
    circuit = bell_circuit() if circuit_type == "Bell" else state_measurement(state, basis)
    counts = run_aer(circuit, shots=shots, seed=seed).get_counts()
    return count_probabilities(counts, circuit.num_clbits)


@st.cache_data(show_spinner=False)
def strategy_results(state, noise, shots, cal_shots, seed):
    return compare_strategies(state, noise, shots=shots, calibration_shots=cal_shots, seed=seed)


@st.cache_data(show_spinner=False)
def check_result(placement, t_count, depth, noise, shots, seed):
    return spacetime_experiment(placement, t_count, depth, noise, shots=shots, seed=seed)


def circuit_panel(circuit, label, *, inspect=False):
    with FIGURE_LOCK, BytesIO() as buffer:
        figure = circuit.draw("mpl", style=CIRCUIT_STYLE, fold=23, idle_wires=True)
        try:
            figure.savefig(buffer, format="png", dpi=145, bbox_inches="tight", pad_inches=.15)
            diagram = buffer.getvalue()
        finally:
            plt.close(figure)
    st.image(diagram, caption=label, width="stretch")
    if inspect:
        with st.expander("Inspect circuit instructions"):
            operations = []
            for index, item in enumerate(circuit.data):
                operation = item.operation.name
                targets = ", ".join(str(circuit.find_bit(bit).index) for bit in item.qubits)
                operations.append(f"{index + 1:02d}  {operation:<17} {targets}")
            st.code("Step  Operation          Qubit indices\n" + "\n".join(operations), language="text")


def bars(distribution, *, height=210):
    data = pd.DataFrame({"Outcome": list(distribution), "Probability": list(distribution.values())})
    chart = alt.Chart(data).mark_bar(color="#55e1c5", cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
        x=alt.X("Outcome:N", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("Probability:Q", scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(format="%")),
        tooltip=["Outcome", alt.Tooltip("Probability:Q", format=".2%")],
    ).properties(height=height)
    st.altair_chart(chart, width="stretch")
    st.caption(" · ".join(f"{key} {value:.1%}" for key, value in distribution.items()))


def control():
    heading("Quantum Guardian", "Adaptive Quantum Error Defense and Resource-Aware Strategy Game")
    left, right = st.columns([1.07, 1], gap="large")
    with left:
        st.subheader("Protect a quantum signal")
        st.write("Prepare a state, read parity checks, and choose a recovery. Then compare defenses against the same noise and a finite circuit budget.")
        st.button("Start missions", on_click=navigate, args=(PAGES[1], MISSIONS[0]), type="primary")
        st.html('<div class="qg-rule"></div>')
        st.subheader("What does protection cost?")
        sample = load_results("analytical_replication").query("bit_flip == 0.1").set_index("strategy")
        for row, label in ((BARE, "Unprotected readout error"),
                           (CORRECT, "Active correction readout error"),
                           (DETECT, "Parity detection acceptance")):
            value = sample.loc[row, "acceptance" if row == DETECT else "observed_error"]
            st.html(f'<div class="qg-record"><span>{label}</span><strong>{percentage(value)}</strong></div>')
        st.caption(f"Aer · {int(sample.iloc[0]['shots']):,} shots per strategy · 10% bit-flip probability · ideal operations")
    with right:
        st.subheader("Bell state")
        circuit_panel(bell_circuit(), "Two qubits measured in the Z basis")
        bars(samples("Bell"), height=155)
        st.caption("Aer · 1,024 shots · seed 2026")
    st.divider()
    st.subheader("Mission sequence")
    for mission, description in zip(MISSIONS, (
        "Prepare one of six states or measure a Bell pair.",
        "Identify a hidden X error using two measured parity bits.",
        "Apply a recovery and measure decoded-state fidelity.",
        "Choose a defense under device and shot constraints.",
    )):
        title, action = st.columns([3, 1])
        with title:
            st.markdown(f"**{mission}**")
            st.caption(description)
        with action:
            st.button("Open mission", key=f"open_{mission}", on_click=navigate,
                      args=(PAGES[1], mission), width="stretch")


def awakening():
    st.subheader("Quantum Awakening")
    st.write("Choose a preparation and a measurement basis. Compare the same state in different bases to see what the measurement reveals.")
    first, second, third = st.columns(3)
    kind = first.selectbox("Circuit", ("Single qubit", "Bell"))
    state = second.selectbox("Input state", STATES, format_func=STATE_LABELS.get, disabled=kind == "Bell")
    basis = third.selectbox("Measurement basis", ("Z", "X", "Y"), disabled=kind == "Bell")
    if st.button("Run measurement", type="primary"):
        st.session_state.awakening_result = (kind, state, basis)
        mark_complete(MISSIONS[0])
    if (kind, state, basis) == st.session_state.get("awakening_result"):
        circuit = bell_circuit() if kind == "Bell" else state_measurement(state, basis)
        left, right = st.columns(2)
        with left:
            circuit_panel(circuit, "Measurement circuit")
        with right:
            bars(samples(kind, state, basis))
            st.caption("Aer · 1,024 attempts with seed 2026")


def syndrome_mission(mission):
    is_recovery = mission == MISSIONS[2]
    key = "recovery" if is_recovery else "detective"
    round_key, result_key = f"{key}_round", f"{key}_result"
    serial_key = f"{key}_serial"
    st.subheader(mission)
    st.write("Use the two parity bits to decide where to apply X." if is_recovery else
             "Identify the fault from a measured syndrome. Even parity gives 0 and odd parity gives 1.")
    if st.button("Generate new signal", key=f"new_{key}"):
        st.session_state[round_key] = new_round()
        st.session_state[serial_key] = st.session_state.get(serial_key, 0) + 1
        st.session_state.pop(result_key, None)
    round_data = st.session_state.get(round_key)
    if round_data is None:
        st.info("Generate a signal to receive its measured syndrome.")
        return
    st.markdown(f"Input state **{STATE_LABELS[round_data.state]}** · syndrome **(s₀₁, s₁₂)**")
    syndrome = syndrome_text(round_data.syndrome)
    st.html(f'<div class="qg-syndrome" aria-label="Syndrome {syndrome}">{syndrome}</div>')
    with st.expander("Parity reference"):
        st.markdown("| s₀₁s₁₂ | Single-error model |\n|---|---|\n"
                    "| 00 | No error detected |\n| 10 | X on data qubit 0 |\n"
                    "| 11 | X on data qubit 1 |\n| 01 | X on data qubit 2 |")
    locked = result_key in st.session_state
    label = "Recovery operation" if is_recovery else "Your diagnosis"
    choices = RECOVERY_LABELS if is_recovery else {**RECOVERY_LABELS, None: "No error detected"}
    chosen = st.radio(label, tuple(choices), format_func=choices.get, horizontal=True,
                      key=f"action_{key}_{st.session_state[serial_key]}", disabled=locked)
    if st.button("Apply recovery" if is_recovery else "Submit diagnosis", type="primary",
                 key=f"resolve_{key}", disabled=locked):
        st.session_state[result_key] = chosen
        if chosen == round_data.hidden_error:
            mark_complete(mission)
        st.rerun()
    if locked:
        action = st.session_state[result_key]
        actual = "No inserted error" if round_data.hidden_error is None else f"X on data qubit {round_data.hidden_error}"
        if action == round_data.hidden_error:
            st.success(f"Correct. Hidden fault revealed · {actual}.")
        else:
            st.warning(f"Hidden fault revealed · {actual}. Generate a new signal to try again.")
        if is_recovery:
            _, fidelity, circuit = round_data.resolve(action)
            st.metric("Decoded state fidelity", percentage(fidelity))
            if action != round_data.hidden_error and fidelity > .999999:
                st.caption("The decoded output qubit survived this choice. A residual bit flip can remain on a redundant data qubit.")
            circuit_panel(circuit, "Circuit revealed after recovery")


def noise_controls(key, *, defaults=(0.10, 0.005, 0.02, 0.04, 0.07)):
    labels = (
        ("Bit flip per data qubit", .5), ("1-qubit depolarization λ", .25),
        ("2-qubit depolarization λ", .25), ("Readout P(1 | 0)", .49),
        ("Readout P(0 | 1)", .49),
    )
    columns = st.columns(3)
    values = [columns[index % len(columns)].slider(label, 0., limit, default, .005,
              format="%.3f", key=f"{key}_noise_{index}")
              for index, ((label, limit), default) in enumerate(zip(labels, defaults))]
    return NoiseProfile(*values)


def strategy_table(rows, budget=None, objective=None):
    fields = {
        "strategy": "Strategy", "qubits": "Qubits", "depth": "Depth", "two_qubit_gates": "2Q gates",
        "shots": "Data shots", "calibration_shots": "Cal. shots", "total_shots": "Total shots",
        "logical_error": "Logical error", "fidelity": "State fidelity", "raw_tvd": "Raw TVD",
        "tvd": "Output TVD", "acceptance": "Accepted", "conditional_success": "Success | accepted",
        "success_per_attempt": "Success | data attempt", "success_per_total_shot": "Success | total shot",
    }
    chart_rows = []
    for row in rows:
        compact = {label: row[key] for key, label in fields.items()}
        if row["strategy"] == MITIGATE:
            compact["State fidelity"] = None
        if budget is not None:
            _, reasons = assess(row, budget, objective)
            compact["Budget and objective"] = ", ".join(reasons) if reasons else "Eligible"
        chart_rows.append(compact)
    percent_columns = list(fields.values())[7:]
    st.dataframe(pd.DataFrame(chart_rows), hide_index=True, width="stretch", column_config={
        name: st.column_config.NumberColumn(format="percent") for name in percent_columns
    })
    st.caption("Logical error is pre-readout for |0⟩/|1⟩. TVD measures the output distribution. "
               "Verified outcomes use observed counts and total shots include calibration.")


def strategy_workbench(key, *, gameplay=False):
    objective = st.selectbox("Optimize for", OBJECTIVES, key=f"{key}_objective")
    with st.expander("Noise conditions", expanded=True):
        noise = noise_controls(key)
    with st.expander("Experiment and resource budget", expanded=True):
        first, second, third = st.columns(3)
        state = first.selectbox("Input state", STATES, index=1, format_func=STATE_LABELS.get, key=f"{key}_state")
        shots = int(second.number_input("Data shots", 128, 16384, 4096, 128, key=f"{key}_shots"))
        cal_shots = int(third.number_input("Shots per calibration state", 128, 4096, 1024, 128,
                                           key=f"{key}_cal"))
        qubits = int(first.number_input("Qubit limit", 1, 5, 5, key=f"{key}_qubits"))
        depth = int(second.number_input("Layer limit", 1, 64, 20, key=f"{key}_depth"))
        gates = int(third.number_input("Two-qubit gate limit", 0, 16, 8, key=f"{key}_gates"))
        total = int(first.number_input("Total shot limit", 128, 24576, 6144, 128, key=f"{key}_total"))
        acceptance = second.slider("Minimum acceptance", 0., 1., .6, .01, key=f"{key}_accept")
        seed = int(third.number_input("Aer seed", 0, 2 ** 31 - 1, 2026, key=f"{key}_seed"))
    budget = Budget(qubits, depth, gates, total, acceptance)
    choice = st.selectbox("Your defense strategy", STRATEGIES, key=f"{key}_choice") if gameplay else None
    signature = (state, noise, shots, cal_shots, seed, budget, objective, choice)
    if st.button("Run comparison", key=f"{key}_run", type="primary"):
        st.session_state[f"{key}_last"] = signature
        if gameplay:
            mark_complete(MISSIONS[3])
    if st.session_state.get(f"{key}_last") != signature:
        st.caption("Run the comparison to evaluate these settings in Aer.")
        return
    with st.spinner("Running Qiskit Aer strategies…", show_time=True):
        rows = strategy_results(state, noise, shots, cal_shots, seed)
    winner = recommend(rows, budget, objective)
    if winner:
        st.success(f"Recommended defense · {winner['strategy']}")
    else:
        st.warning("No strategy satisfies these limits and this objective. The table shows the failed constraints.")
    if gameplay:
        selected = next(row for row in rows if row["strategy"] == choice)
        _, failures = assess(selected, budget, objective)
        if failures:
            st.warning("Your choice is ineligible · " + ", ".join(failures))
        elif winner and choice == winner["strategy"]:
            st.info("Your choice matches the recommendation for this objective and budget.")
        else:
            st.info(f"Your choice · {choice}. Compare its measured performance and cost below.")
    strategy_table(rows, budget, objective)
    with st.expander("Scoring and calibration details"):
        st.write("Eligible strategies are ranked by the selected metric. Ties favor fewer total shots, "
                 "then fewer qubits, two-qubit gates, and layers.")
        mitigated = next(row for row in rows if row["strategy"] == MITIGATE)
        if mitigated["estimated_p1"] is None:
            st.warning("The sampled calibration columns matched. The corrected estimate is unavailable.")
        else:
            st.write(f"Mitigation estimated P(1) = {percentage(mitigated['estimated_p1'])} "
                     f"from raw P(1) = {percentage(mitigated['raw_p1'])} and two independent calibration jobs.")
    st.download_button("Download this comparison as CSV", pd.DataFrame(rows).to_csv(index=False),
                       "quantum-guardian-comparison.csv", "text/csv", key=f"{key}_download")


def spacetime_settings(key, *, default_placement=3):
    first, second, third = st.columns(3)
    placement = first.selectbox("Check placement", PLACEMENTS, index=default_placement, key=f"{key}_placement")
    t_count = second.selectbox("T gates", (0, 1, 3), key=f"{key}_t")
    cx_count = third.selectbox("Payload CX gates", (1, 3, 5), key=f"{key}_cx")
    with st.expander("Noise conditions"):
        noise = noise_controls(key, defaults=(0.08, .005, .02, .02, .035))
    return placement, t_count, cx_count, noise


def spacetime_assignment():
    st.write("Choose where to check a two-qubit payload. Your goal is the highest conditional state fidelity within the resource and acceptance limits.")
    placement, t_count, cx_count, noise = spacetime_settings("assignment", default_placement=0)
    with st.expander("Experiment and resource budget", expanded=True):
        first, second, third = st.columns(3)
        qubits = int(first.number_input("Qubit limit", 2, 3, 3, key="space_qubits"))
        depth = int(second.number_input("Layer limit", 2, 32, 18, key="space_depth"))
        gates = int(third.number_input("Two-qubit gate limit", 1, 12, 6, key="space_gates"))
        shots = int(first.number_input("Shots per placement", 128, 16384, 4096, 128, key="space_shots"))
        minimum = second.slider("Minimum acceptance", 0., 1., .70, .01, key="space_accept")
    budget = Budget(qubits, depth, gates, shots, minimum)
    signature = (placement, t_count, cx_count, noise, budget)
    if st.button("Evaluate check placements", key="space_run", type="primary"):
        st.session_state["space_last"] = signature
        mark_complete(MISSIONS[3])
    if st.session_state.get("space_last") != signature:
        return
    with st.spinner("Evaluating placements in Aer…", show_time=True):
        rows = [{"strategy": option, "total_shots": shots,
                 **check_result(option, t_count, cx_count, noise, shots, 2026)}
                for option in PLACEMENTS]
    winner = recommend(rows, budget, FIDELITY)
    if winner:
        st.success(f"Recommended placement · {winner['placement']}")
    else:
        st.warning("No placement satisfies your constraints for this payload.")
    outcomes = []
    for row in rows:
        _, reasons = assess(row, budget, FIDELITY)
        if row["placement"] == placement:
            if reasons:
                st.warning("Your placement is ineligible · " + ", ".join(reasons))
            else:
                st.info(f"Your placement · {placement} · fidelity {percentage(row['fidelity'])} "
                        f"· acceptance {percentage(row['acceptance'])}")
        outcomes.append({
            "Placement": row["placement"], "State fidelity": row["fidelity"],
            "Accepted": row["acceptance"], "Qubits": row["qubits"], "Layers": row["depth"],
            "2Q gates": row["two_qubit_gates"], "Budget": ", ".join(reasons) if reasons else "Eligible",
        })
    st.dataframe(pd.DataFrame(outcomes), hide_index=True, width="stretch", column_config={
        name: st.column_config.NumberColumn(format="percent") for name in ("State fidelity", "Accepted")
    })
    st.caption(f"Aer · {shots:,} shots per placement · seed 2026")


def game():
    heading("Interactive Quantum Game", "Four missions move from state preparation to choosing a quantum error defense.")
    mission = st.selectbox("Mission", MISSIONS, key="mission")
    st.caption(f"Missions completed · {len(st.session_state.get('completed', set()))} of {len(MISSIONS)}")
    if mission == MISSIONS[0]:
        awakening()
    elif mission in MISSIONS[1:3]:
        syndrome_mission(mission)
    else:
        st.subheader("Quantum Commander")
        assignment = st.radio("Assignment", ("Protect a logical qubit", "Protect a Bell payload"),
                              horizontal=True, key="commander_assignment")
        if assignment == "Protect a Bell payload":
            spacetime_assignment()
        else:
            st.write("Select your mission objective, set the limits, and commit to a defense. Aer evaluates the available options under identical conditions.")
            strategy_workbench("commander", gameplay=True)


def lab():
    heading("Quantum Circuit Laboratory", "Inspect executed Qiskit circuits and change the inputs that determine their behavior.")
    family = st.radio("Circuit family", ("State preparation", "Bell pair", "Repetition code", "Spacetime checks"),
                      horizontal=True)
    if family in ("State preparation", "Bell pair"):
        if family == "State preparation":
            state_col, basis_col = st.columns(2)
            state = state_col.selectbox("Input state", STATES, format_func=STATE_LABELS.get, key="lab_state")
            basis = basis_col.selectbox("Basis", ("Z", "X", "Y"))
            circuit = state_measurement(state, basis)
            data = samples("Single qubit", state, basis)
        else:
            circuit, data = bell_circuit(), samples("Bell")
        circuit_panel(circuit, "Qiskit circuit", inspect=True)
        bars(data)
    elif family == "Repetition code":
        a, b = st.columns(2)
        strategy = a.selectbox("Strategy", (CORRECT, DETECT, BARE))
        state = b.selectbox("Input state", STATES, index=1, format_func=STATE_LABELS.get, key="lab_code")
        probability = st.slider("Independent bit-flip probability", 0., .5, .1, .005)
        noise = NoiseProfile(probability)
        circuit = strategy_circuit(strategy, state, noise)
        size = resources(circuit)
        st.caption(f"{size.qubits} qubits · {size.depth} circuit layers · {size.two_qubit_gates} two-qubit gates")
        circuit_panel(circuit, "Encoded data, ancilla readout, and output verification", inspect=True)
        row = next(r for r in strategy_results(state, noise, 1024, 256, 2026) if r["strategy"] == strategy)
        st.metric("Decoded state fidelity", percentage(row["fidelity"]))
        st.caption(f"{row['accepted']:,} of {row['shots']:,} attempted shots accepted · seed 2026")
    else:
        placement, t_count, cx_count, noise = spacetime_settings("spacetime")
        circuit = spacetime_circuit(placement, t_count, cx_count, noise.bit_flip)
        size = resources(circuit)
        st.caption(f"{size.qubits} qubits · {size.depth} circuit layers · {size.two_qubit_gates} two-qubit gates")
        st.caption("The two fault windows insert independent X channels on both payload qubits.")
        circuit_panel(circuit, "Conjugated Pauli checks around the selected payload window", inspect=True)
        row = check_result(placement, t_count, cx_count, noise, 4096, 2026)
        fidelity, acceptance = st.columns(2)
        fidelity.metric("Payload state fidelity", percentage(row["fidelity"]))
        acceptance.metric("Accepted shots", percentage(row["acceptance"]))
        st.caption(f"{row['accepted']:,} of {row['shots']:,} attempted shots accepted · seed 2026")


def benchmark_dashboard():
    heading("Benchmark Dashboard", "Compare fixed-seed Aer experiments and download the observations used to draw the figures.")
    kind = st.radio("Experiment", ("Ideal repetition code", "Imperfect operations", "Spacetime checks"),
                    horizontal=True)
    name = {"Ideal repetition code": "analytical", "Imperfect operations": "imperfect",
            "Spacetime checks": "spacetime"}[kind]
    if name == "analytical":
        st.write("With ideal encoding and recovery, unprotected errors occur at p and corrected logical errors at 3p² − 2p³. Points show Aer samples. Bars show pointwise Wilson 95% intervals.")
        replication = st.toggle("Show independent-seed replication", value=True)
        name = "analytical_replication" if replication else name
        st.caption("Replication · 16,384 attempts per strategy and noise point." if replication else
                   "Original sweep · 8,192 attempts per point, reusing seed 2026.")
    elif name == "imperfect":
        st.write("Readout-dominated, memory-dominated, and gate-dominated profiles use the same data-shot budget. Readout mitigation also spends shots estimating the assignment matrix.")
    else:
        st.write("Compare matched Clifford and T-doped payload variants. The same compatible Pauli pair lets you isolate the effect of placement, payload depth, and T count.")
    frame = load_results(name)
    if name == "spacetime":
        first, second = st.columns(2)
        depth = first.selectbox("Payload CX gates", tuple(sorted(frame["payload_cx"].unique())))
        t_count = second.selectbox("T gate count", tuple(sorted(frame["t_count"].unique())))
        selection = frame.loc[(frame["payload_cx"] == depth) & (frame["t_count"] == t_count)]
        st.dataframe(selection[["placement", "depth", "two_qubit_gates", "shots", "acceptance",
                                "fidelity"]], hide_index=True, width="stretch")
    st.image(str(ROOT / "results" / f"{name}.png"),
             caption="Reference figure generated from the saved CSV", width="stretch")
    with st.expander("Inspect complete observations"):
        st.dataframe(frame, hide_index=True, width="stretch")
    st.download_button("Download complete CSV", (ROOT / "results" / f"{name}.csv").read_bytes(),
                       f"{name}.csv", "text/csv")


def about():
    heading("About and Scientific Methodology", "McGill’s Beyond challenge · QuantumGrad Qiskit Fall Fest 2026")
    st.subheader("What each defense does")
    st.markdown(
        "**Detection** discards runs whose parity or spacetime check flags a fault. "
        "**Correction** uses measured syndromes to apply physical X gates before decoding. "
        "**Mitigation** fits a classical distribution using separately sampled readout calibration."
    )
    st.latex(r"|\psi\rangle=\alpha|0\rangle+\beta|1\rangle\quad\mapsto\quad"
             r"\alpha|000\rangle+\beta|111\rangle")
    st.write("The three-qubit repetition code assumes single-qubit bit flips. Multiple faults can alias "
             "to the same syndrome. Arbitrary phase errors and correlated errors require other codes and noise models.")
    st.subheader("Why check placement matters")
    st.latex(r"Q=UPU^\dagger\qquad QUP=U")
    st.write("Controlled Pauli operators bracket a payload segment. The ideal interference returns "
             "the ancilla to |0⟩. Faults that anticommute with the propagated check may flip it. "
             "A check can miss commuting faults, and extra gates and readout can create new ones.")
    st.subheader("What the numbers mean")
    st.write("Fidelity compares the Aer density matrix before final verification with the ideal reference state. "
             "Total variation distance compares classical output distributions. Acceptance divides accepted "
             "data shots by attempted data shots. The shot budget includes any calibration runs.")
    st.write("All experiments use Qiskit Aer and synthetic noise models. Quantum Guardian is an "
             "educational prototype. A fault-tolerant implementation would require additional "
             "encoding, syndrome rounds, and a decoder suitable for the hardware and noise.")
    st.markdown("[Qiskit documentation](https://docs.quantum.ibm.com/) · "
                "[Qiskit Aer noise models](https://qiskit.github.io/qiskit-aer/apidocs/aer_noise.html) · "
                "[Official challenge directory](https://github.com/quantumgrad/Qiskit-Fall-Fest-2026/tree/main/QFF26-hackathon-prompts)")


def main():
    st.set_page_config(page_title="Quantum Guardian", layout="wide", initial_sidebar_state="auto")
    st.html(str(ROOT / "assets" / "dashboard.css"))
    with st.sidebar:
        st.markdown("### Quantum Guardian")
        st.caption("Qiskit Aer simulation")
        page = st.radio("Navigation", PAGES, key="page")
    if page == PAGES[0]:
        control()
    elif page == PAGES[1]:
        game()
    elif page == PAGES[2]:
        lab()
    elif page == PAGES[3]:
        benchmark_dashboard()
    elif page == PAGES[4]:
        heading("Strategy Advisor", "Rank measured defenses by your chosen objective and hard resource limits.")
        strategy_workbench("advisor")
    else:
        about()


if __name__ == "__main__":
    main()
