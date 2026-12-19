"""Download photos for the buy list and make a one-image sheet.

Usage:
    python3 slabs/buy_sheet.py slabs/picks.json slabs/data/latest.json slabs/data "Title"

Writes slabs/data/img/<productId>.jpg and slabs/data/buy-list.png. Each pick may carry "short", "setName" and "group" labels.
"""
import json
import os
import sys
import urllib.request

from PIL import Image, ImageDraw, ImageFont


def font(size, bold=False):
    names = (['DejaVuSans-Bold.ttf'] if bold else []) + ['DejaVuSans.ttf']
    for n in names:
        try:
            return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/' + n, size)
        except OSError:
            pass
    return ImageFont.load_default()


def main():
    picks_path, scan_path, out_dir, title = sys.argv[1:5]
    picks = json.load(open(picks_path))['cards']
    scan = {c['id']: c for c in json.load(open(scan_path))['cards']}
    os.makedirs(os.path.join(out_dir, 'img'), exist_ok=True)
    for p in picks:
        dest = os.path.join(out_dir, 'img', f"{p['id']}.jpg")
        if not os.path.exists(dest):
            url = f"https://tcgplayer-cdn.tcgplayer.com/product/{p['id']}_in_400x400.jpg"
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=40) as r:
                open(dest, 'wb').write(r.read())
    cols, cw, ch, pad = 5, 300, 520, 20
    rows = (len(picks) + cols - 1) // cols
    im = Image.new('RGB', (cols * cw + pad * 2, rows * ch + 90), '#ffffff')
    d = ImageDraw.Draw(im)
    d.text((pad, 22), title, fill='#15171c', font=font(30, True))
    for i, p in enumerate(picks):
        c = scan[p['id']]
        x, y = pad + (i % cols) * cw, 80 + (i // cols) * ch
        card = Image.open(os.path.join(out_dir, 'img', f"{p['id']}.jpg")).convert('RGB')
        card.thumbnail((cw - 30, 370))
        im.paste(card, (x + (cw - card.width) // 2, y))
        ty = y + 378
        d.text((x + 8, ty), p.get('short', c['name'])[:24], fill='#15171c', font=font(21, True))
        d.text((x + 8, ty + 28), p.get('setName', c['set'])[:28], fill='#4a4f5a', font=font(18))
        d.text((x + 8, ty + 54), f"${c['raw']:.0f} market, pay up to ${c['raw'] * 0.85:.0f}", fill='#15171c', font=font(18))
        d.text((x + 8, ty + 80), p.get('group', ''), fill='#c8102e', font=font(18, True))
    out = os.path.join(out_dir, 'buy-list.png')
    im.save(out)
    print('wrote', out, im.size)


if __name__ == '__main__':
    main()
