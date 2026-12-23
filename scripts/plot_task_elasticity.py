"""Reproduce the three curves in Section 2.3 from the task-aggregation formula."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import NullLocator
import numpy as np
from scipy.optimize import brentq

OUTPUT = Path(__file__).resolve().parents[1] / "figures_rewrite" / "task_allocation_elasticity.pdf"
XI, OMEGA_X = 0.10, 0.10
OMEGA_L = 1.0 - OMEGA_X
LIMITS = (0.90, 1.00, 1.10)
X_MIN, X_MAX = 0.2, 10.0


def elasticity(x, s):
    """Elasticity at intensity x when the limiting elasticity is s."""
    return s * (1 + XI / x) * (1 + (OMEGA_X / OMEGA_L) * XI * (x + XI) ** (-1 / s))


def relative_price(x, s):
    """Relative price p_X / (w/A) implied by cost minimization in Appendix A.1."""
    return 1 / (XI + (OMEGA_L / OMEGA_X) * (x + XI) ** (1 / s))


def check_curve(x, s, y):
    # Use the inverse log slope of the relative price as an independent check.
    h = 1.e-5
    slope = (np.log(relative_price(x * np.exp(h), s))
             - np.log(relative_price(x * np.exp(-h), s))) / (2 * h)
    np.testing.assert_allclose(y, -1 / slope, rtol=1.e-8)
    if not np.all(np.diff(y) < 0) or not np.all(y > s):
        raise ValueError(f"Unexpected shape for limiting elasticity {s}")


def plot(output=OUTPUT):
    x = np.geomspace(X_MIN, X_MAX, 1501)
    cross = brentq(lambda u: elasticity(u, LIMITS[0]) - 1, X_MIN, X_MAX, xtol=1.e-14)
    plt.rcParams.update({
        "font.family": "STIXGeneral", "mathtext.fontset": "stix", "font.size": 11,
        "pdf.fonttype": 42, "ps.fonttype": 42, "lines.dash_capstyle": "butt",
        "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.60,
        "xtick.major.width": 0.60, "ytick.major.width": 0.60, "axes.unicode_minus": False,
        "text.color": "#191D24", "axes.labelcolor": "#191D24", "xtick.color": "#23262B",
        "ytick.color": "#23262B", "axes.edgecolor": "#43484D",
        "axes.labelsize": 11.5, "xtick.labelsize": 10, "ytick.labelsize": 10,
    })
    fig, ax = plt.subplots(figsize=(6.60, 3.92))
    fig.subplots_adjust(left=0.116, right=0.834, bottom=0.166, top=0.964)
    ax.set_xscale("log")
    ax.set_xlim(X_MIN, X_MAX)
    ax.set_ylim(.85, 1.75)
    ax.set_yticks([.9, 1., 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7])
    ax.set_xticks([.2, .5, 1, 2, 5, 10], labels=["0.2", "0.5", "1", "2", "5", "10"])
    ax.xaxis.set_minor_locator(NullLocator())
    ax.tick_params(direction="out", length=3.0, pad=4.2)
    ax.set_ylabel(r"Elasticity of substitution, $\sigma(x)$", labelpad=5)
    ax.set_xlabel(r"AI services per unit of effective labor, $x=X/(AL)$", labelpad=6)
    ax.axhline(1, color="#7F858B", lw=.84, zorder=1)
    ax.plot([cross, cross], [.85, 1], color="#93989D", lw=.78, ls=(0, (1.4, 2.1)), zorder=1)
    for y in [1.2, 1.4, 1.6]:
        ax.axhline(y, color="#E1E4E7", lw=.42, zorder=0)

    colors = ["#115D87", "#207367", "#232C3E"]
    styles = ["solid", (0, (2, 1.6)), (0, (5.4, 2.2))]
    for j, s in enumerate(LIMITS):
        y = elasticity(x, s)
        check_curve(x, s, y)
        ax.plot(x, y, color=colors[j], lw=[1.88, 1.58, 1.60][j], ls=styles[j], zorder=3)
        ax.annotate(rf"$\sigma_\infty={s:.2f}$", xy=(X_MAX, y[-1]), xytext=(6, 0),
                    textcoords="offset points", color=colors[j], va="center", ha="left",
                    fontsize=11.3, clip_on=False)
    ax.plot(cross, 1, marker="o", ms=5.6, markeredgecolor="white", markeredgewidth=.7,
            color=colors[0], zorder=5)
    for y, label in [(1.062, "Substitutes"), (.936, "Complements")]:
        ax.text(.226, y, label, va="center", ha="left", color="#454C53",
                fontsize=10.4, fontstyle="italic")
    fig.savefig(output, metadata={
        "Title": "Substitution between labor and AI at different levels of AI use",
        "Creator": "Matplotlib", "CreationDate": None,
    }, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    plot()
