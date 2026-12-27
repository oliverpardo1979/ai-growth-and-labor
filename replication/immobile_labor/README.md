# Wage growth during adoption (Section 6.3 and S2.3)

The two activities produce perfect substitutes. Each employs half the workers throughout the transition. The developer charges a common price and chooses sales and research. Research productivity is 7.5 and the upper bound on AI efficiency is 1.1 times the growth threshold at 1.50. The code uses the unrounded bound (about 1361).

## Run

From the repository root, use Python 3.12 in a virtual environment. The verification uses python-flint 0.9.0 (Arb at 96-bit working precision).

```sh
python -m pip install -r requirements-rewrite.txt python-flint==0.9.0
python replication/immobile_labor/figure.py
python replication/immobile_labor/certificate.py
```

Keep Python assertions enabled. The second command solves the numerical general equilibrium again, using the collocation starting values in `inicio75_50.npz`. It checks two horizons, the static profit comparison, the competitive benchmarks and the published enclosure inputs. It writes the plot, annual observations and reconstructed inputs to `replication/output/immobile_labor/`. The third command verifies the developer's best response to the input paths. It reads only `environment.csv`. It can be run independently of the numerical equilibrium solver. To check another input file with the same structure, put the file alongside a copy of `certificate.py`.

## What is certified

The continuous-time problem fixes the capital and interest rate paths taken as given by the developer. The certificate covers all nondecreasing, locally absolutely continuous transformed research paths starting from the same efficiency, including plans that cease research. It allows changes in the final efficiency level. The infinite horizon is not cut off at the end of the input file. The general equilibrium paths are numerical, as in Section 5. The certificate is not an existence or uniqueness proof for the coupled general equilibrium system. Nor does it assert that rounded collocation values are exact controls.

The three columns in `environment.csv` give years since the grant, log capital per unit of effective labor and the instantaneous net interest rate. On each interval take the ranges spanned by the two endpoints, enlarged by 0.00001 in log capital and 0.000005 in the rate. Use [0.053, 0.056] for the rate from 0.76 to 0.77, which contains the change in the set of active buyers. The input class includes the piecewise linear interpolants. Time steps in the input file are 0.01 through 2.2 years and 0.05 thereafter. Log capital is locally absolutely continuous, its growth rate has absolute value below 0.03 through 2.2 and is nonnegative thereafter.

After year 150 the rate ranges for the successive intervals ending at years 180, 200, 220, 250 and 300 are [0.090, 0.096], [0.087, 0.092], [0.084, 0.088], [0.080, 0.085] and [0.077, 0.081]. It stays in [0.070, 0.079] thereafter. Log capital growth lies in [0.018, 0.052] after year 150 and [0.018, 0.030] after year 300. These restrictions admit the analytical limiting rates. For a concrete input after year 150 use the piecewise linear interpolants of log capital and the rate at 150, 180, 200, 220, 250, 300 and 400 from the simulation. From year 400 extend log capital at its limiting growth rate and take the limiting interest rate. No results depend on selecting that particular continuation.

## Reproducing the proof

S2.3 applies Lemma S3 with a jump in sales. The constants check uses the two bounds on the early profit remainder, including the positive variation at the jump. With T = 2.2, m(T) = 30 and speeds between 0.48 and 0.55, the lower bound on Γ exceeds the early coefficient 0.228 by more than 0.0443. This margin is a sufficient condition, not an estimate of the simulation error.

- `static` parameterizes marginal revenue by the log of one plus sectoral AI intensity divided by the shift. On the upper branch it scales both quantities and their derivatives by exp(-ell). For ell at least 21 it covers the remaining range down to the limit using exp(-ell/3). `gridproof` verifies decreasing marginal revenue on each smooth branch and bounds the positive variation, including the discrete increase at the profit tie.
- `make_map` bounds the marginal operating return by a mean-value enclosure on each cell and a range tree. Candidate bin indices are only hints. The comparisons of the containing boundaries use interval arithmetic. The cell containing the tie includes both optima.
- `inputs` and `advance_m` bound the time weight on every interval and its invariant tail. The bounds on the discount rate refer to the net real rate, in annual units.
- `shoot` encloses the normalized costate and the power 0.8 of efficiency. The research speed is the fourth root of the positive part of the costate divided by five. The upper speed bound follows by dropping the nonnegative marginal profit. Together with monotonicity of efficiency it bounds the force throughout each step. Variation of constants encloses the next costate. The two scalar comparison solutions for transformed efficiency start at the lower and upper endpoints of the current enclosure. The switch requires no interpolation across the jump. The integration step is one tenth of the input interval before 2.2 and one fifth thereafter.
- The last pass encloses all initial speeds in [0.518, 0.5205] until year 14, including the speed that gives the globally optimal plan. The first crossing concerns wage growth. The second concerns wage gains measured relative to each group's own competitive path. Wages in levels touch without crossing. The figures report point estimates from the high-resolution solution. The interval brackets appear in S2.3.
