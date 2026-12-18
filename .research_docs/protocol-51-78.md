# 51 78 Protocol Reference

The X6h thermal printer uses a proprietary binary protocol (NOT ESC/POS). Every packet begins with the magic bytes `0x51 0x78`, giving the protocol its common name.

## Packet Structure

```
Offset  Size    Field              Description
------  ------  -----------------  ----------------------------------------
0       2       Magic header       Always 0x51 0x78
2       1       Command ID         U8 — identifies the command
3       1       Direction          0x00 = host→printer, 0x01 = printer→host
4       2       Payload length     Little-endian U16
6       N       Payload            Command-specific data
6+N     1       CRC8               CRC8 of payload bytes only (poly 0x07)
7+N     1       Trailer            Always 0xFF
```

**Total packet size:** 8 + N bytes (where N = payload length)

## CRC8 Algorithm

- Polynomial: `0x07`
- Initial value: `0x00`
- Computed over payload bytes only (not header, command, direction, or length)

```python
def crc8(data: bytes) -> int:
    crc = 0x00
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x80:
                crc = (crc << 1) ^ 0x07
            else:
                crc <<= 1
            crc &= 0xFF
    return crc
```

## Commands

### Implemented in our codebase

| ID | Name | Payload | Description |
|----|------|---------|-------------|
| `0xA1` | Feed Paper | LE U16: pixel count | Advance paper by N pixels |
| `0xA2` | Raw Scanline | 48 bytes (384 pixels, LSB first) | Send one row of 1-bit raster data |
| `0xA4` | Set Quality | U8: 0x31–0x35 (maps from level 1-5) | Print darkness/blackening |
| `0xAE` | Buffer Status | U8 response | Printer notification: full or ready |
| `0xAF` | Set Energy | LE U16: energy value | Thermal energy (controls darkness) |
| `0xBD` | Set Speed | U8: speed divisor | Paper feed speed |
| `0xBE` | Apply Energy | U8: `0x01` | Latch the preceding energy setting |

### Not yet implemented

| ID | Name | Payload | Description |
|----|------|---------|-------------|
| `0xCE` | Compressed Scanline (1-bit) | MiniLZO compressed | Compressed 1-bit raster row |
| `0xCF` | Compressed Scanline (4-bit) | MiniLZO compressed | 4-bit grayscale raster row (16 levels) |

## Status Response (command 0xAE)

The printer sends unsolicited buffer-status packets while raster data is streaming:
- Direction byte = `0x01` (printer→host)
- Payload byte: `0x00` = buffer ready, `0x10` = buffer full

**Flow control:** stop before the next scanline after `0x10`, then resume only after `0x00`.

## Scanline Encoding

### 1-bit (command 0xA2)

- 48 bytes per row = 384 pixels
- LSB first within each byte (bit 0 = the leftmost pixel of each 8-pixel group)
- Bit value `1` = black (heated/printed), `0` = white (paper)

**Note:** This is inverted relative to PIL's convention where 0 = black and 1 = white. A source bitmap packed MSB first produces independently mirrored 8-pixel groups, which splits shapes at byte boundaries and makes text look staggered.

### 4-bit grayscale (command 0xCF) — not yet implemented

- 192 bytes per row (384 pixels × 4 bits / 8 bits per byte)
- Upper nibble = first pixel, lower nibble = second pixel
- 16 grayscale levels (0x0 = white, 0xF = black)
- Compressed with MiniLZO before sending

## Print Sequence

A typical print job sends packets in this order:

1. `cmd_set_quality(level)` — set darkness (supported by this printer)
2. `cmd_set_speed(divisor)` — set paper-feed speed
3. `cmd_set_energy(value)` — set thermal energy
4. `cmd_apply_energy()` — send `0xBE` with payload `0x01`
5. `cmd_raw_scanline(bytes(48))` — required blank lead row
6. For each image row: `cmd_raw_scanline(row_bytes)`
7. `cmd_feed_paper(pixels)` — advance paper past the printed area

## Sources

- [Documenting the X6h Mini BLE Thermal Printer — parzivail](https://parzivail.github.io/ble-thermal-printer/) — most thorough protocol documentation
- [hass-catprinter docs/protocol.md](https://github.com/eigger/hass-catprinter) — protocol reference covering 125+ models
- [tinyprint-x6h source code](https://github.com/nazarovmi/tinyprint-x6h) — clean Python reference implementation
- [printa-ble X6/X6h protocol](https://github.com/cicloid/printable/blob/main/docs/PROTOCOL.md#11-x6--x6h-family) — hardware-validated packet sequence, bit order, and flow control
- [kitty-printer cat protocol](https://github.com/NaitLee/kitty-printer/blob/main/common/cat-protocol.ts) — bit reversal, energy apply, buffering, and pacing implementation
