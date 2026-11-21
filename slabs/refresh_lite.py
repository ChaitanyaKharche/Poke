"""Refresh a small set of cards when only free-plan credits are available.

Graded prices: PokemonPriceTracker eBay aggregates (7-day median, sales per day) for the top
slab targets, 2 credits per card, stopping before the daily credits run out.
Raw prices: TCGplayer's public price endpoint (no credits) for targets and gift ideas.

Usage:
    API_KEY=... python3 slabs/refresh_lite.py slabs/data/nov02.json slabs/data/lite.json [--cards 44] [--reserve 8]
"""
import argparse
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date

KIDS = ['pikachu', 'eevee', 'vaporeon', 'jolteon', 'flareon', 'espeon', 'umbreon', 'leafeon', 'glaceon', 'sylveon',
        'charizard', 'charmander', 'squirtle', 'bulbasaur', 'mew', 'mewtwo', 'gengar', 'snorlax', 'jigglypuff', 'psyduck',
        'togepi', 'lapras', 'dragonite', 'lucario', 'greninja', 'piplup', 'mimikyu', 'gardevoir', 'rayquaza', 'lugia',
        'vulpix', 'ninetales', 'dragonair', 'dratini', 'slowpoke', 'clefairy', 'meowth', 'teddiursa', 'pichu', 'cyndaquil',
        'totodile', 'chikorita', 'mudkip', 'torchic', 'treecko', 'sprigatito', 'fuecoco', 'quaxly', 'ditto', 'snom',
        'wooper', 'pachirisu', 'emolga', 'dedenne', 'togekiss', 'alcremie']
TCG = {'User-Agent': 'Mozilla/5.0', 'Origin': 'https://www.tcgplayer.com', 'Referer': 'https://www.tcgplayer.com/'}


def days_since(d, today):
    return (today - date.fromisoformat(d)).days if d else None


def is_target(c, today):
    g = (c.get('grades') or {}).get('psa10')
    new = c.get('released') and days_since(c['released'], today) < 183
    return bool(g and g.get('comp') and 30 <= g['comp'] <= 200 and g.get('perWeek', 0) >= 2 and not new)


def is_gift(c, today):
    new = c.get('released') and days_since(c['released'], today) < 183
    words = set(''.join(ch if ch.isalpha() else ' ' for ch in c['name'].lower()).split())
    return bool(c.get('raw') and 8 <= c['raw'] <= 40 and not new and words & set(KIDS))


def ppt_card(tid):
    url = 'https://www.pokemonpricetracker.com/api/v2/cards?' + urllib.parse.urlencode({'tcgPlayerId': tid, 'includeEbay': 'true'})
    req = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + os.environ['API_KEY']})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read()).get('data'), int(r.headers.get('x-ratelimit-daily-remaining') or 0)


def tcg_raw(c):
    try:
        with urllib.request.urlopen(urllib.request.Request(f"https://mpapi.tcgplayer.com/v2/product/{c['id']}/pricepoints", headers=TCG), timeout=30) as r:
            points = {p['printingType']: p['marketPrice'] for p in json.loads(r.read())}
    except Exception:
        return c['id'], None
    want = 'Normal' if (c.get('printing') or '').endswith('Normal') else 'Foil'
    return c['id'], points.get(want)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src')
    ap.add_argument('out')
    ap.add_argument('--cards', type=int, default=44)
    ap.add_argument('--reserve', type=int, default=8)
    args = ap.parse_args()
    today = date.today()
    data = json.load(open(args.src))
    cards = {c['id']: c for c in data['cards']}
    targets = sorted((c for c in cards.values() if is_target(c, today)), key=lambda c: -c['grades']['psa10']['perWeek'])[:args.cards]
    gifts = [c for c in cards.values() if is_gift(c, today)]

    graded = 0
    for c in targets:
        try:
            card, left = ppt_card(c['id'])
        except urllib.error.HTTPError as e:
            print('stopped on', c['name'], e.code)
            break
        time.sleep(1.1)
        sales = ((card or {}).get('ebay') or {}).get('salesByGrade') or {}
        for g, old in list(c['grades'].items()):
            s = sales.get(g)
            if not s:
                continue
            per_week = round((s.get('dailyVolume7Day') or 0) * 7, 1)
            comp = s.get('marketPriceMedian7Day') if per_week >= 2 else None
            comp = comp or (s.get('smartMarketPrice') or {}).get('price') or old.get('comp')
            c['grades'][g] = {
                'comp': round(comp, 2), 'perWeek': per_week, 'n30': None,
                'trend': round(comp / old['comp'] - 1, 3) if old.get('comp') else None,
                'trendSince': data['scanned'], 'lastSale': (s.get('lastSaleDate') or '')[:10],
                'last5': [], 'low30': None, 'high30': None, 'avg30': s.get('marketPrice7Day'),
                'fresh': True,
            }
        if card and (card.get('prices') or {}).get('market'):
            c['raw'] = card['prices']['market']
        c['asOf'] = today.isoformat()
        graded += 1
        print(f"{graded:2} {c['name'][:34]:34} PSA10 {c['grades'].get('psa10', {}).get('comp')}  credits left {left}", flush=True)
        if left < args.reserve + 2:
            break

    with ThreadPoolExecutor(6) as ex:
        for cid, raw in ex.map(tcg_raw, [c for c in gifts + targets if not c.get('asOf')]):
            if raw:
                cards[cid]['raw'] = raw
                cards[cid]['rawAsOf'] = today.isoformat()
    data['refreshed'] = today.isoformat()
    json.dump(data, open(args.out, 'w'))
    print(f'graded refresh {graded}, raw refresh {sum(1 for c in cards.values() if c.get("rawAsOf"))} -> {args.out}')


if __name__ == '__main__':
    main()
