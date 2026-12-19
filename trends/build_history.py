"""Build a weekly TCGplayer price history for Pokemon and One Piece cards from TCGCSV's free daily archives.

TCGCSV (https://tcgcsv.com) republishes TCGplayer's price data once a day and keeps an archive
of every day since 2024-02-08. No API key and no credits.

Usage:
    pip install py7zr
    python3 trends/build_history.py trends/data [--min-price 10] [--weeks 150]

Writes trends/data/history.json:
    {"dates": [...], "products": {"<productId>|<printing>": {"name", "set", "number", "lang", "prices": [...]}}}
Archives are cached in trends/data/archives, so reruns only download new days.
"""
import argparse
import json
import os
import shutil
import sys
import time
import urllib.request
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import date, timedelta

import py7zr

BASE = 'https://tcgcsv.com'
UA = {'User-Agent': 'poke-price-check/1.0 (personal collection tracker)'}
CATEGORIES = {'3': 'EN', '85': 'JP', '68': 'OP'}  # Pokemon, Pokemon Japan, One Piece Card Game
FIRST_DAY = date(2024, 2, 8)


def fetch(url, dest=None):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                data = r.read()
            if dest:
                with open(dest + '.part', 'wb') as f:
                    f.write(data)
                os.replace(dest + '.part', dest)
            return data
        except Exception:
            time.sleep(3 * (attempt + 1))
    return None


def load_day(args):
    """Return {(productId, printing): marketPrice} for one day's archive."""
    day, root = args
    path = os.path.join(root, 'archives', f'prices-{day}.ppmd.7z')
    if not os.path.exists(path) and fetch(f'{BASE}/archive/tcgplayer/prices-{day}.ppmd.7z', path) is None:
        return day, None
    tmp = os.path.join(root, 'tmp', day)
    out = {}
    try:
        with py7zr.SevenZipFile(path) as z:
            targets = [n for n in z.getnames() if n.endswith('/prices') and n.split('/')[1] in CATEGORIES]
            z.extract(path=tmp, targets=targets)
        for name in targets:
            _, cat, group, _ = name.split('/')
            try:
                rows = json.load(open(os.path.join(tmp, name))).get('results', [])
            except Exception:
                continue
            for r in rows:
                if r.get('marketPrice'):
                    out[f"{r['productId']}|{r.get('subTypeName') or ''}"] = (r['marketPrice'], cat, group)
    except Exception as e:
        print('bad archive', day, str(e)[:80], flush=True)
        return day, None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return day, out


def group_products(args):
    cat, group = args
    data = fetch(f'{BASE}/tcgplayer/{cat}/{group}/products')
    time.sleep(0.15)
    try:
        return cat, group, json.loads(data).get('results', [])
    except Exception:
        return cat, group, []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root')
    ap.add_argument('--min-price', type=float, default=10)
    ap.add_argument('--weeks', type=int, default=150)
    args = ap.parse_args()
    os.makedirs(os.path.join(args.root, 'archives'), exist_ok=True)

    latest = date.fromisoformat(fetch(f'{BASE}/last-updated.txt').decode()[:10])
    sunday = latest - timedelta(days=(latest.weekday() + 1) % 7)  # fixed weekday, so cached archives are reused
    days = [sunday - timedelta(days=7 * i) for i in range(args.weeks)]
    days += [latest - timedelta(days=i) for i in range(0, 7)]  # daily for the last week
    days = sorted({d.isoformat() for d in days if d >= FIRST_DAY})
    print(f'{len(days)} snapshots from {days[0]} to {days[-1]}', flush=True)

    snaps = {}
    with ProcessPoolExecutor(4) as ex:
        for i, (day, snap) in enumerate(ex.map(load_day, [(d, args.root) for d in days]), 1):
            if snap:
                snaps[day] = snap
            if i % 20 == 0:
                print(f'  {i}/{len(days)} snapshots read', flush=True)
    dates = sorted(snaps)
    last = snaps[dates[-1]]
    keep = {k: v for k, v in last.items() if v[0] >= args.min_price}
    print(f'{len(keep)} products at ${args.min_price:g}+ on {dates[-1]}', flush=True)

    groups = {}
    for cat in CATEGORIES:
        for g in json.loads(fetch(f'{BASE}/tcgplayer/{cat}/groups')).get('results', []):
            groups[(cat, str(g['groupId']))] = g
    wanted = sorted({(v[1], v[2]) for v in keep.values()})
    info = {}
    with ThreadPoolExecutor(4) as ex:
        for cat, group, rows in ex.map(group_products, wanted):
            for p in rows:
                number = next((x['value'] for x in p.get('extendedData', []) if x.get('name') == 'Number'), '')
                rarity = next((x['value'] for x in p.get('extendedData', []) if x.get('name') == 'Rarity'), '')
                info[str(p['productId'])] = (p.get('name'), number, rarity)

    products = {}
    for key, (_, cat, group) in keep.items():
        pid = key.split('|')[0]
        name, number, rarity = info.get(pid, (None, '', ''))
        if not name:
            continue
        g = groups.get((cat, group), {})
        products[key] = {
            'name': name, 'set': g.get('name'), 'released': (g.get('publishedOn') or '')[:10], 'number': number, 'rarity': rarity,
            'lang': CATEGORIES[cat], 'sealed': not number,
            'prices': [snaps[d].get(key, (None,))[0] for d in dates],
        }
    out = os.path.join(args.root, 'history.json')
    json.dump({'dates': dates, 'products': products}, open(out, 'w'))
    print(f'wrote {out}: {len(products)} products x {len(dates)} dates, {os.path.getsize(out) / 1e6:.1f} MB')


if __name__ == '__main__':
    sys.exit(main())
