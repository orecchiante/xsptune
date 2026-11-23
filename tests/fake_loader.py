"""In-memory stand-in for the BR28 USB loader, with fault injection, for testing write procedures."""
from xsptune.transport.uboot import CommandFilter, _cdb, ERASE_SECTOR, WRITE_FLASH

SECTOR = 0x1000


class Disconnected(RuntimeError):
    pass


class FakeLoader:
    def __init__(self, raw: bytes, chip_key: int, flash_id: int = 0x856014):
        self.flash = bytearray(raw)
        self.chip_key = chip_key
        self.flash_id = flash_id
        self.flash_size = len(raw)
        self.filter = CommandFilter()
        self.erase_ignored = set()        # sectors whose erase silently does nothing
        self.corrupt_write = set()        # sectors whose write flips a byte
        self.fail_after_ops = None        # disconnect after N erase/write operations
        self.ops = 0
        self.log = []

    def _tick(self):
        self.ops += 1
        if self.fail_after_ops is not None and self.ops > self.fail_after_ops:
            raise Disconnected("USB disconnected")

    def read(self, address, length, progress=None):
        if progress:
            progress(length, length)
        return bytes(self.flash[address:address + length])

    def allow_writes(self, sectors):
        self.filter.writable = frozenset(sectors)

    def erase_sector(self, address):
        self.filter.check(_cdb(ERASE_SECTOR, address.to_bytes(4, "big")), 0)
        self._tick()
        self.log.append(("erase", address))
        if address not in self.erase_ignored:
            self.flash[address:address + SECTOR] = b"\xff" * SECTOR

    def write_sector(self, address, data):
        for off in range(0, SECTOR, 512):
            self.filter.check(_cdb(WRITE_FLASH, (address + off).to_bytes(4, "big") + (512).to_bytes(2, "big")), 512)
        self._tick()
        self.log.append(("write", address))
        chunk = bytearray(data)
        if address in self.corrupt_write:
            chunk[100] ^= 0x55
            self.corrupt_write.discard(address)       # fails once, like a transient fault
        # NOR flash can only clear bits
        cur = self.flash[address:address + SECTOR]
        self.flash[address:address + SECTOR] = bytes(a & b for a, b in zip(cur, chunk))

    def reboot(self):
        self.log.append(("reboot", None))

    def close(self):
        self.closed = True
