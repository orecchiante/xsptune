"""Checksums and the JieLi "ENC" stream cipher.

The application region of the flash is stored encrypted with the ENC cipher, in 32-byte
blocks keyed with ``chip_key ^ ((address - base) >> 2)``. The cipher is an XOR stream, so
encrypting and decrypting are the same operation.
"""
from __future__ import annotations

import binascii

BLOCK = 32


def crc16(data: bytes, init: int = 0) -> int:
    """CRC16-CCITT (XMODEM): poly 0x1021, init 0, no reflection. Used everywhere by JieLi."""
    return binascii.crc_hqx(bytes(data), init)


def enc_stream(key: int, length: int) -> bytes:
    """Keystream of the ENC cipher (CRC16-CCITT LFSR) for a 16-bit key."""
    out = bytearray()
    key &= 0xFFFF
    for _ in range(length):
        out.append(key & 0xFF)
        key = ((key << 1) ^ (0x1021 if key & 0x8000 else 0)) & 0xFFFF
    return bytes(out)


def enc(data: bytes, key: int) -> bytes:
    return bytes(a ^ b for a, b in zip(data, enc_stream(key, len(data))))


def sfc_crypt(data: bytes, address: int, chip_key: int, base: int) -> bytes:
    """Encrypt or decrypt ``data`` located at flash ``address`` (must be 32-byte aligned)."""
    if (address - base) % BLOCK:
        raise ValueError("address must be aligned to 32 bytes relative to the region base")
    out = bytearray()
    off = address - base
    for i in range(0, len(data), BLOCK):
        chunk = data[i:i + BLOCK]
        out += enc(chunk, chip_key ^ ((off + i) >> 2))
    return bytes(out)


def crc_cipher(data: bytes, key: int = 0xFFFFFFFF) -> bytes:
    """JieLi "CrcDecode" scrambler (used for the chip key returned by the USB loader)."""
    magic = "孟黎我爱你，玉林".encode("gb2312")
    buf = bytearray(data)
    crc = crc16((key >> 16).to_bytes(2, "little"), key & 0xFFFF)
    for i in range(len(buf)):
        crc = crc16(magic[i % 16:i % 16 + 1], crc)
        buf[i] ^= crc & 0xFF
    return bytes(buf)
