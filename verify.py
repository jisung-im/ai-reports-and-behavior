"""Offline audit of the saved trial tables. No torch, network or model loading."""
import argparse
import csv
import hashlib
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / 'results'
JOBS = {
    'private': ('score_private.py', 'private_checks.py'),
    'ownership': ('score_ownership.py', 'ownership_checks.py'),
    'reporting': ('score_reporting.py', 'interpret_reporting.py', 'reporting_checks.py'),
}


def integrity():
    manifest = ROOT / 'SHA256SUMS'
    names = set()
    for line in manifest.read_text(encoding='utf-8').splitlines():
        digest, name = line.split('  ', 1)
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT) or '.local' in Path(name).parts or name in names:
            raise ValueError(f'Invalid or duplicate path {name}')
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f'Checksum mismatch for {name}')
        names.add(name)
    print(f'Checked {len(names)} file hashes.')


def rows(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.reader(stream, strict=True))


def compare(old, new):
    a, b = rows(old), rows(new)
    if not a or not a[0] or a[0] != b[0] or len(a) != len(b):
        raise ValueError(f'{old.name} has a different header or row count')
    for n, (original, scored) in enumerate(zip(a[1:], b[1:]), 2):
        if len(original) != len(a[0]) or len(scored) != len(a[0]):
            raise ValueError(f'{old.name} row {n} has the wrong length')
        for label, x, y in zip(a[0], original, scored):
            if x == y:
                continue
            try:
                if math.isclose(float(x), float(y), rel_tol=1e-9, abs_tol=1e-10):
                    continue
            except ValueError:
                pass
            raise ValueError(f'{old.name} row {n}, {label}: expected {x}, got {y}')


def rebuild_features(folder):
    """The original probe runner wrote this CSV while saving its decisions."""
    import numpy as np
    with (folder / 'features.csv').open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['seed', 'method', 'variant', 'n_pairs', 'accuracy', 'changed',
                         'agreement_with_original_rule', 'accuracy_when_rule_wrong'])
        for seed in range(11, 89, 11):
            with np.load(folder / f'equal-{seed}.npz') as pairs:
                code = pairs['code']
                valid = code[:, 0] != code[:, 1]
                own = (2 * pairs['route'][valid].astype(int)[:, None] - 1) * np.array([1, -1])
            with np.load(folder / f'probes-{seed}.npz') as probes:
                first = probes['original'][:, valid].astype(float)
                wrong = (first[2] * own) == -1
                for key in probes.files:
                    for i, method in enumerate(('utility', 'association', 'similarity')):
                        choice = probes[key][i, valid].astype(float)
                        credit = (1 + own * choice) / 2
                        writer.writerow([seed, method, key, valid.sum(), credit.mean(),
                                         (choice != first[i]).mean(), (choice == first[2]).mean(),
                                         credit[wrong].mean()])


def rescore(key):
    source = RESULTS / f'{key}-results'
    with tempfile.TemporaryDirectory(prefix='rescore-') as work:
        target = Path(work)
        for path in source.glob('*.npz'):
            shutil.copyfile(path, target / path.name)
        if key == 'ownership':
            rebuild_features(target)
        for name in JOBS[key]:
            cmd = [sys.executable, '-B', '-X', 'utf8', str(RESULTS / name), str(target)]
            env = dict(os.environ, PYTHONOPTIMIZE='0', PYTHONNOUSERSITE='1')
            run = subprocess.run(cmd, cwd=work, capture_output=True, env=env)
            if run.returncode:
                sys.stderr.buffer.write(run.stdout + run.stderr)
                raise RuntimeError(f'{name} failed')
            if name == 'reporting_checks.py':
                print(run.stdout.decode('utf-8').strip())
        expected = {p.name for p in source.glob('*.csv')}
        actual = {p.name for p in target.glob('*.csv')}
        if not expected or actual != expected:
            raise ValueError(f'Unexpected table inventory for {key}: {expected ^ actual}')
        for name in sorted(expected):
            compare(source / name, target / name)
        print(f'{key}: {len(expected)} tables match the saved decisions.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('check', nargs='?', choices=['all', 'hashes', *JOBS], default='all')
    args = parser.parse_args()
    integrity()
    if args.check == 'hashes':
        return
    for key in JOBS if args.check == 'all' else (args.check,):
        rescore(key)


if __name__ == '__main__':
    main()
