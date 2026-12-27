"""Run the analytic, shooting and value checks for all four paths."""
import sys
import bounds as b
import gap
for case in (sys.argv[1:] or b.cases):
    b.pr('Checking',case,'Arb bits',b.ctx.prec,'refinement',b.refinement)
    b.params(case)
    b.init_hint()
    b.proof_static()
    data=b.env()
    for j,v in [('bracket',b.rng(b.v0l,b.v0r)),('lo',b.v0l),('hi',b.v0r)]:
        assert b.shoot(data,v,j), (case,j)
    b.pr('PASS exact response',case)
    gap.run(case)
    b.pr('PASS value check',case)
