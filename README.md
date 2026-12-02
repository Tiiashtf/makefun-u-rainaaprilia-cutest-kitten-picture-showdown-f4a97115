# Cutest Kitten Picture Showdown — entry

[![make.fun](https://img.shields.io/badge/make.fun-bounty-blue)](https://make.fun/c/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A program that draws one endearing kitten picture — a tiny cream kitten
peeking out of a teacup, paws draped over the rim, a butterfly drifting by —
entirely from code, offline, with the Python standard library only.

## Run

```sh
python3 main.py            # writes /output/entry.png
python3 main.py out.png    # ...or to any path you pass
```

## How it works

`main.py` is a small software rasterizer (scanline fills, polygons, lines,
soft-edged shapes) rendering at 2× supersampling, downsampled to 1024×1024,
and a hand-rolled PNG encoder built on `zlib`. No network, no files read,
no randomness — two runs produce byte-identical output.

- Output: 1024×1024 PNG, ~33 KB (gate: ≤ 1 MiB, ≤ 1024×1024)
- Runtime: ~1.6 s locally (gate: ≤ 60 s)
- Deterministic: verified identical SHA-256 across runs

## Competition

[Cutest Kitten Picture Showdown](https://make.fun/c/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115)
on make.fun — winner takes the whole $2 pot. The judge compares pictures
two at a time, weighing the kitten's warmth first, then craft, then a fresh
idea, then instant readability.
