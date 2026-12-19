"""Analytical sensitivity report stays tied to the saved design."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    'growth_sensitivity', ROOT / 'scripts/report_rewrite_growth_sensitivity.py')
reporter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reporter)


class GrowthSensitivityTests(unittest.TestCase):
    def test_rates_and_generated_table(self):
        report = reporter.build()
        saved = ROOT / 'numerical_rewrite/growth_sensitivity/analytical_rates.json'
        self.assertEqual(json.loads(saved.read_text(encoding='utf-8'))['first_decade'],
                         report['first_decade'])
        rows = report['rows']
        self.assertEqual(len(rows), 5)
        self.assertEqual(sum(len(row['cells']) for row in rows), 20)
        self.assertTrue(all(cell['growth'] == 0.01 for cell in rows[0]['cells']))
        self.assertAlmostEqual(rows[1]['cells'][1]['growth'], 0.03134997581384653)
        self.assertAlmostEqual(rows[3]['cells'][1]['growth'], 0.48651069826735055)
        self.assertAlmostEqual(rows[4]['cells'][1]['growth'], 12.921960145693298)
        for row in rows:
            rates = [cell['growth'] for cell in row['cells']]
            self.assertEqual(rates, sorted(rates))
        self.assertEqual((ROOT / 'sections_rewrite/first_decade_growth.tex').read_text(
            encoding='utf-8'), reporter.render(report))

    def test_elasticities_around_the_benchmark_in_section_5_2(self):
        report = reporter.build()
        p, bound = report["parameters"], report["bounds"][1]
        for sigma, threshold, rate, regime in (
            (1.48, 1499, 1.00, "labor-bottleneck"),
            (1.50, 1237, 3.13, "AI-dominated"),
            (1.52, 1036, 8.39, "AI-dominated"),
        ):
            with self.subTest(sigma=sigma):
                result = reporter.limit(p, sigma, bound)
                self.assertEqual(round(result["threshold"]), threshold)
                self.assertEqual(round(100 * result["growth"], 2), rate)
                self.assertEqual(result["regime"], regime)

    def test_decade_averages_and_limits(self):
        cases = reporter.build()['first_decade']
        self.assertEqual([(v['sigma'], v['chi']) for v in cases],
                         [(s, c) for s in (0.9, 1., 1.1, 1.5) for c in (1.5, 7.5)])
        self.assertEqual([round(v['output_decade'] * 100, 2) for v in cases],
                         [1.11, 1.40, 1.29, 2.14, 1.34, 2.36, 1.61, 4.42])
        self.assertEqual([round(v['wage_decade'] * 100, 2) for v in cases],
                         [1.13, 1.46, 1.29, 2.14, 1.29, 2.19, 1.32, 2.88])
        self.assertEqual([round(v['labor_share_change_pp'], 2) for v in cases],
                         [0.10, 0.34, 0., 0., -0.27, -1., -1.72, -8.85])
        for case in cases:
            start, end = case['ai_share']
            self.assertAlmostEqual(case['labor_share_change_pp'], 100 * (start - end))
            if case['sigma'] <= 1.1:
                self.assertEqual((case['output_limit'], case['wage_limit']), (0.01, 0.01))
        for case in cases[2:4]:
            self.assertAlmostEqual(case['output_decade'], case['wage_decade'])
        self.assertGreater(cases[5]['output_decade'], cases[6]['output_decade'])
        self.assertLess(cases[5]['output_limit'], cases[6]['output_limit'])
        self.assertAlmostEqual(cases[-1]['wage_limit'], 0.02423331720923099)

    def test_normalization_and_inverted_growth_rates(self):
        report = reporter.build()
        p, b, ref = report['parameters'], report['bounds'][1], report['reference']
        self.assertAlmostEqual(reporter.limit(p, 1.5, b)['growth'],
                               reporter.limit(p, 1.5, b, reference=ref)['growth'])
        for sigma, original, normalized in ((1.48, 1.00, 1.00), (1.50, 3.13, 3.13),
                                             (1.52, 8.39, 7.73)):
            with self.subTest(sigma=sigma):
                for anchor, rate in ((None, original), (ref, normalized)):
                    cell = reporter.limit(p, sigma, b, reference=anchor)
                    self.assertEqual(round(100 * cell['growth'], 2), rate)
        for cut in report['cutoffs']:
            for k, anchor in [('sigma', None), ('normalized_sigma', ref)]:
                rate = reporter.limit(p, cut[k], b, reference=anchor)
                self.assertAlmostEqual(rate['growth'], cut['target'])
                if cut['target'] == p['labor_productivity_growth']:
                    self.assertAlmostEqual(rate['threshold'], b)
            weight = reporter.limit(p, 1.5, b, weight=cut['weight_at_sigma_1_5'])
            self.assertAlmostEqual(weight['growth'], cut['target'])
        saved = ROOT / 'numerical_rewrite/growth_sensitivity/analytical_rates.json'
        self.assertEqual(json.loads(saved.read_text(encoding='utf-8'))['reference'], ref)
        self.assertAlmostEqual(ref['X'], 2.313943373292817)
        self.assertAlmostEqual(ref['Z'], 1.0999574943068158)
        self.assertAlmostEqual(ref['s'], 0.12813239421692388)
        self.assertAlmostEqual(report['cutoffs'][0]['normalized_sigma'], 1.4886662131537538)
        self.assertAlmostEqual(report['cutoffs'][1]['normalized_sigma'], 1.5283944515497239)


if __name__ == '__main__':
    unittest.main()
