import struct

PRINT_WIDTH = 384
BYTES_PER_ROW = 48  # 384 / 8

DEFAULT_QUALITY = 5
DEFAULT_ENERGY = 24000
DEFAULT_SPEED = 16

FINAL_FEED_DOTS = 200  # paper fed after a job, or a cancel, so the print clears the tear bar

CMD_FEED_PAPER = 0xA1
CMD_RAW_SCANLINE = 0xA2
CMD_SET_QUALITY = 0xA4
CMD_SET_ENERGY = 0xAF
CMD_SET_SPEED = 0xBD
CMD_APPLY_ENERGY = 0xBE

DIR_HOST_TO_PRINTER = 0x00
DIR_PRINTER_TO_HOST = 0x01

MAGIC = bytes([0x51, 0x78])
TRAILER = 0xFF

# Unsolicited notices from the printer: stop sending, and carry on.
BUFFER_FULL_FRAME = bytes.fromhex("5178ae0101001070ff")
BUFFER_READY_FRAME = bytes.fromhex("5178ae0101000000ff")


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


def build_packet(command: int, payload: bytes = b"", direction: int = DIR_HOST_TO_PRINTER) -> bytes:
    header = MAGIC + struct.pack("<BBH", command, direction, len(payload))
    return header + payload + struct.pack("<BB", crc8(payload), TRAILER)


def cmd_apply_energy() -> bytes:
    """Latch the configured printhead energy (fixed payload 0x01)."""
    return build_packet(CMD_APPLY_ENERGY, b"\x01")


def cmd_set_quality(level: int = DEFAULT_QUALITY) -> bytes:
    if not 1 <= level <= 5:
        raise ValueError("quality level must be between 1 and 5")
    return build_packet(CMD_SET_QUALITY, struct.pack("<B", 0x30 + level))


def cmd_set_energy(value: int = DEFAULT_ENERGY) -> bytes:
    return build_packet(CMD_SET_ENERGY, struct.pack("<H", value))


def cmd_set_speed(speed: int = DEFAULT_SPEED) -> bytes:
    return build_packet(CMD_SET_SPEED, struct.pack("<B", speed))


def cmd_feed_paper(pixels: int) -> bytes:
    return build_packet(CMD_FEED_PAPER, struct.pack("<H", pixels))


def cmd_raw_scanline(row_bytes: bytes) -> bytes:
    if len(row_bytes) != BYTES_PER_ROW:
        raise ValueError(f"row_bytes must be exactly {BYTES_PER_ROW} bytes, got {len(row_bytes)}")
    return build_packet(CMD_RAW_SCANLINE, row_bytes)


def is_scanline(packet: bytes) -> bool:
    """True for a raster row packet (0xA2), the frames the transports pace and count."""
    return len(packet) > 2 and packet[2] == CMD_RAW_SCANLINE
