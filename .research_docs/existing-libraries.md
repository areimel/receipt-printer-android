# Existing Libraries & Tools

Survey of open-source projects that support the X6h printer family, evaluated during initial research. These served as references for our protocol implementation.

## Python

### tinyprint-x6h
- **Install:** `pip install tinyprint-x6h`
- **GitHub:** [nazarovmi/tinyprint-x6h](https://github.com/nazarovmi/tinyprint-x6h)
- **What it does:** Purpose-built Python API for the X6h. Auto-discovers devices, supports 16-level grayscale.
- **Uses:** bleak for BLE
- **Why we referenced it:** Clean, readable implementation of the 51 78 protocol. Good reference for BLE UUIDs and packet format.
- **Why we didn't use it directly:** We wanted more control over the rendering pipeline and CLI experience.

### GiggioG/thermal-printer
- **GitHub:** [GiggioG/thermal-printer](https://github.com/GiggioG/thermal-printer)
- **What it does:** Reverse-engineering project for the X6 (Vyzio B15), closely related to X6h.
- **Useful for:** Modular Python code showing commands, BLE connectivity, image encoding, text-to-image.

### hass-catprinter
- **GitHub:** [eigger/hass-catprinter](https://github.com/eigger/hass-catprinter)
- **What it does:** Home Assistant integration supporting 125+ "cat printer" models including X6h.
- **Useful for:** Detailed `docs/protocol.md` covering the full protocol across many models. Confirmed X6h works with firmware 3.0.5D.

### NaitLee/Cat-Printer
- **GitHub:** [NaitLee/Cat-Printer](https://github.com/NaitLee/Cat-Printer)
- **What it does:** Cross-platform Python app for cat printers.
- **Useful for:** Broad model support, central reference for the cat-printer ecosystem.

### TiMini-Print
- **GitHub:** [Dejniel/TiMini-Print](https://github.com/Dejniel/TiMini-Print)
- **What it does:** Desktop app (GUI + CLI) for cat printers, supports X6h as ewtto ET-Z0504 clone.
- **Useful for:** Ready-to-use alternative if you just want to print images.

## Rust

### printable
- **GitHub:** [flavorplus/printable](https://github.com/flavorplus/printable)
- **What it does:** Full-featured Rust library with macOS CLI, HTTP server, AirPrint bridge, and Web Bluetooth app.
- **Web demo:** [42fu.com/printable](https://42fu.com/printable/)
- **Uses:** btleplug for BLE (Windows/macOS/Linux)
- **Useful for:** The Web Bluetooth demo is a working example of browser-based printing. Could study for our future web app.

## Go

### go-catprinter
- **Forgejo:** [massivebox/go-catprinter](https://git.boxo.cc/massivebox/go-catprinter)
- **What it does:** Go library + CLI for cat printers with X6h support.

## Node.js / JavaScript

**No dedicated Node.js library exists for the X6h protocol.** Options:
- `@anthropic/noble` or `@abandonware/noble` — BLE GATT libraries; you'd implement the 51 78 protocol yourself
- `serialport` npm — for COM port communication (same protocol, different transport)
- Web Bluetooth API — browser-based, works in Chrome/Edge

Standard ESC/POS libraries (`node-thermal-printer`, `escpos`, `escpos-printer-bt`) do **NOT** work with the X6h because it uses a proprietary protocol, not ESC/POS.
