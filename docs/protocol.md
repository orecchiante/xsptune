# Protocols

## Normal mode — cfg-tool protocol over USB CDC (`4c4a:4a55`)

The firmware exposes two CDC-ACM interfaces (macOS: `/dev/cu.usbmodem*`). Frames, both directions:

```
5A AA A5 | u16 CRC16-CCITT(body), LE | body
body = u8 len (bytes after this one) | u8 type 0x12 | u8 seq | u32 opcode, LE | args…
```

Replies echo `seq`; their payload follows the 3-byte body prefix. Opcodes (JL701N SDK `cfg_tool.h`):

| Opcode | Name | Used by xsptune | Notes |
|---|---|---|---|
| `0x23` | QUERY_BASIC_INFO | `status` | `u16 protocol, char build_id[32], char sdk[32], char pid[16], char vid[16]` |
| `0x0B` / `0x0C` | QUERY_FILE_SIZE / CONTENT | — | file ids: 0 `cfg_tool.bin`, 1 and 3 `eq_cfg_hw.bin` |
| `0x22` | PREPARE_WRITE_FILE | — | returns address, size, erase unit; required before ERASE (else erase unit = 0) |
| `0x27` | READ_ADDR_RANGE | `CfgClient.read_range` | ≤ 96 bytes, never across a 4 KiB boundary |
| `0x24` / `0x25` | ERASE / WRITE_ADDR_RANGE | **no** | writes work, but reads stay stale until reboot; xsptune writes via the loader |
| `0x26` | ENTER_UPGRADE_MODE | `maintenance` | the CDC port disappears and the ROM loader appears |

`WRITE_ADDR_RANGE` encrypts the payload with `cfg_tool_encode_data_by_user_key(chip_id, …, addr - 0x2000, 0x20)`,
i.e. the same ENC scheme as the stored image, so the logical view must be sent. Writing file id 0 makes the
firmware reboot ~500 ms after the last chunk.

## Maintenance mode — BR28 ROM loader (`4c4a:3442`, SCSI `BR28 / UBOOT1.00 / 1.00`)

USB mass storage, Bulk-Only Transport, vendor CDBs of 16 bytes (`u16 command, BE` + args, padded with `FF`).
xsptune uploads `br28loader.bin` (MengLi-scrambled, accepted as-is) to RAM `0x120000` in 512-byte blocks with
`WRITE_MEMORY 0xFB06 addr u32 BE, len u16 BE, 00, crc16 LE`, then `JUMP_TO_MEMORY 0xFB08 0x120000, arg 0x0001`.

| CDB | Command | Allowed |
|---|---|---|
| `FC09 00AC6900` | READ_KEY (also unlocks flash reads); key = `CrcDecode(resp[4:6] reversed)` | yes |
| `FC0A` | GET_ONLINE_DEVICE: `type` (3 = SPI NOR), `id` (JEDEC, low byte = log2 size) | yes |
| `FC14` | GET_USB_BUFFER_SIZE | yes |
| `FD05 addr len` | READ_FLASH (raw bytes) | yes |
| `FB01 addr` | ERASE_SECTOR (4 KiB) | only planned sectors |
| `FB04 addr len 00 crc` | WRITE_FLASH (raw bytes) | only planned sectors |
| `FC0C 00000001` | RUN_APP | yes |
| `FB00`, `FB02`, `FC0D`, `FC12`, `FB31` | erase block/chip, set flash commands, write chip key, RxGp write | **never** |

`READ_ID` (`FC0B`) returns the JEDEC ID shifted by one byte on this loader; use `GET_ONLINE_DEVICE`.

### macOS specifics

macOS binds `IOUSBMassStorageInterfaceNub` to the loader, so claiming the interface fails with
`LIBUSB_ERROR_ACCESS` unless libusb captures the device (`libusb_set_auto_detach_kernel_driver`), which
requires root or the `com.apple.vm.device-access` entitlement. Releasing the interface re-enumerates the device.
