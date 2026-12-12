"""Build the Slab Check page from a scan.

Usage:
    python3 slabs/build_page.py slabs/data/scan.json [slabs/data/scan_high.json ...] slabs/data/slab-check.html
"""
import base64
import json
import os
import statistics
import sys

KEEP = ('comp', 'n30', 'perWeek', 'trend', 'last5', 'lastSale', 'low30', 'high30')


def trim(card):
    grades = {}
    for g, s in (card.get('grades') or {}).items():
        if not s.get('comp'):
            continue
        row = {k: s.get(k) for k in KEEP}
        row['avg30'] = s['comp']
        last5 = s.get('last5') or []
        if s.get('med30'):
            row['comp'] = s['med30']
        elif (s.get('n30') or 0) >= 3 and len(last5) >= 3:
            row['comp'] = round(statistics.median(last5), 2)  # typical recent sale day; resists one-off spikes
        grades[g] = row
    return {
        'id': card['id'], 'name': card['name'], 'set': card.get('set'), 'num': card.get('num'),
        'rarity': card.get('rarity'), 'printing': card.get('printing'), 'raw': card.get('raw'),
        'listings': card.get('listings'), 'released': card.get('released'), 'grades': grades,
    }


def main():
    argv = sys.argv[1:]
    picks_path = None
    if '--picks' in argv:  # optional buy list: {"note": "...", "cards": [{"id": "...", "why": "..."}]}
        i = argv.index('--picks')
        picks_path = argv[i + 1]
        del argv[i:i + 2]
    *scan_paths, out_path = argv
    scans = [json.load(open(p)) for p in scan_paths]
    merged = {}
    for scan in scans:
        for c in scan['cards']:
            if c.get('raw'):
                # refresh_lite.py output is already trimmed and carries today's markers
                merged[c['id']] = c if 'refreshed' in scan else trim(c)
    data = {'scanned': min(s['scanned'] for s in scans), 'cards': list(merged.values())}
    refreshed = [s['refreshed'] for s in scans if s.get('refreshed')]
    if refreshed:
        data['refreshed'] = max(refreshed)
    raw_refreshed = [s['rawRefreshed'] for s in scans if s.get('rawRefreshed')]
    if raw_refreshed:
        data['rawRefreshed'] = max(raw_refreshed)
    if picks_path:
        picks = json.load(open(picks_path))
        data['picks'], data['picksNote'] = picks['cards'], picks.get('note', '')
        img_dir = os.path.join(os.path.dirname(os.path.abspath(out_path)), 'img')  # optional photos: img/<productId>.jpg
        images = {}
        for card in picks['cards']:
            path = os.path.join(img_dir, f"{card['id']}.jpg")
            if os.path.exists(path):
                images[card['id']] = 'data:image/jpeg;base64,' + base64.b64encode(open(path, 'rb').read()).decode()
        data['images'] = images
    template = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'page_template.html')).read()
    payload = json.dumps(data, separators=(',', ':')).replace('</', '<\\/')
    html = template.replace('/*DATA*/null', payload)
    open(out_path, 'w').write(html)
    print(f'{len(data["cards"])} cards, {len(html) / 1e6:.1f} MB -> {out_path}')


if __name__ == '__main__':
    main()
