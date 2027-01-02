# Replication guide

Companion code for Oliver Pardo's [working paper](https://oliverpardo1979.github.io/ai-growth-and-labor/paper/the-future-of-growth-and-human-labor-under-recursive-ai-self-improvement.pdf),
*The Upside of Being Replaceable: AI, Market Structure, and Growth*.

## Which replication files should I use?

For **Figures 1 and 2 in Section 2.3**, run the following from the project root.

```sh
python -m pip install -r requirements-rewrite.txt
python scripts/plot_task_allocation.py
python scripts/plot_task_elasticity.py
```

Figure 1 evaluates the task distribution in (A3) at a common relative price of 0.01
and an illustrative task elasticity of 0.50. Figure 2 plots (8). Both scripts write
PDFs to `figures_rewrite/` without solving for equilibrium paths.

For **Section 5 and Sections S3–S4**, start with [the current task model](replication/README.md).
After installation, `python replication/replicate.py --figures` computes the statistics
and redraws Figures 7–10 plus the archived consumption and interest rate example. The additional options `--solve` and `--welfare` run the solvers.

For **the four economies in Section 5.2**, the [research optimality check](replication/research_optimality/README.md) reproduces the continuous-time comparison in R4. It uses Lemma S3 and bounds the possible gain from changing the simulated spending path.

For **Figure 11 and Section 6.3**, use the [two-activity solver and continuous-time verification](replication/immobile_labor/README.md). The interval check in S2.3 requires python-flint in addition to the dependencies for Section 5.

<a id="section-64"></a>

### Section 6.4

[Proposition 11](sections_rewrite/17_discussion_and_extensions.tex#L188) compares a monopoly grant with continued competition, starting from the same competitive path without AI. Both economies have the same lower bound $m$ on the productivity of AI relative to workers. The comparison assumes that both equilibria exist.

[Section S6](sections_rewrite/appendix_productivity_floor.tex) gives the analytical derivation. Steps 2 and 5 derive long-run wage growth under competition and monopoly. Step 6 shows that the wage ratio converges to $m^*/m$, where equation (51) defines $m^*$. The ratio is one at the threshold. The four simulations in Section 5.2 use the baseline technology and do not supply observations for this comparison.

### Archived experiments

The commands in Section 2 below and the related historical manifests cover the
constant-elasticity experiments and the interactive explorer.

## Reading the constant-elasticity experiments

[Supplementary Material (PDF)](replication/experiments.pdf) opens with two experiments with zero shift. R1 expands the illustration in Section S5 of the online appendix. [R2](replication/experiments.pdf#page=7) documents the eight paths in the [interactive explorer](https://oliverpardo1979.github.io/ai-growth-and-labor/#explore). R3 gives the numerical methods, equilibrium checks and the calculation of welfare for R1. R4 verifies research optimality for the four delayed-adoption economies, R5 illustrates the welfare bound, R6 reports additional sensitivity exercises and R7 plots the eight transition paths.

The source files are in `replication/constant_elasticity/` and `sections_rewrite/`. To rebuild the supplementary material from the saved results, run the following commands from the root, keeping the auxiliary files for cross-references.

```sh
tectonic -X compile --keep-intermediates main_rewrite.tex
tectonic -X compile --keep-intermediates online_appendix.tex
tectonic -X compile --keep-intermediates replication_experiments.tex
```

The last command writes `replication_experiments.pdf` in the root. Its distributed copy is `replication/experiments.pdf`.

## 1. Install

Clone or download this repository. From its root, using Python 3.12:

```sh
python -m venv .venv
```

Activate with `.venv\Scripts\Activate.ps1` in Windows PowerShell, or
`source .venv/bin/activate` on macOS/Linux. Then:

```sh
python -m pip install -r requirements-rewrite.txt
```

The environment pins NumPy, SciPy, and Matplotlib. No proprietary software,
external empirical dataset, or API key is required to solve these illustrative
experiments. Different platforms can produce small floating-point differences.

## 2. Check the published results without rerunning the solver

```sh
python scripts/reproduce_rewrite_results.py --check
```

This checks all eight saved admission reports, the initial BGP conditions,
the common parameters, and the hashes linking the reported data to the figures.
It also verifies the script revisions and the archived figures for the transition
from competition to monopoly. It uses stored results throughout.

### How to verify the six script revisions

The check reads the original hashes from [the migration manifest](PUBLICATION_MANIFEST.json),
[the simulation extensions](SIMULATION_EXTENSIONS.json) and
[the figure manifest](figures_rewrite/competitive_to_monopoly/competitive_to_monopoly_sigma_1_5_levels_manifest.json).
[REPLICATION_UPDATES.json](REPLICATION_UPDATES.json) records the previous
and current SHA-256 digest of each revised script, with its date and Git commit.

* [September 30, 2026](https://github.com/oliverpardo1979/ai-growth-and-labor/commit/bbdab9ae5cbcf351eb359fd7b884568dd56447a0).
  `report_competitive_to_monopoly.py` now uses `Path.as_posix()` to write
  relative paths for PNG files, individual PDFs and the combined PDF.
  This keeps the path separator consistent across operating systems.
* [December 2, 2026](https://github.com/oliverpardo1979/ai-growth-and-labor/commit/df88a0c890e8dc54a1e7f111d1245c971e08edbb).
  Five scripts changed only in their line endings (CRLF to LF).
  They are `audit_rewrite_equilibria.py`, `audit_rewrite_hamiltonian_support.py`,
  `plot_rewrite_equilibria.py`, `simulate_rewrite_finite_frontier.py` and
  `solve_positive_ai_bvp.py`. The equations, solver settings and numerical
  tolerances are unchanged.

For each revision, `--check` first matches the previous digest against
the historical record. For `simulate_rewrite_finite_frontier.py`, this
includes the earlier simulation extension. It then checks the exact bytes
of the current script against the new digest. All other scripts, data and
figures covered by these tests retain their original checks. The checks work
with a downloaded copy of the repository and require no Git history.

### Running the full test suite from a fresh download

The full suite also checks the equations, analytical Jacobians, limiting
regimes, selected boundary-value solutions and the digital edition.
A fresh download omits `docs/generated/`. Build the reader for its
integration tests and export the stored simulation paths for the data
check. The quick `--check` command above works without these build steps.

With the simulation dependencies from Section 1 and Tectonic installed,
run these commands from the repository root. Compile the paper first
and retain its intermediate files for the supplement.

```sh
python -m pip install -r requirements-web.txt
tectonic --keep-intermediates main_rewrite.tex
tectonic --keep-intermediates online_appendix.tex
python scripts/build_web_manuscript.py --build-dir .
python scripts/build_web_data.py
python -m unittest discover -s tests -v
```

The [digital edition guide](WEB_EDITION.md#local-build-and-checks) gives
the equivalent LaTeX build with `latexmk`. A complete run reports
`OK` with no skips.

### Reproducing the sensitivity figures and first-decade table

To regenerate the two analytical sensitivity figures, the table of first-decade
growth rates and changes in the labor share, and the supporting results in `numerical_rewrite/growth_sensitivity/`,
run the following from the repository root.

```sh
python scripts/report_rewrite_growth_sensitivity.py
python -m unittest discover -s tests -p "test_growth_sensitivity.py"
```

The first-decade table in [Section R2 of the supplementary material](replication/experiments.pdf#page=7) uses the log change between the stored observations
at years 0 and 10, divided by ten. For each series measured per unit of
effective labor, the script adds the growth rate of labor efficiency to recover
growth in output per worker and in the real wage. For each of the eight paths,
the change in labor’s share in percentage points is 100 times the difference
between the shares at years 10 and 0.

<a id="ces-normalization-for-figure-9"></a>

### CES normalization

Panel B of [Figure R12 in Section R6.2 of the supplementary material](replication/experiments.pdf#page=27)
compares two ways of varying the
elasticity of substitution between labor and AI. Both use the upper bound
on AI efficiency in Table 2, $\overline B=1360.992139\ldots$. Panel A varies
the AI weight in the original specification at $\sigma=1.50$.

**Reference allocation.** In [the sensitivity script](scripts/report_rewrite_growth_sensitivity.py),
`ces_reference` reads the competitive allocation just before the monopoly
grant from `sigma_1_50` in [the stored reference data](numerical_rewrite/competitive_to_monopoly_chi_7_5/competitive_reference.json).
The same allocation applies at both research productivities. Let $H=AL$
denote effective labor and $X$ AI services. A star denotes the reference
value. Since $Y=K^\alpha Z^{1-\alpha}$, the composite and the share of
AI services in spending on the two inputs are

$$
Z_*=\left(\frac{Y_*}{K_*^\alpha}\right)^{1/(1-\alpha)},
\qquad
s_*=\frac{p_{X*}X_*}{w_*L_*+p_{X*}X_*}
    =\frac{p_{X*}X_*}{(1-\alpha)Y_*}.
$$

The data give $H_*=1$, $X_*\simeq2.31394$, $Z_*\simeq1.09996$ and
$s_*\simeq0.12813$. The calculations use the unrounded values.

**Common starting point.** Following [Klump, McAdam and Willman (2012)](https://doi.org/10.1111/j.1467-6419.2012.00730.x),
set $\nu=(\sigma-1)/\sigma$ for each $\sigma>1$ and use

$$
Z_\sigma(H,X)=Z_*\left[
(1-s_*)\left(\frac{H}{H_*}\right)^\nu+
s_*\left(\frac{X}{X_*}\right)^\nu
\right]^{1/\nu}.
$$

At the reference inputs, $Z_\sigma(H_*,X_*)=Z_*$ for every $\sigma>1$.
Differentiating at that point gives

$$
\frac{\partial Z_\sigma}{\partial H}(H_*,X_*)=(1-s_*)\frac{Z_*}{H_*},
\qquad
\frac{\partial Z_\sigma}{\partial X}(H_*,X_*)=s_*\frac{Z_*}{X_*}.
$$

With the same capital stock, these equalities preserve output and all
three marginal products. The initial competitive allocation and factor
prices therefore remain the same. The elasticity governs how the input
ratio responds to a change in relative prices. At $\sigma=1.50$ the two
production functions coincide for every input pair.

**Long-run calculation.** Divide the composite by $X$ and let $X/H$
tend to infinity. The coefficient that enters equation (34) is

$$
b_\sigma=\lim_{X/H\to\infty}\frac{Z}{X}
=\begin{cases}
\omega_X^{1/\nu} & \text{original CES, }\omega_X=0.10,\\
(Z_*/X_*)\,s_*^{1/\nu} & \text{normalized CES}.
\end{cases}
$$

The function `limit` substitutes this coefficient into the limiting net
return under monopoly,

$$
\mathcal R(\overline B)=
\alpha\left[(1-\alpha)^2\overline B\,b_\sigma\right]^{(1-\alpha)/\alpha}-\delta.
$$

For the regimes in Proposition 2, annual growth in output per worker is
$\gamma$ if $\mathcal R(\overline B)<\rho+\gamma$ and
$\mathcal R(\overline B)-\rho$ if $\mathcal R(\overline B)>\rho+\gamma$.
Figure R12 joins the branches by continuity at equality.

| Elasticity | Original CES | Normalized CES |
|---:|---:|---:|
| 1.48 | 1.00% | 1.00% |
| 1.50 | 3.13% | 3.13% |
| 1.52 | 8.39% | 7.73% |

The function `cutoffs` inverts the return formula. Growth lies strictly
between 1% and 10% for elasticities in approximately $(1.4899,1.5252)$
under the original CES and $(1.4887,1.5284)$ under the normalized CES.
The [analytical results](numerical_rewrite/growth_sensitivity/analytical_rates.json)
record the reference allocation and both pairs of cutoffs.

### Transitions and welfare in Section 5

The main experiment uses the task technology with a shift of 0.10 and four
economies with delayed adoption. [Section S3](https://oliverpardo1979.github.io/ai-growth-and-labor/#app:rewrite-grant-pairs)
reports the results for these economies alongside four with prior adoption.
The main welfare grid, indifference curves and horizon checks are in
[numerical_rewrite/welfare_initial_efficiency/](numerical_rewrite/welfare_initial_efficiency/).
The [welfare calculation](https://oliverpardo1979.github.io/ai-growth-and-labor/#app:rewrite-welfare-numerics)
describes the numerical checks for Figure 10. To reproduce the archived consumption example from its
stored consumption and interest rate series, run

```sh
python numerical_rewrite/welfare_initial_efficiency/plot_consumption_and_interest.py
```

### Constant-elasticity experiment and archived comparisons

The eight paths below belong to the archived [Experiment A](sections_rewrite/appendix_competitive_transition.tex)
with zero shift. Its source, data, and checks remain in the replication package.
The table and figure numbers below refer to the earlier constant-elasticity version of the paper. Run

```sh
python scripts/report_grant_transition.py
python scripts/report_grant_transition.py --check
```

The first command writes the archived Table 3, Figure 5, [Table S8](sections_rewrite/grant_recovery.tex),
and the impact and welfare tables.
The second command checks the stored paths and the generated tables.
Figure 5 uses four of the eight economies. The short dashes, dash-dot
line, long dashes, and solid line denote (sigma, chi) pairs (0.90, 1.5),
(1.10, 1.5), (1.10, 7.5), and (1.50, 1.5), respectively.
Table 3 in `sections_rewrite/grant_levels_prices.tex` reports the relative
price of AI services, real wages, output per worker, and consumption per
person on impact, at year 10, and in the long run for all eight economies.
The first group gives monopoly prices divided by the corresponding competitive
prices. The other three groups report percentage differences from continued
competition.
Use `--archived-figures` to reproduce the two plots in the previous version.

The left column covers years 0–10 and the right column years 10–500.
Panels B, D, G, and H have logarithmic vertical axes. Panels E
and F display each path on two scales. The left axis gives the instantaneous
net real interest rate. Subtracting the discount rate from the left axis
gives annual consumption growth per person on the right axis. The script
checks this identity at every date against the stored growth of consumption
per unit of effective labor plus labor productivity growth. Panels G and H
divide each path's `ai_service_price` by the constant price in
`competitive_reference.json`. The dotted line at one marks price parity.
Table 3 uses the analytical monopoly price limit in `comparison_summary.json`
with the same denominator. The simulated path can still be converging at year 500.
First-decade growth starts immediately after the initial drop in
levels. Adding ten times the log of the ratio of the post-grant to pre-grant
levels to the annual percentage growth rate includes the initial drop.

The script checks both CSV hashes, uses `competitive_reference.json` for
the competitive balanced path and verifies investment at every date both
as `1 - C/Y - U/Y - M/Y` and as
`(growth of K/(AL) + n + gamma + delta) * K/Y`. The impact decomposition
uses a common denominator, pre-grant output. The Euler-equation ten-year
yield is checked against the average of instantaneous rates. The first
crossing of each contemporaneous competitive level is checked against
`comparison_summary.json`. Table 3 compares consumption per person with its
competitive counterpart at 0+ and year 10. For equal limiting growth rates,
the terminal log ratio of the full welfare solution gives the limiting gap,
checked against the previous refinement. A positive long-run growth advantage
implies an unbounded consumption ratio. When growth rates coincide, the script
recovers long-run output per unit of effective labor from consumption and the
limiting expenditure shares using `C/Y = 1 - I/Y - U/Y - M/Y`. The labor share
then gives the real wage per unit of labor productivity. In the two economies
with higher long-run growth under monopoly, the three level ratios diverge.
The script also checks the initial AI efficiency threshold and the welfare
bound under complementarity at sigma=0.90 (Section S1.3 of the online appendix and Section R5 of the supplementary material).

Run `python scripts/report_section5_comparisons.py` for the two original
RSI figures in [Section R2 of the supplementary material](replication/experiments.pdf#page=7) and the archived consumption comparison
from Section 5.3. The R2 paths start at a monopoly balanced growth path. Their
initial stocks come from `pre_rsi_reference.json`, so output and the
price of AI services are continuous at the introduction of RSI.

The third figure shows the percentage difference in consumption per person between
monopoly and continued competition at elasticity 1.10 in Experiment A.
The script checks the ratios against the final splines used in the welfare calculation. The dotted
line in the long panel uses the terminal log ratio from the verified welfare
results, well beyond year 500. The figure windows do not truncate utility.

## 3. Solve the model again

```sh
python scripts/reproduce_rewrite_results.py --solve
```

This invokes the original solver for both research productivities and all four
elasticities. It recomputes or resumes BVP checkpoints, extends each horizon,
checks optimality and transversality diagnostics, and exports only complete
admitted comparisons. Full recomputation is substantially slower than checking
the committed outputs; duration depends on the machine and scenario.

For one case:

```sh
python scripts/simulate_rewrite_illustrative_rsi.py --chi 7.5 --sigma 1.0
```

For one complete comparison:

```sh
python scripts/simulate_rewrite_illustrative_rsi.py --chi 1.5
```

`--solve-only` prepares trajectories without final export. Once the four
checkpoint sets exist, `--chi 1.5 --finish` repeats the admission checks and
exports that comparison. Checkpoints are generated under `tmp/`, not shipped
in this repository. A fresh clone therefore starts without cached solutions.
Use a separate fresh clone if you want to recompute without replacing any
previous local outputs.

The solver does not mechanically continue from zero AI weight or zero research
productivity. It starts near each analytical long-run regime and moves the
initial stocks to the prescribed pre-RSI BGP. The jump variables are solved,
not fixed at their pre-event levels. See
[Section R3.1 of the supplementary material](replication/experiments.pdf#page=17).

## 4. Data, audits, and figures

Each `numerical_rewrite/rsi_chi_*/` folder contains:

- `scenario.json` and `pre_rsi_reference.json`: parameters and initial stocks;
- `equilibrium_paths.csv`: plotted trajectories;
- `*_audit.json` and `*_support_*.json`: equation, refinement, and optimality checks;
- `activation_audit.json`: pre-RSI BGP and continuity checks;
- `annual_moments.json`: research expenditure outcomes and quadrature checks;
- `summary.json`, `paths_manifest.json`, and `figure_manifest.json`: summaries,
  plotting conventions, and data hashes.

Only research productivity differs between the two comparisons. The four
elasticities share the remaining parameters and AI efficiency at activation;
each inherits its own pre-RSI capital stock. Neither productivity is fitted to
a price-decline or expenditure target.

The original generation routines also create numerical digests and an accuracy
table. The manually edited discussion in the two simulation subsections is
separate from those digests. Reproduction does not rewrite that discussion.
Numerical admission is not an interval-arithmetic proof of existence.

### Numerical implementation and tolerances

These implementation details complement the numerical solution and checks in
[Sections R3.1 and R3.2 of the supplementary material](replication/experiments.pdf#page=17).
[Section S4.2](https://oliverpardo1979.github.io/ai-growth-and-labor/#app:rewrite-welfare-numerics) explains how the CEV is computed.

For each RSI-activation configuration, the solver starts near the analytical
limiting point and moves the initial stocks to the prescribed values in 32
continuation stages. These stages are numerical problems, not dates on the
economic trajectory. At unit elasticity the static block uses its exact
Cobb-Douglas limit. Near one, `log1p` and `expm1` reduce cancellation errors.
Under complementarity, marginal revenue is evaluated directly and the static
root is polished when necessary near zero marginal revenue; the first-order
condition is unchanged.

Each computational horizon is extended twice by 500 years. The collocation
tolerances are `2e-6`, `1e-8`, and `1e-9`, with initial meshes of 221, 401,
and 601 points that adapt as needed; the final boundary tolerance is `1e-11`.
Final mesh sizes are retained in each admission report's `audit.nodes` field.
The displayed window is inside the solved horizon, without extrapolation.
Figure windows select dates from the stored paths; they do not alter the
economy or the solution horizon.

The independent checks reconstruct the original equations with five-point
differences at 1,001 dates, using steps of 0.003 and 0.001 years. An additional
801-date check over the first ten years uses steps of 0.0003 and 0.0001 years.
Acceptance requires dynamic residuals below `1e-6`, first-order residuals
below `1e-9`, final-horizon changes below `2e-5` in detrended logarithmic
coordinates, and terminal-coordinate gaps below `1e-4`.

The saved audits include additional checks in the original
logarithmic-efficiency coordinate `R_B = -Bbar * log(1 - B/Bbar)`.
When the concavity diagnostic fails, the Hamiltonian-support checks use grids with
81 dates and 101 alternative states, then 321 dates and 241 alternative
states, supplemented by dense first-decade checks when needed. At each date,
the test holds capital, effective labor, and the transformed shadow price
fixed while varying counterfactual AI efficiency. Counterfactual-state
minimization and the analytical continuation bound implemented in
`scripts/audit_rewrite_equilibria.py` supplement these grids.
These diagnostics and the recorded admission procedure are retained for
reproducibility. For the constant-elasticity cases with positive sales,
the sufficient condition in Lemma S2 follows from
`eta * (1 - B0/Bbar) <= min(alpha, 1/sigma)`, as explained in R3
of the supplementary material. With delayed adoption and a positive shift,
this scalar test does not establish global optimality. For the four
baseline paths use Lemma S3 and the calculation in R4. The sensitivity
and welfare grids have separate numerical checks.
The asymptotic decay rate of both transversality expressions is `n - rho < 0`.

The activation audit checks the pre-event Euler, resource, and monopoly
conditions, continuity of production quantities and prices, and the jumps
in consumption and research. On the pre-event BGP, capital, output,
consumption, inference compute, and AI services grow at `n + gamma`, wages
grow at `gamma`, and efficiency, prices, the interest rate, and income shares
are constant. The inequality `rho > n` ensures finite pre-event developer
value and decay of the household transversality expression. Checkpoint and
CSV hashes link the audit reports to the plotted data. A comparison is
exported only after all four elasticities pass its equilibrium and
activation-continuity checks.

### Annual research-expenditure outcomes

The stored first-year research expenditure ratio is
`integral_0^1 M(t) dt / integral_0^1 Y(t) dt`, not the impact ratio `M(0)/Y(0)`.
Gauss-Legendre quadrature with 64 and 128 nodes must agree within `1e-8`
in logs, and the annual ratio must change by less than `2e-5` in logs across
horizon extensions. These checks are recorded in `annual_moments.json`.
Research shares and price declines are outputs, not calibration targets.

### Welfare comparison

The welfare report covers the competition-to-monopoly experiment
at sigma in {0.9, 1.0, 1.1, 1.5} and the growth-reversal experiment at
sigma=1.5, each with two research productivities (ten cases in total).
These highlighted comparisons reuse the original parameters, initial states, and
simulation files. To reproduce
the consumption-equivalent gains and their numerical checks:

```sh
python scripts/report_rewrite_welfare.py --check
python -m unittest discover -s tests -p 'test_welfare_comparison.py'
```

The scalar consumption splines for the base, refined, and extended solutions
are committed in `numerical_rewrite/welfare_comparison/`, so a fresh clone
does not need local BVP checkpoints for this calculation. The script verifies
the source hashes against the original admitted paths, checks agreement with
the plotted CSV, and compares quadrature orders, a separate adaptive integral,
solver refinements, and alternative tail cutoffs. Welfare uses household
discounting `rho-n`, not market-interest discounting. The analytical tail is
applied after each full solved horizon, not after the plotted 50-year window.

To re-extract these scalar splines after independently reproducing the
original competitive-to-monopoly checkpoints, run
`python scripts/report_rewrite_welfare.py --export-checkpoints`.
This only post-processes the solutions and never invokes a solver.
For the growth-reversal extracts, run
`python scripts/report_rewrite_reversal_welfare.py --export-checkpoints`.
This reads the original monopoly checkpoints, reproduces the existing
competitive reference at its unchanged 1,200/1,800-year settings, and
extends only that reference to the full monopoly horizon for welfare
integration. It does not replace the original plotted data or audits.
Run `python scripts/report_rewrite_welfare.py` afterward to refresh the
joint welfare report and table. For growth reversal, the competitive reference is a transition,
not an imposed exact balanced-growth path. The initial technology,
population and capital remain in their original inherited units.
In the baseline experiment, each elasticity uses its own original competitive
BGP capital stock. Welfare comparisons hold that state fixed across market
structures and research productivities, not across elasticities. Both market
structures have limiting consumption growth gamma at sigma=0.9, 1.0 and 1.1.
Those cases use zero limiting growth difference in the tail, rather than
the AI-dominated growth formula. No new equilibrium is solved for this extension.
`welfare_results.json` records the results and checks, and
`sections_rewrite/welfare_table.tex` preserves the joint table for replication.
The archived constant-elasticity welfare figure (formerly Figure 6) includes the eight baseline consumption-equivalent variations (CEVs)
from `welfare_results.json`. The source of the former Table 4, `sections_rewrite/grant_consumption_welfare.tex`,
is regenerated for comparison with the eight matching cells in the archived figure.
[Section S5](https://oliverpardo1979.github.io/ai-growth-and-labor/#subsec:rewrite-monopoly-growth-reversal) illustrates the growth reversal. [Section R1](replication/experiments.pdf#page=2) gives the full comparison.

The archived heatmap extends Experiment A to the approved grid
sigma={0.9,1.0,1.1,1.2,1.3,1.4,1.5} and chi={1.5,3.0,4.5,6.0,7.5}.
The eight original cases are reused without changing their data or audits.
The 27 additional cases are stored separately in `numerical_rewrite/welfare_grid/`.
To reproduce the welfare calculations and the figure from the committed outputs:

```sh
python scripts/simulate_welfare_grid.py --check
python scripts/report_welfare_grid.py
python scripts/report_welfare_grid.py --check
python scripts/report_welfare_grid.py --audit
python -m unittest discover -s tests -p 'test_welfare_grid.py'
```

The reporting commands do not call a solver. To solve new cells after preparing
the original competition-to-monopoly checkpoints, run
`python scripts/simulate_welfare_grid.py --solve --workers 2`.
The driver reuses completed, audited grid cells and saves new checkpoints only
under `tmp/rewrite_bvp_welfare_grid/`. Each new solution undergoes the original
equation, first-order, feasibility, developer-optimality, terminal and
two horizon-refinement checks, including dense tests in years 0--10.
Welfare is integrated from its original consumption spline at all three
solution stages, with the same independent integration and tail checks as
the highlighted experiments. An unresolved cell is not replaced by an
interpolated welfare value. The dashed zero contour is an approximation
between computed grid points, not an additional solved parameter combination.
`grid_results.json` records individual cases and the chi-by-sigma matrix.
`heatmap_cells.csv` and the figure manifest record every displayed percentage.

### Additional institutional experiments

The additional competitive-to-monopoly experiment in the paper is documented in
[`COMPETITIVE_TRANSITION.md`](COMPETITIVE_TRANSITION.md). It uses the same two
research productivities and four elasticities, but starts on a competitive
BGP and introduces exclusive AI rights. Its outputs do not replace the
published RSI-activation simulations. Run
`python scripts/report_competitive_to_monopoly.py` to regenerate its figures
from stored data, including the intermediate 10--100-year level panels.

The growth-reversal experiment is documented separately in
[`MONOPOLY_GROWTH_REVERSAL.md`](MONOPOLY_GROWTH_REVERSAL.md). It starts with
efficiency above the competitive threshold but an upper bound below the
monopoly threshold. It advances a competitive prehistory until output,
wage growth, and interest are within 0.1 percentage point of their limits,
inherits all stocks from that date, and compares both research productivities.
Run `python scripts/simulate_monopoly_growth_reversal_burnin.py --report` to solve that
reference and regenerate the new figures from the saved monopoly paths.
The preceding version remains reproducible in the folders without `_burnin`.

## 5. Compile the paper and online appendix

Select **main_rewrite.tex** as the main document in Overleaf. Locally, either:

```sh
latexmk -pdf main_rewrite.tex
latexmk -pdf online_appendix.tex
```

or, with Tectonic installed and an existing output directory:

```sh
tectonic --keep-logs --keep-intermediates --outdir output/pdf main_rewrite.tex
tectonic --keep-logs --keep-intermediates --outdir output/pdf online_appendix.tex
```

Compile the main paper first and retain `main_rewrite.aux`: the online appendix
imports its equation, section, and table numbers with links to the public paper.
The appendix reuses the saved figures; it does not recompute simulations.
In Overleaf, compile `main_rewrite.tex` before selecting `online_appendix.tex`
as the main document to build the separate supplement.

The GitHub workflow compiles both documents and publishes the main PDF and
[online appendix](https://oliverpardo1979.github.io/ai-growth-and-labor/paper/online-appendix.pdf)
together. It does not rerun the simulations or rebuild the digital reader.
