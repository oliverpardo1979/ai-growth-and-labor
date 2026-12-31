"""Check the exported tables against the current appendix and supplement."""
import csv
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def published_rows(source, label):
    text = (ROOT / 'sections_rewrite' / source).read_text(encoding='utf-8')
    text = '\n'.join(s for s in text.splitlines() if not s.lstrip().startswith('%'))
    body = text.split(r'\label{tab:rewrite-' + label + '}', 1)[1]
    body = body.split(r'\midrule', 1)[1].split(r'\bottomrule', 1)[0]
    return [[v.strip().replace(',', '') for v in line.split(r'\\', 1)[0].split('&')]
            for line in body.splitlines() if re.match(r'^\s*\d', line)]


class ReplicationExhibits(unittest.TestCase):
    def test_appendix_and_supplement(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, 'replication/replicate.py', '--output', tmp],
                           cwd=ROOT, check=True, capture_output=True, text=True)

            def exported(name):
                with (Path(tmp) / name).open(encoding='utf-8', newline='') as f:
                    return list(csv.DictReader(f))

            s5 = exported('table_S5.csv')
            r4 = exported('table_R4.csv')
            digits = [2, 0] + [2] * 12
            self.assertEqual(len(s5), 14)
            self.assertEqual(len(r4), 6)
            self.assertEqual([f'{float(k.split("_chi_")[1]):.2f}' for k in s5[0]
                              if k.startswith('gY_10_chi_')],
                             ['1.50', '3.16', '3.50', '4.42', '7.50'])
            self.assertEqual(
                [[f'{float(x):.{d}f}' for x, d in zip(row.values(), digits, strict=True)]
                 for row in s5],
                published_rows('appendix_ces_sensitivity.tex', 'growth-horizons'))
            keys = ('Bbar', 'chi', 'sigma_inf', 'gY_10', 'gw_10', 'gY_largo', 'gw_largo')
            self.assertEqual(
                [[f'{float(row[key]):.{d}f}' for key, d in zip(keys, [0, 5, 5, 3, 3, 2, 2])]
                 for row in r4],
                published_rows('supplement_additional_results.tex', 'matched-growth'))
