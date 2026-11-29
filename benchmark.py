"""Run fixed-seed Aer experiments and plot the saved CSV observations."""

import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from quantum_engine import BARE, CORRECT, DETECT, NoiseProfile, experiment, repetition_error
from spacetime import PLACEMENTS, spacetime_sweep
from strategy_engine import compare_strategies

ROOT = Path(__file__).resolve().parent
SEED = 2026
PHYSICAL_ERRORS = (0, 0.025, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5)
NOISY_PROFILES = {
    "Readout dominated": NoiseProfile(0.02, 0.002, 0.008, 0.08, 0.16),
    "Memory dominated": NoiseProfile(0.12, 0.002, 0.006, 0.015, 0.025),
    "Gate dominated": NoiseProfile(0.06, 0.025, 0.075, 0.045, 0.065),
}
COLORS = ("#ffb672", "#84caff", "#50e1c3", "#cfb4ff")


def analytical_sweep(shots, *, independent_seeds=False):
    for index, probability in enumerate(PHYSICAL_ERRORS, start=1):
        seed = SEED + 1009 * index if independent_seeds else SEED
        acceptance = (1 - probability) ** 3 + probability ** 3
        expected = {
            BARE: (probability, 1),
            DETECT: (probability ** 3 / acceptance, acceptance),
            CORRECT: (repetition_error(probability), 1),
        }
        for strategy, (error, accept) in expected.items():
            yield {
                **experiment(strategy, "1", NoiseProfile(probability), shots=shots, seed=seed),
                "theory_error": error, "theory_acceptance": accept,
            }


def write_csv(path, rows):
    rows = iter(rows)
    first = next(rows)
    with Path(path).open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(first))
        writer.writeheader()
        writer.writerow(first)
        writer.writerows(rows)


def _axes(rows=1, columns=1, *, figsize=(9, 4.8), sharey=False):
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 11, "text.color": "#e6effa",
        "axes.labelcolor": "#cfdef0", "axes.edgecolor": "#354760",
        "axes.titlecolor": "#e6effa", "xtick.color": "#a5bbd2", "ytick.color": "#a5bbd2",
        "axes.facecolor": "#0d192a", "figure.facecolor": "#0d192a",
        "grid.color": "#2b3c53", "axes.spines.top": False, "axes.spines.right": False,
        "legend.labelcolor": "#e6effa", "legend.frameon": False,
    })
    fig, axes = plt.subplots(rows, columns, figsize=figsize, sharey=sharey, layout="constrained")
    if hasattr(axes, "flat"):
        for axis in axes.flat:
            axis.grid(axis="y", alpha=0.65)
    else:
        axes.grid(axis="y", alpha=0.65)
    return fig, axes


def analytical_figure(frame):
    fig, ax = _axes()
    for (strategy, series), color in zip(frame.groupby("strategy", sort=False), COLORS):
        x = series["bit_flip"]
        observed = series["observed_error"]
        ax.plot(x, series["theory_error"], color=color, linewidth=1.6, label=strategy)
        ax.errorbar(x, observed, yerr=[(observed - series["error_low"]).clip(lower=0),
                                       (series["error_high"] - observed).clip(lower=0)],
                    fmt="o", ms=4, capsize=2, color=color)
    ax.set(xlabel="Independent physical bit-flip probability",
           ylabel="Observed logical readout error", title="Repetition code under ideal operations")
    ax.legend(loc="upper left")
    ax.text(0.027, 0.70, "Lines: theory  |  Points: Aer, Wilson 95% intervals",
            color="#a5bbd2", transform=ax.transAxes, fontsize=9)
    return fig


def noisy_figure(frame):
    fig, axes = _axes(1, 3, figsize=(10, 4.0), sharey=True)
    for (profile, series), ax in zip(frame.groupby("profile", sort=False), axes):
        labels = ["Raw", "Detect", "Correct", "Mitigate"]
        heights = 100 * series["tvd"]
        ax.bar(labels, heights, color=COLORS, zorder=3)
        ax.set_title(profile, fontsize=11)
        ax.tick_params(axis="x", labelsize=8)
        ax.set_ylim(0, max(8, 1.18 * 100 * frame["tvd"].max()))
        for index, value in enumerate(heights):
            ax.annotate(f"{value:.1f}", (index, value), xytext=(0, 3),
                        textcoords="offset points", ha="center", fontsize=8)
    axes[0].set_ylabel("Distribution TVD (%) · lower is better")
    return fig


def spacetime_figure(frame):
    frame = frame.loc[(frame["payload_cx"] == 1) & frame["t_count"].isin([0, 1])]
    fig, axes = _axes(1, 2, figsize=(9, 4.1), sharey=True)
    for (t_count, series), ax in zip(frame.groupby("t_count", sort=True), axes):
        for placement, color in zip(PLACEMENTS, COLORS):
            row = series.loc[series["placement"] == placement].iloc[0]
            ax.scatter(row["acceptance"], row["fidelity"], color=color, s=57, label=placement)
        ax.set(title="Clifford payload" if t_count == 0 else "T-doped payload",
               xlabel="Accepted fraction", xlim=(0.65, 1.03), ylim=(0.68, 1.015))
    axes[0].set_ylabel("Payload state fidelity")
    axes[1].legend(loc="lower left", fontsize=8)
    return fig


def run_suite(out, *, shots=8192, calibration_shots=4096):
    out.mkdir(parents=True, exist_ok=True)
    experiments = {
        "analytical": (analytical_sweep(shots), analytical_figure),
        "analytical_replication": (
            analytical_sweep(2 * shots, independent_seeds=True), analytical_figure,
        ),
        "imperfect": (
            ({"profile": name, **row}
             for name, noise in NOISY_PROFILES.items()
             for row in compare_strategies("1", noise, shots=shots,
                                           calibration_shots=calibration_shots, seed=SEED)),
            noisy_figure,
        ),
        "spacetime": (spacetime_sweep(shots=shots), spacetime_figure),
    }
    for name, (rows, plot) in experiments.items():
        csv_file = out / f"{name}.csv"
        write_csv(csv_file, rows)
        figure = plot(pd.read_csv(csv_file))
        figure.savefig(out / f"{name}.png", dpi=145)
        plt.close(figure)
        print(f"Wrote {csv_file.name} and {name}.png", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    parser.add_argument("--shots", type=int, default=8192)
    parser.add_argument("--calibration-shots", type=int, default=4096)
    args = parser.parse_args()
    run_suite(args.output, shots=args.shots, calibration_shots=args.calibration_shots)
