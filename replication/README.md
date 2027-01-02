# Replicating Section 5 and the additional economies in S3

The main experiment starts from a competitive balanced growth path. At time zero the developer receives monopoly rights. The counterfactual keeps competition in place. The task technology has a positive shift (ξ = 0.10). The [supplementary material](experiments.pdf) reports the constant-elasticity illustration in S5 and the eight paths in the interactive explorer. See the [replication guide](../REPLICATION.md) for the corresponding code.

For **the four economies in Section 5.2**, the [research optimality check](research_optimality/README.md) reproduces the continuous-time comparison in R4. It uses Lemma S3 and bounds the possible gain from changing the simulated spending path.

For **Figure 11 and Section 6.3**, use the [two-activity solver and continuous-time verification](immobile_labor/README.md). The interval check in S2.3 requires python-flint in addition to the dependencies for Section 5.

For **Proposition 11 in Section 6.4**, see the [analytical comparison of wage paths](../REPLICATION.md#section-64). The proposition does not introduce a new simulation.

## Run from the top-level folder

Use Python 3.12 in a clean virtual environment. On Windows, extract the archive to a short path.

```sh
python -m pip install -r requirements-rewrite.txt
python replication/replicate.py --figures
```

This command checks the input hashes, computes statistics from saved paths, verifies the two ways of calculating consumption-equivalent variation (CEV), and plots Figures 7–10 plus the archived consumption and interest rate example. Results go to `replication/output/`. Use `--output <directory>` to choose another location. Omit `--figures` for CSVs only. Published figures remain in `figures_rewrite/`. The replication plots reproduce the numerical series and may differ in typography and annotations.

## Recompute equilibria

```sh
python replication/replicate.py --solve
python replication/replicate.py --welfare
```

The first command solves the eight transitions and 70 sensitivity cases by collocation. The second solves all 1,450 welfare grid points and writes `welfare_1450.csv`. Each command compares newly computed results with the archived numerical targets. Either command can be run separately. The plotting option always reads the archived paths.

The solver uses saved paths or nearby solutions as initial guesses. Only `Model.bc` imposes boundary conditions. The code checks numerical agreement along these solutions. It cannot establish uniqueness or global optimality. Recomputing the welfare grid takes longer than generating the figures.

## Inputs and outputs

| Exhibit | Data and method |
| --- | --- |
| Tables 2–3 and S1–S2 | `tables_2_3_S1_S2.csv` reports initial conditions, adoption dates, relative prices at adoption and other horizons, level gaps and CEVs. A and B start without AI. C and D have prior adoption. The suffixes 1 and 2 denote χ = 1.5 and 7.5. |
| Table S3 and Figures 7–8 | `table_S3.csv` reports the first year, first decade and long run. `data/paths_*.npz` contains the time knots and polynomial coefficients of the eight saved solutions. |
| Tables 4–5 and S4 | `table_4.csv`, `table_5.csv` and `table_S4.csv` select the corresponding cases from `sensitivity_70.csv`. The 70 inputs in `data/sensitivity.csv` follow the order of `data/starts.npz`. Use `--solve` to recompute the transitions. |
| Table S5 (online appendix, p. 42) | `table_S5.csv` arranges the same 70 cases in the 14 published rows. Each pair of first-decade columns gives output and wage growth at the indicated χ. The last pair gives the long-run rates common to all five values of χ. |
| Figure 9 | `data/figure8.csv` contains 1,000 annual observations for each upper bound. The sensitivity solver checks the series against these observations. |
| Table R4 (supplementary material, p. 25) | `table_R4.csv` reproduces the six rows of `data/matches.csv`. The table reports three pairs of matched economies. The routine checks agreement of the two ten-year growth rates in each pair and exports the calibrated values. The columns `gY_largo` and `gw_largo` give long-run growth rates. The routine does not repeat the parameter search. |
| Figure 10 | `CEV.csv` contains the welfare grid. `indifference.csv` records the indifference curves and `horizon_check.csv` contains 126 horizon comparisons. The chart interpolates in the limiting elasticity and log initial efficiency. |
| Archived consumption example | `consumption_and_interest.csv` and the accompanying plotting script reproduce the 65-year example with initial efficiency 100. |

Figure 11 comes from `python replication/immobile_labor/figure.py`. It produces `output/immobile_labor/wage-transition.pdf` and `annual.csv`. The archived consumption plot is a separate exercise.

Figure 10 and the archived consumption example use [the welfare directory](../numerical_rewrite/welfare_initial_efficiency/). The solver is in `model.py`. `replicate.py` reconstructs paths, computes statistics and runs checks. `plots.py` produces the figures. The input manifest is `data/checksums.json`.

Years are measured from the grant. Growth rates are annual log changes in percent. The transition charts show instantaneous rates, while Figure 9 uses year-to-year changes. Level gaps are 100 times the monopoly-to-competition ratio minus 100. A missing price indicates zero sales. An infinite relative level indicates a divergent long-run ratio. A positive CEV favors monopoly. The two CEV calculations use consumption levels and the household Euler equation, respectively.
