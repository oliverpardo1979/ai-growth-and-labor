"""Create the RSI figures in S6 and the consumption figure in Section 5.3.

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


def investment_series(rows, p, before, growth):
    """Compute gross physical investment as a share of output and check the impact split."""
    alpha, delta = p["alpha"], p["depreciation"]
    n, gamma = p["population_growth"], p["labor_productivity_growth"]
    y = column(rows, "output_effective_labor")
    k = column(rows, "capital_effective_labor")
    c = column(rows, "consumption_effective_labor")
    u = column(rows, "inference_output_share")
    m = column(rows, "research_output_share")
    r = column(rows, "net_interest")
    share = 1 - c / y - u - m
    gk = column(rows, "capital_effective_labor_growth") + n + gamma
    np.testing.assert_allclose(share, (gk + delta) * k / y, atol=1e-10, rtol=0)
    np.testing.assert_allclose(r, alpha * y / k - delta, atol=1e-10, rtol=0)

    # Stored balanced path at 0- and the first observation at 0+.
    r0 = before["interest_rate"]
    i0 = (n + gamma + delta) * before["capital_output_ratio"]
    np.testing.assert_allclose(
        [y[0], k[0], u[0], r[0], before["research_output_share"]],
        [before["output"], before["capital"], before["inference_output_share"], r0, 0],
        atol=1e-10, rtol=0)
    consumption_gain = (c[0] - before["consumption"]) / y[0]
    decline = i0 - share[0]
    np.testing.assert_allclose(decline, consumption_gain + m[0], atol=1e-10, rtol=0)
    assert consumption_gain > m[0] > 0 and gk[0] < n + gamma
    assert (gk[0] < 0) == (before["sigma"] == 1.50 and p["chi"] == 7.5)
    t = column(rows, "time")
    year10, = np.flatnonzero(t == 10)
    assert share[year10] > i0

    # c is per effective unit of labor. The jump at date zero precedes the ten-year interval.
    jump = c[0] / before["consumption"] - 1
    consumption_growth = gamma + math.log(c[year10] / c[0]) / 10
    yield10 = p["discount"] + consumption_growth
    decade = t <= 10
    np.testing.assert_allclose(yield10, np.trapezoid(r[decade], t[decade]) / 10, atol=1e-8, rtol=0)
    assert jump > 0 and yield10 > r0
    price = column(rows, "ai_service_price")
    relative_price = price / column(rows, "wage_productivity")
    np.testing.assert_allclose(price[0], before["ai_service_price"], atol=1e-10, rtol=0)
    assert np.all(np.diff(price) < 0) and np.all(np.diff(relative_price) < 0)
    if before["sigma"] < 1:
        markup = column(rows, "ai_revenue_output_share") / u
        assert np.all(np.diff(markup) > 0)
    print(f"sigma={before['sigma']:.2f}, chi={p['chi']}: I/Y {i0:.2%} -> {share[0]:.2%}, "
          f"consumption {consumption_gain / decline:.2%} and research {m[0] / decline:.2%} "
          f"of the drop, year 10 I/Y={share[year10]:.2%}, r={r[year10]:.2%}, "
          f"consumption jump={jump:.2%}, annual per capita growth={consumption_growth:.2%}, "
          f"ten-year real yield at date zero={yield10:.2%}")

    # On a balanced path, K grows at n + growth and K/Y = alpha/(r + delta).
    r_inf = p["discount"] + growth
    i_inf = (n + growth + delta) * alpha / (r_inf + delta)
    return (r, share), (r0, i0), (r_inf, i_inf)


def activation_paths(sigmas):
    paths, limits, investment, balance = {}, {}, {}, {}
    initial = None
    for chi in CHIS:
        directory = DATA / ("rsi_chi_" + str(chi).replace(".", "_"))
        manifest = read_json(directory / "paths_manifest.json")
        path = directory / "equilibrium_paths.csv"
        verify(path, manifest["csv_sha256"])
        p = manifest["parameters"]
        bound = read_json(directory / "scenario.json")["frontier"]
        assert p["chi"] == chi
        refs = read_json(directory / "pre_rsi_reference.json")["scenarios"]
        before = {v["sigma"]: v for v in refs.values()}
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
            series, base, long_run = investment_series(rows, p, before[sigma], pair[0])
            investment[sigma, chi] = (t, *series)
            base = (gamma, gamma, *base)
            if initial is None:
                initial = base
            np.testing.assert_allclose(initial, base, rtol=0, atol=1e-10)
            assert balance.setdefault(sigma, long_run) == long_run
    return paths, limits, investment, balance, initial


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


def consumption_growth_axis(ax, discount):
    """Label the same path in units of per capita consumption growth (Euler equation)."""
    right = ax.secondary_yaxis(
        "right", functions=(lambda r: r - discount, lambda g: g + discount))
    right.set_yticks(np.round(ax.get_yticks() - discount, 12))
    right.yaxis.set_major_formatter(FuncFormatter(lambda g, _: f"{100*g:g}%".replace("-", "−")))
    right.yaxis.set_minor_locator(NullLocator())
    right.tick_params(direction="out", length=3, color="#888888", labelsize=9.5)
    right.spines["right"].set_color("#aaaaaa")
    right.spines["right"].set_linewidth(.65)
    ax.set_title("Consumption growth", loc="right", fontsize=11, pad=8)


def plot_transition(sigmas, filename, paths, limits, rates, balance, initial, discount=None):
    """Add the consumption scale for monopoly grants. S6 uses the original rate axis."""
    grant = discount is not None
    growth_scales = {
        COMPLEMENTS_AND_UNIT: [
            ([1, 1.5, 2, 2.5], (.9, 2.8)), ([1, 1.5, 2, 2.5], (.9, 2.8)),
            ([1, 1.1, 1.25, 1.5, 1.75, 2], (.945, 2.05)), ([1, 1.1, 1.25, 1.5, 1.75, 2], (.945, 2.05))],
        SUBSTITUTES: [
            ([1, 2, 3, 4, 5], (.7, 5.1)), ([1, 2, 3, 4], (.7, 4.1)),
            ([1, 1.5, 2, 3, 4, 5, 7], (.7, 7.1)), ([1, 1.5, 2, 3, 4, 5], (.7, 5.1))],
    }
    rate_scales = {
        COMPLEMENTS_AND_UNIT: [
            ([5, 5.2, 5.4, 5.6, 5.8], (4.96, 5.88)), ([18, 19, 20, 21, 22], (17.25, 22.37)),
            ([5, 5.2, 5.4, 5.6, 5.8], (4.96, 5.88)), ([20.8, 21.1, 21.4, 21.7, 22], (20.72, 22.22))],
        SUBSTITUTES: [
            ([5, 5.5, 6, 6.5, 7, 7.5, 8], (4.86, 8.05)), ([14, 16, 18, 20, 22, 24], (13.25, 24.15)),
            ([5, 6, 7, 8, 9, 10], (4.77, 10.55)), ([21, 22, 23, 24, 25, 26], (20.45, 26.25))],
    }
    if grant:
        # The output and wage growth rates in the right column are positive.
        # Consumption growth can still be negative in year 10.
        growth_scales = {
            COMPLEMENTS_AND_UNIT: [
                ([-.5, 0, .5, 1, 1.5, 2], (-.77, 2.03)), ([-.5, 0, .5, 1, 1.5, 2], (-.77, 2.03)),
                ([.3, .5, .75, 1, 1.5], (.285, 1.62)), ([.3, .5, .75, 1, 1.5], (.285, 1.62))],
            SUBSTITUTES: [
                ([.5, 1, 2, 3, 4], (.25, 4.7)), ([.5, 1, 1.5, 2, 2.5, 3], (.27, 3.28)),
                ([1, 1.5, 2, 3, 4, 5, 7], (.91, 7.23)), ([1, 1.5, 2, 3, 4, 5], (.91, 5.2))],
        }
        rate_scales = {
            COMPLEMENTS_AND_UNIT: [
                ([2, 3, 4, 5], (1.53, 5.36)), ([5, 10, 15, 20], (3.48, 22)),
                ([3.5, 4, 4.5, 5, 5.5], (3.45, 5.58)), ([15, 17, 19, 21], (14.75, 21.95))],
            SUBSTITUTES: [
                ([4, 5, 6, 7], (3.28, 7.68)), ([10, 13, 16, 19, 22], (8.53, 23.47)),
                ([5, 6, 7, 8, 9, 10], (4.35, 10.52)), ([19, 21, 23, 25], (18.65, 26.28))],
        }
    fig, axes = plt.subplots(4, 2, figsize=(8.6, 9.85))
    fig.subplots_adjust(left=.07 if grant else .085, right=.938 if grant else .98,
                        bottom=.062, top=.875, wspace=.31 if grant else .22, hspace=.57)
    names = ("Growth in output per worker", "Real wage growth",
             "Interest rate" if grant else "Net real interest rate", "Gross investment / output")
    for col, ticks in enumerate(([0, 2, 4, 6, 8, 10], [10, 100, 200, 300, 400, 500])):
        top = axes[0, col].get_position()
        fig.text((top.x0 + top.x1) / 2, .925, ("First decade", "Years 10–500")[col],
                 ha="center", fontsize=12.5, fontweight="bold")
        for row, name in enumerate(names):
            ax = axes[row, col]
            letter = "ABCDEFGH"[2 * row + col]
            format_axes(ax, f"{letter}. {name}", ticks)
            variable = row % 2
            data, ends, scales = ((paths, limits, growth_scales) if row < 2
                                  else (rates, balance, rate_scales))
            log_scale = col == 1 and row < 2
            if log_scale:
                ax.set_yscale("log")
                ax.yaxis.set_minor_locator(NullLocator())
                ax.set_title("Log scale", loc="right", fontsize=9, fontstyle="italic",
                             color="#4a5053", pad=8)
            levels, bounds = scales[sigmas][2 * col + variable]
            ax.set_yticks(np.array(levels) / 100)
            ax.set_ylim(np.array(bounds) / 100)
            ax.yaxis.set_major_formatter(FuncFormatter(lambda y, _: f"{100*y:g}%"))
            if grant and row == 2:
                consumption_growth_axis(ax, discount)
            if row == 3:
                ax.set_xlabel("Years since the grant" if grant else "Years since RSI began", fontsize=10.5)
            if col:
                for value in sorted({ends[s][variable] for s in sigmas}):
                    ax.axhline(value, color=REF, lw=1.2, ls=":")
            else:
                # The left-hand segment shows the shared pre-event balanced growth path.
                base = initial[row]
                ax.set_xlim(-1, 10)
                ax.axvline(0, color="#bbb", lw=.8)
                ax.plot([0, 10], [base, base], color=REF, lw=1.15, ls=":")
                ax.plot([-1, 0], [base, base], color=REF, lw=1.7)
                ax.plot(0, base, "o", ms=4.4, mec=REF, mfc=REF if row == 2 and not grant else "white", zorder=8)
            for sigma in reversed(sigmas):
                for chi in CHIS:
                    series = data[sigma, chi]
                    t = series[0]
                    mask = (t >= ticks[0]) & (t <= ticks[-1])
                    v = series[1 + variable][mask]
                    assert bounds[0] < 100 * v.min() and 100 * v.max() < bounds[1], letter
                    ax.plot(t[mask], v, color=COLORS[chi], lw=1.85,
                            ls="-" if sigma == sigmas[-1] else DASH,
                            label=rf"$\sigma={sigma:.2f},\ \chi={chi}$")
                    if not col and grant and row == 2 and chi == CHIS[0]:
                        # At a given elasticity the two paths start at the same return and consumption growth.
                        ax.plot(0, v[0], "o", ms=4.5, mec="white", mew=.45, mfc=REF, zorder=7)
                    if not col and row != 2:
                        ax.plot(0, v[0], "o", ms=4.5, mec="white", mew=.45, mfc=COLORS[chi], zorder=7)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=4, frameon=False,
               fontsize=10.7, columnspacing=1.4, handlelength=2.45, handletextpad=.55)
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
    for sigmas, suffix in [(COMPLEMENTS_AND_UNIT, "complements"), (SUBSTITUTES, "comparison")]:
        paths, limits, investment, balance, initial = activation_paths(sigmas)
        plot_transition(sigmas, "rsi_growth_" + suffix, paths, limits, investment, balance, initial)
    plot_consumption()
