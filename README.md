# The Upside of Being Replaceable: AI, Market Structure, and Growth

**Oliver Pardo** · Departamento de Administración, Pontificia Universidad Javeriana

Working paper and replication files. The model studies growth, wages, capital
returns, and AI-industry income when a monopolistic AI developer invests in
recursive self-improvement.

- [Read the paper](https://oliverpardo1979.github.io/ai-growth-and-labor/paper/the-future-of-growth-and-human-labor-under-recursive-ai-self-improvement.pdf)
- [Online appendix with proofs, numerical methods and supplementary simulations](https://oliverpardo1979.github.io/ai-growth-and-labor/#additional-results) · [PDF download](https://oliverpardo1979.github.io/ai-growth-and-labor/paper/online-appendix.pdf)
- [Digital edition and simulation explorer](https://oliverpardo1979.github.io/ai-growth-and-labor/)
- [Replication guide](REPLICATION.md) · [Section 5](replication/README.md) · [Figure 10](replication/immobile_labor/README.md) · [Proposition 11](REPLICATION.md#section-64)
- [Manuscript source](main_rewrite.tex)
- [Web-edition build and update guide](WEB_EDITION.md)

## Start here

This package accompanies the December 31, 2026 revision. Tables and figures without a prefix appear in the paper. An S prefix refers to the online appendix and an R prefix to the supplementary material.

For the [Section 5 replication package](replication/README.md), use Python 3.12.

```
python -m pip install -r requirements-rewrite.txt
python replication/replicate.py --figures
```

Add `--solve` to recompute the eight transitions and the sensitivity grid.
Use `--welfare` to solve the 1,450 welfare cases. To verify the separate
[constant-elasticity experiments](replication/experiments.pdf) and the archived grant experiment, run `python scripts/reproduce_rewrite_results.py --check`.
See the [replication guide](REPLICATION.md) for those experiments.

Section 5 compares research productivities **7.5** and **1.5** and limiting
elasticities **0.90** and **1.50**. The [online appendix](https://oliverpardo1979.github.io/ai-growth-and-labor/#app:rewrite-grant-pairs)
adds four economies with prior AI adoption. [Section S4](https://oliverpardo1979.github.io/ai-growth-and-labor/#app:rewrite-numerical-details)
describes the numerical method, welfare calculation and sensitivity analysis. [Supplementary material](replication/experiments.pdf) includes the research optimality checks for Section 5.2, the welfare bound and further sensitivity exercises. The eight paths in the
[interactive explorer](https://oliverpardo1979.github.io/ai-growth-and-labor/#explore) illustrate the
[introduction of RSI under an existing monopoly](replication/experiments.pdf#page=7).

## Files

| Location | Contents |
| --- | --- |
| `main_rewrite.tex`, `online_appendix.tex`, `sections_rewrite/`, `references.bib` | Paper, online appendix and bibliography |
| `replication/` | Current simulations, archived inputs, Figure 10, research checks and supplementary material |
| `scripts/` | Solver, numerical checks, and figure generation |
| `numerical_rewrite/rsi_chi_7_5/` | Higher-productivity scenario, paths, and audits |
| `numerical_rewrite/rsi_chi_1_5/` | Lower-productivity scenario, paths, and audits |
| `figures_rewrite/` | Figures included in the paper |
| `tests/` | Replication and solver regression checks |

Some internal solver filenames retain historical names. They are dependencies
of the current algorithm, not additional papers. Their numerical equations,
tolerances, and initial conditions were not changed for this publication copy.

This repository excludes unfinished companion manuscripts and unused simulation
outputs. The original development repository remains unchanged; see
[migration and synchronization notes](MIGRATION.md). `PUBLICATION_MANIFEST.json`
records the source commit and initial copied-file hashes.

## Cite and contact

Oliver Pardo (2026), *The Upside of Being Replaceable: AI, Market Structure,
and Growth*, working paper. Contact: pardoo@javeriana.edu.co.

Please cite the paper and identify the repository commit used when reporting a
replication. No additional license is granted by this migration.
