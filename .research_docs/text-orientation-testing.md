# Text Orientation Testing

This log records physical orientation tests for the X6h-XXXX and the conclusions that affect raster encoding.

## Test 1 — 2026-09-20

- Transport: BLE through `receiptctl orientation-test`
- Content: normal, horizontally mirrored, vertically inverted, and both mirrored and inverted
- Result: none of the four sections was readable; solid marker squares split and shifted at regular horizontal intervals
- Evidence: [first orientation receipt](images/orientation-test-2026-09-20.jpg)

### Diagnosis

The failure was not a missing global orientation. The sender packed the leftmost pixel into the most-significant bit, while this X6h protocol expects it in the least-significant bit. The printer therefore mirrored every eight-pixel group independently. A local simulation using the actual outgoing bytes reproduced the photographed broken squares and glyph strokes exactly.

The correction is to map pixel `x` to byte `x // 8` and mask `1 << (x % 8)`, with no automatic whole-image mirror. This agrees with the captured [X6h protocol notes](https://parzivail.github.io/ble-thermal-printer/), [kitty-printer's `reverseBits` path](https://github.com/NaitLee/kitty-printer/blob/main/common/cat-protocol.ts), and the [hardware-validated printa-ble X6h implementation](https://github.com/cicloid/printable/blob/main/docs/PROTOCOL.md#11-x6--x6h-family).

## Test 2 — 2026-09-21

The revised job prints the same four orientation cases after correcting raster bit order. Labels and three Lorem Ipsum sentences use a 32 px bold font. Each section has one to four fixed 16 px square markers.

| Markers | Bitmap transform | Physical result |
|---:|---|---|
| 1 | Normal | Correct |
| 2 | Mirror left to right | Incorrect |
| 3 | Flip top to bottom | Incorrect |
| 4 | Mirror and flip | Incorrect |

The square markers printed cleanly without byte-boundary splits, confirming the LSB-first correction. Case 1 was fully readable. Normal orientation, speed divisor 16, and energy 24000 are now the project defaults. The 32 px bold font remains diagnostic-only; ordinary designs retain their 24 px body font and explicit Markdown bold behavior.
