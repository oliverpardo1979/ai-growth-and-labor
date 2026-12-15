"""Create the three comparative figures in Section 5 from the published paths.

Run from the repository root with the environment in requirements-rewrite.txt.
No equilibrium is solved. Both the level comparisons and the welfare measure
are checked against the consumption splines used for the welfare calculation.
"""
import csv
import hashlib
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, NullLocator, PercentFormatter
import numpy as np
from scipy.interpolate import PPoly

from report_rewrite_growth_sensitivity import COMPLEMENTS_AND_UNIT, SUBSTITUTES, activation_limits

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "numerical_rewrite"
FIG = ROOT / "figures_rewrite"
CHIS = (7.5, 1.5)
COLORS = {7.5: "#24618c", 1.5: "#b36b0e"}
DASH = (0, (4, 2.2))
REF = "#555555"


def read_json(path):
    return json.loads(path.read_text(encoding="utf8"))


def verify(path, digest):
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Source hash mismatch for {path}")


def read_rows(path, sigma):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return [r for r in csv.DictReader(stream) if float(r["sigma"]) == sigma]


def column(rows, field):
    values = np.array([float(row[field]) for row in rows])
    if not np.isfinite(values).all():
        raise ValueError(f"Nonfinite observations in {field}")
    return values


def dates(rows):
    t = column(rows, "time")
    if t[0] != 0 or t[-1] < 500 or not np.all(np.diff(t) > 0):
        raise ValueError("Unexpected date range or ordering")
    return t


def activation_paths(sigmas):
    paths, limits = {}, {}
    for chi in CHIS:
        directory = DATA / ("rsi_chi_" + str(chi).replace(".", "_"))
        manifest = read_json(directory / "paths_manifest.json")
        path = directory / "equilibrium_paths.csv"
        verify(path, manifest["csv_sha256"])
        p = manifest["parameters"]
        bound = read_json(directory / "scenario.json")["frontier"]
        assert p["chi"] == chi
        for sigma in sigmas:
            rows = read_rows(path, sigma)
            t = dates(rows)
            gy = column(rows, "output_per_person_growth")
            gw = column(rows, "wage_growth")
            gamma = p["labor_productivity_growth"]
            np.testing.assert_allclose(gy, gamma + column(rows, "output_effective_labor_growth"),
                                       rtol=0, atol=1e-12)
            paths[sigma, chi] = (t, gy, gw)
            pair = activation_limits(p, sigma, bound)
            assert limits.setdefault(sigma, pair) == pair
    return paths, limits


def consumption_paths():
    folder = DATA / "welfare_comparison"
    cases = read_json(folder / "welfare_results.json")["cases"]
    paths, limits = {}, []
    for chi in CHIS:
        tag = str(chi).replace(".", "_")
        case, = (r for r in cases if r["sigma"] == 1.10 and r["chi"] == chi)
        assert case["numerically_verified"] and case["monopoly_growth"] == case["competitive_growth"]
        spline_file = folder / f"sigma_1_10_chi_{tag}_consumption_splines.json"
        verify(spline_file, case["source_sha256"][spline_file.relative_to(ROOT).as_posix()])
        spline = read_json(spline_file)["stages"]["long"]
        log_ratio = PPoly(spline["coefficients"], spline["x"], extrapolate=False)
        path = DATA / f"competitive_to_monopoly_chi_{tag}" / "comparison_paths.csv"
        rows = read_rows(path, 1.10)
        t = dates(rows)
        gap = column(rows, "consumption_counterfactual_ratio") - 1
        np.testing.assert_allclose(gap, np.expm1(log_ratio(t)), rtol=0, atol=1e-10)
        result = case["stages"]["long"]
        np.testing.assert_allclose(log_ratio(spline["x"][-1]), result["terminal_log_ratio"], atol=1e-10)
        limits.append(math.expm1(result["terminal_log_ratio"]))
        paths[chi] = (t, gap)
        if chi == 1.5:
            roots = log_ratio.roots(extrapolate=False)
            print("Years of consumption parity, low productivity:", roots)
        print(f"chi={chi}: terminal consumption gap {limits[-1]:.3%}, "
              f"consumption equivalent {result['consumption_equivalent']:.3%}")
    np.testing.assert_allclose(limits[0], limits[1], rtol=0, atol=1e-9)
    return paths, limits[0]


def format_axes(ax, panel, ticks, percent_step=0):
    ax.set_title(panel, fontsize=11, loc="left", pad=8)
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=percent_step))
    ax.set_xticks(ticks)
    ax.set_xlim(ticks[0], ticks[-1])
    ax.spines[["right", "top"]].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#aaaaaa")
        ax.spines[side].set_linewidth(.65)
    ax.tick_params(direction="out", length=3, color="#888888", labelsize=9.5)
    ax.grid(axis="y", color="#dedede", linewidth=.55)
    ax.set_axisbelow(True)


def save(fig, name):
    fig.savefig(FIG / (name + ".pdf"), metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)


def plot_activation(sigmas, filename):
    paths, limits = activation_paths(sigmas)
    fig, axes = plt.subplots(2, 2, figsize=(8.6, 5.9))
    fig.subplots_adjust(left=.082, right=.979, bottom=.104, top=.827, wspace=.215, hspace=.52)
    for row, ticks in enumerate(([0, 2, 4, 6, 8, 10], [10, 100, 200, 300, 400, 500])):
        for col, name in enumerate(("Output per worker", "Real wage")):
            ax = axes[row, col]
            letter = "ABCD"[2 * row + col]
            format_axes(ax, f"{letter}. {name}", ticks)
            ax.set_title("Log scale" if row else "Linear scale", loc="right",
                         fontsize=9, fontstyle="italic", color="#4a5053", pad=8)
            if row:
                ax.set_yscale("log")
                ax.yaxis.set_minor_locator(NullLocator())
            if sigmas == COMPLEMENTS_AND_UNIT:
                levels = [1, 1.1, 1.25, 1.5, 1.75, 2] if row else [1, 1.5, 2, 2.5]
                bounds = (.00945, .0205) if row else (.009, .028)
            else:
                if row:
                    levels = [1, 1.5, 2, 3, 4, 5, 7] if col == 0 else [1, 1.5, 2, 3, 4, 5]
                else:
                    levels = range(1, (5, 4)[col] + 1)
                bounds = (.007, ((.051, .041), (.071, .051))[row][col])
            ax.yaxis.set_major_formatter(FuncFormatter(lambda y, _: f"{100*y:g}%"))
            ax.set_yticks(np.array(levels) / 100)
            ax.set_ylim(*bounds)
            if row:
                for value in sorted({limits[sigma][col] for sigma in sigmas}):
                    ax.axhline(value, color=REF, lw=1.15, ls=":")
                ax.set_xlabel("Years since RSI began", fontsize=10)
            for sigma in reversed(sigmas):
                for chi in CHIS:
                    data = paths[sigma, chi]
                    t = data[0]
                    chosen = (t >= ticks[0]) & (t <= ticks[-1])
                    growth = data[1+col][chosen]
                    if row and np.any(growth <= 0):
                        raise ValueError(f"Panel {letter} requires positive growth on a log scale.")
                    ax.plot(t[chosen], growth, color=COLORS[chi],
                            lw=1.8, ls="-" if sigma == sigmas[-1] else DASH,
                            label=rf"$\sigma={sigma:.2f},\ \chi={chi}$")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=4, frameon=False,
               fontsize=10, columnspacing=1.5, handlelength=2.6, handletextpad=.5)
    save(fig, filename)


def plot_consumption():
    paths, limit_gap = consumption_paths()
    fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.48))
    fig.subplots_adjust(left=.09, right=.978, bottom=.17, top=.745, wspace=.215)
    for j, (ax, ticks) in enumerate(zip(axes, ([0, 10, 20, 30, 40, 50, 60],
                                               [0, 100, 200, 300, 400, 500]))):
        format_axes(ax, ("A. First 60 years", "B. First 500 years")[j], ticks)
        ax.set_xlabel("Years since the grant", fontsize=10)
        ax.set_ylim((-.09, .32) if j == 0 else (-.10, .74))
        ax.set_yticks(np.arange(-5, 31, 5)/100 if j == 0 else np.arange(-10, 71, 10)/100)
        ax.axhline(0, lw=1, color=REF)
        if j == 1:
            ax.axhline(limit_gap, ls=":", lw=1.2, color=REF)
            ax.text(9, limit_gap-.02, f"Long-run gain: {limit_gap:.1%}", va="top", fontsize=9)
        for chi in CHIS:
            t, gap = paths[chi]
            mask = t <= ticks[-1]
            ax.plot(t[mask], gap[mask], lw=1.9, color=COLORS[chi],
                    ls="-" if chi == 7.5 else DASH, label=rf"$\chi={chi}$")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=2, fontsize=11,
               frameon=False, handlelength=2.8)
    save(fig, "welfare_consumption_comparison")


if __name__ == "__main__":
    plt.rcParams.update({"font.family": "DejaVu Serif", "font.size": 10,
                         "mathtext.fontset": "dejavuserif", "pdf.fonttype": 42})
    plot_activation(COMPLEMENTS_AND_UNIT, "rsi_growth_complements")
    plot_activation(SUBSTITUTES, "rsi_growth_comparison")
    plot_consumption()
