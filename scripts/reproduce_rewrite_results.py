"""Check stored results, or explicitly recompute both published comparisons."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def expected_hashes(group, historical):
    """Apply documented script revisions to a copy of the recorded hashes."""
    revisions = json.loads((ROOT / 'REPLICATION_UPDATES.json').read_text(encoding='utf-8'))
    expected = historical.copy()
    seen = set()
    for update in revisions[group]['files']:
        path = update['path']
        if path in seen or path not in historical:
            raise ValueError(f'Duplicate or unrecorded revision for {path}')
        if not path.startswith('scripts/') or not path.endswith('.py'):
            raise ValueError(f'Only Python scripts can have revised hashes: {path}')
        if update['previous_sha256'] != historical[path]:
            raise ValueError(f'Previous hash does not match the historical record for {path}')
        seen.add(path)
        expected[path] = update['current_sha256']
    return expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true', help='check saved evidence (default)')
    mode.add_argument('--solve', action='store_true', help='recompute all eight paths and audits')
    args = parser.parse_args()
    if args.solve:
        subprocess.run([sys.executable, 'scripts/simulate_rewrite_illustrative_rsi.py'],
                       cwd=ROOT, check=True)
    tests = [sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-v']
    subprocess.run([*tests, '-p', 'test_publication_results.py'], cwd=ROOT, check=True)
    if not args.solve:
        subprocess.run([*tests, '-p', 'test_competitive_main_comparison.py',
                        '-k', 'test_figure_provenance_and_appendix_preservation'],
                       cwd=ROOT, check=True)


if __name__ == '__main__':
    main()
