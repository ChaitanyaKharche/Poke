"""Trend report for a watchlist, from the history built by build_history.py.

Usage:
    python3 trends/report.py trends/data/history.json trends/watchlist.json

The watchlist is a JSON list of TCGplayer product IDs, each optionally with a printing:
    ["253414", "478027", {"id": "44424", "printing": "Unlimited Holofoil"}]

For each card: price now, change over 1 week, 1 month, 3 months and 1 year, how far it is below its
1-year high, and a status:
    FALLING     down 8%+ over the last month and still dropping
    BOTTOMING   25%+ below its 1-year high and flat (within 5%) for a month
    RECOVERING  25%+ below its 1-year high and up 5%+ over the last month
    HOT         up 8%+ over the last month and within 10% of its 1-year high
    STEADY      none of the above
"""
import json
import sys
from datetime import date


def load(path):
    h = json.load(open(path))
    h['days'] = [date.fromisoformat(d) for d in h['dates']]
    return h


def price_at(h, prices, days_ago):
    """Latest known price at or before `days_ago` days before the last snapshot."""
    target = h['days'][-1].toordinal() - days_ago
    for d, p in zip(reversed(h['days']), reversed(prices)):
        if d.toordinal() <= target and p:
            return p if target - d.toordinal() <= 21 else None
    return None


def stats(h, prices):
    now = next((p for p in reversed(prices) if p), None)
    if not now:
        return None
    chg = lambda days: (now / price_at(h, prices, days) - 1) if price_at(h, prices, days) else None
    cutoff = h['days'][-1].toordinal() - 365
    year = [(d, p) for d, p in zip(h['days'], prices) if p and d.toordinal() >= cutoff]
    hi_day, hi = max(year, key=lambda x: x[1])
    lo_day, lo = min(year, key=lambda x: x[1])
    s = {'now': now, 'w1': chg(7), 'm1': chg(30), 'm3': chg(91), 'y1': chg(365), 'high': hi, 'high_day': hi_day.isoformat(),
         'low': lo, 'low_day': lo_day.isoformat(), 'from_high': now / hi - 1, 'weeks': len(year)}
    m1, w1 = s['m1'], s['w1']
    if m1 is None:
        s['status'] = 'NEW'
    elif m1 <= -0.08 and (w1 is None or w1 < 0.02):
        s['status'] = 'FALLING'
    elif s['from_high'] <= -0.25 and m1 >= 0.05:
        s['status'] = 'RECOVERING'
    elif s['from_high'] <= -0.25 and abs(m1) < 0.05:
        s['status'] = 'BOTTOMING'
    elif m1 >= 0.08 and s['from_high'] >= -0.10:
        s['status'] = 'HOT'
    else:
        s['status'] = 'STEADY'
    return s


def find(h, item):
    pid, printing = (item, None) if isinstance(item, str) else (item['id'], item.get('printing'))
    keys = [k for k in h['products'] if k.split('|')[0] == str(pid) and (printing is None or k.split('|')[1] == printing)]
    if not keys:
        return None, None
    key = max(keys, key=lambda k: sum(1 for p in h['products'][k]['prices'] if p))
    return key, h['products'][key]


def pct(v):
    return '   n/a' if v is None else f'{v * 100:+5.0f}%'


def main():
    h = load(sys.argv[1])
    watch = json.load(open(sys.argv[2]))
    print(f"Prices as of {h['dates'][-1]} (TCGplayer market price via TCGCSV)\n")
    print(f"{'card':38} {'set':24} {'now':>8} {'1wk':>6} {'1mo':>6} {'3mo':>6} {'1yr':>6} {'vs 1y high':>10}  status")
    for item in watch:
        key, p = find(h, item)
        if not p:
            print(f'{str(item):38} not in history (under the price floor, or unknown id)')
            continue
        s = stats(h, p['prices'])
        print(f"{p['name'][:38]:38} {(p['set'] or '')[:24]:24} ${s['now']:7.2f} {pct(s['w1'])} {pct(s['m1'])} {pct(s['m3'])} {pct(s['y1'])} {pct(s['from_high']):>10}  {s['status']}")


if __name__ == '__main__':
    main()
