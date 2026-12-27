"""Synchronize PDF page destinations with the compiled online appendix.

Run from the project directory after compiling both documents. Use --write
to apply a pagination change, then recompile the article and appendix.
The HTML reader always uses the label, never the printed page number.
"""
import argparse
import re
from pathlib import Path

from build_web_manuscript import read_aux, flatten, APPENDIX_LINK


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', type=Path, default=Path('.'))
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    labels, _ = read_aux(args.build_dir / 'online_appendix.aux', require_citations=False)
    sources = []
    active = flatten(root / 'main_rewrite.tex', root, sources)
    changes = {}
    for key, page, _ in APPENDIX_LINK.findall(active):
        actual = labels[key]['page']
        if not actual.isdecimal():
            raise ValueError(f'Non-numeric PDF page for {key}')
        if page != actual:
            changes[key, page] = actual
    print(f'{len(APPENDIX_LINK.findall(active))} appendix links. {len(changes)} outdated destinations.')
    if changes and not args.write:
        raise SystemExit('Run again with --write and rebuild both PDFs.')
    for path in sources:
        old = path.read_bytes().decode('utf-8')
        new = old
        for (key, page), actual in changes.items():
            target = r'\AppendixLink{' + key + '}{'
            new = new.replace(target + page + '}', target + actual + '}')
        if old != new:
            path.write_bytes(new.encode('utf-8'))
            print(path.relative_to(root))


if __name__ == '__main__':
    main()
