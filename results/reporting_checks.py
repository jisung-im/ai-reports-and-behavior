"""Break down the two-bit reader's matched decision changes at a check price of 0.20."""
import csv
import math
import numpy as np
import score_reporting as score


def changes(seed):
    with np.load(score.P / f'cases-{seed}.npz', allow_pickle=False) as data:
        symbols = data['id_free2'][score.MAIN:]
        estimates = data['tab_free2'].astype(float)[symbols]
        rates = data['rates'][score.MAIN:].astype(float)
    if len(symbols) != 2 * score.PAIR:
        raise ValueError(f'Unexpected number of matched histories for seed {seed}')

    # Exchange the note between the two blocks, keeping each recipient's clue
    # and its probability fixed. Count the action before any paid check resolves.
    own = score.choice(estimates, .20)
    other = np.roll(own, score.PAIR, axis=0)
    weights = sum(score.events(rates))
    check = (own == 2) != (other == 2)
    reverse = ((own == 0) & (other == 1)) | ((own == 1) & (other == 0))
    return [np.mean((weights * event).sum(axis=1)) for event in (check, reverse)]


def main():
    with (score.P / 'paired.csv').open(encoding='utf-8-sig', newline='') as stream:
        rows = [row for row in csv.DictReader(stream) if row['code'] == 'free2']
    if sorted(int(row['seed']) for row in rows) != sorted(score.SEEDS):
        raise ValueError('Unexpected two-bit seed inventory')
    parts = []
    for row in rows:
        seed = int(row['seed'])
        check, reverse = changes(seed)
        if not math.isclose(check + reverse, float(row['flip_20']), abs_tol=1e-10):
            raise ValueError(f'Decision changes do not add up for seed {seed}')
        parts.append((check, reverse, check + reverse))
    percentages = [f'{value:.2%}' for value in np.mean(parts, axis=0)]
    if percentages != ['28.76%', '0.10%', '28.86%']:
        raise ValueError(f'Unexpected shares of all decisions {percentages}')
    print(f'Answer or check {percentages[0]}, keep or reverse {percentages[1]}, total {percentages[2]}.')


if __name__ == '__main__':
    main()
