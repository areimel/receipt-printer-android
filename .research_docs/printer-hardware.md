# X6h Thermal Printer — Hardware Reference

## Product Info

- **Amazon ASIN:** B0CL6ND8C8
- **Device name:** X6h-0B5C (our unit)
- **BLE address:** AA:BB:CC:DD:EE:FF
- **Category:** Mini BLE thermal printer ("cat printer" family)
- **Paper width:** 58mm roll
- **Effective print width:** 48mm (384 dots)

> **Note:** "X6h" (lowercase h) and "X6H" (uppercase H) are different models with different thermal settings. Our unit is X6h.

## Internal Components

| Component | Part | Notes |
|-----------|------|-------|
| **MCU** | Zhuhai Jieli AC6956C | Bluetooth SoC |
| **Printhead** | Seiko LTP02-245-13 (or compatible clone) | 384-dot thermal printhead |
| **Motor driver** | Sytatek SA8833 | Dual H-bridge for stepper motor |
| **Battery charger** | 4056-style | Li-Ion single-cell charger |

## Printhead Specifications

- **Dots per line:** 384
- **Dot density:** 8 dots/mm (203 DPI)
- **Printhead dimensions:** 67.3 × 18.1 × 30.0 mm, 28g
- **Paper feed pitch:** 0.03125 mm per step
- **Maximum print speed:** 100 mm/s (per printhead datasheet)

Source: [Seiko LTP02-245-13 datasheet](https://download.mikroe.com/documents/datasheets/LTP02-245-13_datasheet.pdf)

## Print Width Calculations

```
384 dots ÷ 8 dots/mm = 48mm printable width
384 dots ÷ 8 bits/byte = 48 bytes per scanline
```

At common font sizes:
- 8px monospace font → ~48 characters per line
- 12px monospace font → ~32 characters per line
- 24px monospace font → ~26 characters per line with Consolas

## Thermal Energy & Quality

The printer supports quality levels 1-5 (protocol command `0xA4`, mapped to byte values `0x31`–`0x35`) and a separate thermal energy setting (command `0xAF`, 16-bit value).

Higher energy increases printhead heat. The speed divisor is the dominant darkness control on tested X6h hardware: larger divisors feed more slowly and print darker. Reference presets are:
- **Light/quick:** speed 8, energy 12000
- **Normal default:** speed 16, energy 24000
- **Dark/slow:** speed 32, energy 48000

The speed 16 and energy 24000 defaults were confirmed on X6h-0B5C during the second orientation test on 2026-09-21.

## Bluetooth Configuration

The X6h is a **dual-mode Bluetooth device**:

1. **BLE GATT** (primary) — used by the stock app and most open-source tools
2. **Bluetooth Classic SPP** — Windows assigns a COM port (COM7 on our system)

Both transports accept the same 51 78 protocol packets. See `ble-communication.md` and `protocol-51-78.md` for details.

## Firmware

- **Known firmware version:** 3.0.5D (confirmed working with hass-catprinter)
- Firmware version can be queried but we haven't implemented that command yet
