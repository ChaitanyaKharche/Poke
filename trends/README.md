# Trends

Weekly TCGplayer price history and a trend report for a watchlist, built on [TCGCSV](https://tcgcsv.com)'s free daily price archive (no API key, no credits, history from 2024-02-08).

```bash
pip install py7zr
python3 trends/build_history.py trends/data          # ~150 weekly snapshots, about 5 minutes the first time; archives are cached
python3 trends/report.py trends/data/history.json trends/watchlist.json
```

`watchlist.json` is a list of TCGplayer product IDs (the number in a card's TCGplayer URL). The report shows each card's price, its change over 1 week, 1 month, 3 months and 1 year, how far it is below its 1-year high, and a status (FALLING, BOTTOMING, RECOVERING, HOT, STEADY; rules are in `report.py`).

Covers Pokemon (English and Japanese) and One Piece Card Game (English) cards and sealed products at $10+ (`--min-price` to change). Other TCGplayer games can be added by category ID in `build_history.py`. `trends/data/` is gitignored.

## How much the status tells you

Backtest on English singles at $20+, Nov 2025 to Oct 2026, change over the 4 weeks after each status:

| Status | Fell further | Fell 10%+ |
|---|--:|--:|
| FALLING | 50% | 19% |
| BOTTOMING | 32% | 7% |
| STEADY | 25% | 4% |
| RECOVERING | 21% | 6% |
| HOT | 14% | 4% |

A FALLING flag doubles the chance of a further drop and makes a 10%+ drop about five times as likely. It is a risk flag, not a forecast: half of flagged cards did not fall further. The history only contains cards still worth $10+ today, so cards that collapsed below that are missing and the real numbers for FALLING are likely worse.

Limits: TCGplayer market price per printing only. No per-condition prices, no graded or eBay sales, no sales volume.
