# Research Docs

Reference documentation and research notes for the receipt printer project. This folder is the single source of truth for hardware specs, protocol details, and external resources that informed the implementation.

## Contents

| File | Description |
|------|-------------|
| [printer-hardware.md](printer-hardware.md) | X6h hardware specs, printhead, MCU, paper |
| [protocol-51-78.md](protocol-51-78.md) | Full 51 78 binary protocol reference |
| [ble-communication.md](ble-communication.md) | BLE GATT service/characteristic UUIDs, MTU, flow control |
| [text-orientation-testing.md](text-orientation-testing.md) | Physical orientation tests, evidence, and conclusions |
| [existing-libraries.md](existing-libraries.md) | Survey of open-source libraries for this printer family |
| [resources.md](resources.md) | Links to external references, datasheets, reverse-engineering docs |

## How to Use This Folder

- **Before changing printer communication code**, check `protocol-51-78.md` and `ble-communication.md` for the canonical packet format and timing constraints.
- **Before adding a new protocol command**, check `protocol-51-78.md` — it documents all known commands including ones we haven't implemented yet (compression, grayscale).
- **When debugging print quality issues**, check `printer-hardware.md` for thermal energy ranges and printhead specs.
- **When evaluating third-party code**, check `existing-libraries.md` for what's already been tried and what worked.

## Adding New Research

When you discover something new about the printer (through testing, reverse engineering, or reading source code of other projects), add it to the appropriate file. If it doesn't fit an existing file, create a new one and add it to the table above.

Keep entries factual and sourced — note where information came from (which library's source code, which blog post, which test result).
