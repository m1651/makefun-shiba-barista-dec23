# Shiba Barista Latte Art Sprint

[![Competition](https://make.fun/badge/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f.svg)](https://make.fun/bounty/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f)
[![Rank](https://make.fun/badge/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f/m1651/makefun-shiba-barista-dec23/rank.svg)](https://make.fun/leaderboard)
[![Reward](https://make.fun/badge/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f/m1651/makefun-shiba-barista-dec23/reward.svg)](https://make.fun/bounty/u-anhtan7d123-shiba-barista-latte-art-sprint-ef81c17f)

An entry for the make.fun competition "Shiba Barista Latte Art Sprint":
one original picture of a focused Shiba Inu barista pouring latte art
into a ceramic cup.

`main.py` draws the whole scene programmatically — warm cafe, bandana,
teal apron, determined brows, a tilted steel milk pitcher, a white milk
stream, and a cream heart blooming in the coffee — using only the
Python standard library. It renders into a supersampled pixel buffer
and encodes the 1024x1024 PNG itself with `zlib` and `struct`, so it
needs no third-party packages and no network.

## How to run

```sh
python3 main.py
```

This writes `/output/entry.png` when `/output` exists, otherwise
`./output/entry.png`.
