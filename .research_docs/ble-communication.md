# BLE Communication Reference

The X6h communicates over Bluetooth Low Energy (BLE) using GATT services.

## Service & Characteristic UUIDs

| Role | UUID |
|------|------|
| **Print Service** | `0000ae30-0000-1000-8000-00805f9b34fb` |
| **Write Characteristic** | `0000ae01-0000-1000-8000-00805f9b34fb` |
| **Read Characteristic** | `0000ae02-0000-1000-8000-00805f9b34fb` |

## Device Discovery

- Device advertises as `X6h-XXXX` (4-character suffix, e.g., `X6h-XXXX`)
- Our unit: **X6h-XXXX** at address **AA:BB:CC:DD:EE:FF**
- Scan using `bleak.BleakScanner.discover()`, filter by name prefix `X6h`

## Data Transfer

### Writing (host → printer)

- Write protocol packets to the **Write Characteristic** (`ae01`)
- Use `write_gatt_char(..., response=False)` (write without response)
- Read Bleak's characteristic `max_write_without_response_size`; fall back to 20-byte chunks when unavailable
- Insert 4ms between fragments and pace completed scanline frames by 15ms

### Reading (printer → host)

- Read status responses from the **Read Characteristic** (`ae02`)
- Buffer status is sent asynchronously during printing; do not poll at fixed intervals
- Payload `0x00` = ready, `0x10` = buffer full

## Flow Control

The printer has a limited receive buffer. Without flow control, sending too many scanlines too fast will overflow the buffer and corrupt the print.

**Strategy used in our implementation:**
1. Split writes to the characteristic's advertised write-without-response limit.
2. Pace complete `0xA2` scanline frames by 15ms.
3. On an exact `0xAE`/`0x10` notification, finish the current frame and pause before the next one.
4. Resume only after an exact `0xAE`/`0x00` notification; fail if the buffer remains full for 10 seconds.
5. Wait 500ms after the final feed before disconnecting so queued writes can drain.

## COM Port Fallback

Windows also exposes the X6h as a Bluetooth SPP (Serial Port Profile) device:

| Port | Description |
|------|-------------|
| **COM7** | Standard Serial over Bluetooth link (outgoing — our printer) |
| COM8 | Standard Serial over Bluetooth link (incoming — generic) |

The COM port PnP Device ID contains the Bluetooth MAC address (`AABBCCDDEEFF`), which can be used to programmatically match the port to the printer.

**Serial settings:** 9600 baud, 8N1 (8 data bits, no parity, 1 stop bit), 2s read timeout.

The same 51 78 protocol packets are sent over serial as over BLE — the transport is just a pipe. Serial doesn't have BLE's MTU chunking requirement, but we still pace sends with small delays.

## Web Bluetooth (future)

For the planned web app, the Web Bluetooth API can connect directly from Chrome/Edge:

```javascript
const device = await navigator.bluetooth.requestDevice({
  filters: [{ namePrefix: 'X6h' }],
  optionalServices: ['0000ae30-0000-1000-8000-00805f9b34fb']
});
```

Limitations:
- Requires HTTPS or localhost
- User must trigger via a click (browser security)
- Only Chrome and Edge (no Firefox/Safari)
- The browser must respect the characteristic's maximum write size

## Sources

- [Bleak `write_gatt_char` API](https://bleak.readthedocs.io/en/latest/_modules/bleak.html) — write-without-response size limit
- [Documenting the X6h Mini BLE Thermal Printer](https://parzivail.github.io/ble-thermal-printer/) — captured GATT profile and buffer frames
- [printa-ble X6/X6h protocol](https://github.com/cicloid/printable/blob/main/docs/PROTOCOL.md#11-x6--x6h-family) — hardware-validated pacing and notification flow
