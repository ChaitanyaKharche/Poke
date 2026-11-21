"""Refresh raw Near Mint prices for every card from TCGplayer's public price endpoint (no API credits).

Keeps the previous price as rawPrev so the page can show the change.

Usage:
    python3 slabs/refresh_raw.py slabs/data/lite.json slabs/data/lite.json
"""
import json
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date

TCG = {'User-Agent': 'Mozilla/5.0', 'Origin': 'https://www.tcgplayer.com', 'Referer': 'https://www.tcgplayer.com/'}


def fetch(card):
    printing = card.get('printing') or ''
    if '1st Edition' in printing or 'Unlimited' in printing or 'Reverse' in printing:
        return card['id'], None  # TCGplayer's endpoint only splits Normal and Foil, so these are ambiguous
    try:
        with urllib.request.urlopen(urllib.request.Request(f"https://mpapi.tcgplayer.com/v2/product/{card['id']}/pricepoints", headers=TCG), timeout=30) as r:
            points = {p['printingType']: p['marketPrice'] for p in json.loads(r.read())}
    except Exception:
        return card['id'], None
    return card['id'], points.get('Normal' if printing.endswith('Normal') else 'Foil')


def main():
    src, out = sys.argv[1], sys.argv[2]
    data = json.load(open(src))
    cards = {c['id']: c for c in data['cards']}
    today = date.today().isoformat()
    done = 0
    with ThreadPoolExecutor(8) as ex:
        for cid, price in ex.map(fetch, data['cards']):
            c = cards[cid]
            old = c.get('rawPrev') or c.get('raw')
            if price and old and 1 / 3 < price / old < 3:  # skip mismatched printings
                if not c.get('rawPrev'):
                    c['rawPrev'] = c['raw']
                c['raw'] = price
                c['rawAsOf'] = today
                done += 1
    data['rawRefreshed'] = today
    json.dump(data, open(out, 'w'))
    print(f'raw prices refreshed for {done} of {len(cards)} cards -> {out}')


if __name__ == '__main__':
    main()
