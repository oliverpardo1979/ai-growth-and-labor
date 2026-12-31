# Global optimality of research in Section 5.2

[Section R4 of the supplementary material](https://oliverpardo1979.github.io/ai-growth-and-labor/paper/supplementary-material.pdf#page=21) applies Lemma S3 to the four delayed-adoption economies. This directory reproduces two separate results for the developer facing the specified paths of aggregate capital, effective labor and the net interest rate.

1. There is exactly one globally optimal research path in continuous time, up to changes in the control on sets of measure zero. The comparison allows different adoption dates and terminal efficiencies, including plans that stop research.
2. The [error bound](VALUE_BOUND.md) compares that optimum with the feasible spending path reconstructed from the simulated shadow price. It bounds the gain from any change in spending relative to the discounted profit from following that path.

The calculation takes the environment as given. It does not prove existence of an exact general equilibrium at the initial stocks. It covers neither the sensitivity and welfare grids nor the four additional economies with prior adoption in S3. The two-activity case has a [separate verification](../immobile_labor/README.md) using the same lemma.

## Run

In a clean Python 3.12 virtual environment, from the repository root, run

~~~sh
python -m pip install -r replication/research_optimality/requirements.txt
python replication/research_optimality/verify.py
~~~

Keep assertions enabled. To check only one economy, append `A1`, `A2`, `B1` or `B2` to the second command. Each case must end with both `PASS exact response` and `PASS value check`. A failure to enclose a quantity stops the program. The verification reads saved data and does not run the equilibrium solver. The two packages listed here suffice. If you installed the full simulation dependencies separately, their NumPy version may differ.

For tighter enclosures, set `RESEARCH_PREC=160` and `RESEARCH_FINE=2` before running the same command. The defaults are 112 bits and refinement 1. For example in PowerShell,

~~~powershell
$env:RESEARCH_PREC="160"
$env:RESEARCH_FINE="2"
python replication/research_optimality/verify.py
~~~

## Bounds

The first two columns of numbers concern the exact response. The last column concerns the numerical spending path. Its entries are fractions, rounded up. The margin is the difference between coefficients in Lemma S3, rounded down. It is not a profit or an error estimate.

| Economy | Initial speed interval | Lower bound on Γ − a | Upper bound on relative gain |
|---|---:|---:|---:|
| A1 | [0.4165, 0.4178] | 0.1489 | 2.4 × 10⁻⁹ |
| A2 | [0.4540, 0.4552] | 0.2029 | 2.2 × 10⁻⁹ |
| B1 | [0.4112, 0.4124] | 0.0733 | 3.8 × 10⁻⁹ |
| B2 | [0.5535, 0.5575] | 0.4755 | 2.4 × 10⁻⁸ |

## Inputs and implementation

- `bounds.pieces` reads `delayed_low` and `delayed_high` from [the saved paths](../data/) at 0.90 and 1.50. It verifies the SHA-256 of each archive, reads binary64 values exactly, imposes the analytical initial stocks and corrects joins of adjacent cubic pieces by linear terms. Each correction in the transformed variables is below 10⁻¹². The coordinates are log capital per unit of effective labor, the logit of efficiency divided by its cap, log consumption per unit of effective labor and the log of the shadow price per unit of effective labor. Each row of coefficients starts with the highest power.
- `bounds.proof_static` inverts the marginal revenue of sales on its positive branch, bounds curvature and the logarithmic sales derivative, and checks the margin in Lemma S3. Floating-point calculations guide the search or choose subdivisions. Arb arithmetic checks brackets and bounds on whole intervals. At a boundary the sales interval includes zero.
- `bounds.path_pieces` encloses the net rental rate computed at the archived efficiency together with the rate implied by consumption growth. `bounds.env` compares the time weight with its solution at the lower rate in each cell. After the last knot (year 7,800 in A and 5,200 in B) the interest rate is fixed at its analytical limit and log capital per unit of effective labor has slope equal to this limit minus 0.05.
- `bounds.shoot` encloses the power 0.8 of efficiency and the marginal cost of progress. The upper bound on speed drops the nonnegative marginal operating profit. This bounds progress throughout each step and hence the full range of the marginal profit. Variation of constants then encloses the next costate. Scalar comparison starts from each endpoint of the transformed efficiency interval. The lower shot crosses zero. The upper shot exceeds a bound on all remaining marginal benefits. The entire initial bracket is checked through the date used in Lemma S3.
- `gap.py` uses the net rental rate at the archived efficiency for all deviations and reoptimizes sales at the deviating efficiency. It checks the numerical path separately using interval Taylor bounds and analytical bounds at infinity. The last entry on the line `transfer, full gap, full relative gap` is the bound on the relative gain from deviating from the reconstructed spending path.
