# External Resources

Links to reference materials, datasheets, and documentation used in this project.

## Protocol Documentation

- **[Documenting the X6h Mini BLE Thermal Printer — parzivail](https://parzivail.github.io/ble-thermal-printer/)**
  The most thorough reverse-engineering documentation of the X6h protocol. Covers packet format, all known commands, CRC8, compression, and grayscale modes. **Primary reference for our protocol implementation.**

- **[hass-catprinter protocol docs](https://github.com/eigger/hass-catprinter/blob/main/docs/protocol.md)**
  Protocol reference from the Home Assistant integration. Covers 125+ models and documents command variations between firmware versions.

## Datasheets

- **[Seiko LTP02-245-13 Printhead Datasheet](https://download.mikroe.com/documents/datasheets/LTP02-245-13_datasheet.pdf)**
  Thermal printhead used in the X6h. Documents dot density (8 dots/mm), print width (384 dots), dimensions, and electrical characteristics.

## Source Code References

- **[tinyprint-x6h](https://github.com/nazarovmi/tinyprint-x6h)** — Clean Python implementation of the X6h protocol (BLE, auto-discovery, grayscale)
- **[printable](https://github.com/flavorplus/printable)** — Rust implementation with Web Bluetooth demo at [42fu.com/printable](https://42fu.com/printable/)
- **[GiggioG/thermal-printer](https://github.com/GiggioG/thermal-printer)** — Python reverse-engineering of the related X6/Vyzio B15
- **[NaitLee/Cat-Printer](https://github.com/NaitLee/Cat-Printer)** — Central cat-printer ecosystem project
- **[go-catprinter](https://git.boxo.cc/massivebox/go-catprinter)** — Go library with X6h support

## Product Links

- **[Amazon listing (B0CL6ND8C8)](https://www.amazon.com/dp/B0CL6ND8C8)** — Our printer model

## Tools & Libraries We Use

- **[bleak](https://bleak.readthedocs.io/)** — Cross-platform BLE GATT library for Python (Windows WinRT backend)
- **[Pillow](https://pillow.readthedocs.io/)** — Image processing / bitmap rendering
- **[pyfiglet](https://github.com/pwaller/pyfiglet)** — FIGlet text banner generation
- **[Click](https://click.palletsprojects.com/)** — CLI framework

## Future Research

- **MiniLZO compression** — needed for compressed scanline commands (0xCE, 0xCF). Python `lzo` package or pure-Python implementation.
- **4-bit grayscale printing** — the printer supports 16 grayscale levels via command 0xCF. Would enable photo-like prints with dithering.
- **Web Bluetooth integration** — study the printable web demo for the future Vite web app.
- **Firmware querying** — the printer can report its firmware version; useful for compatibility checks.
