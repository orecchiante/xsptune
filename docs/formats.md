# Flash formats (JL701N / BR28, Xiaomi Sound Pocket)

Verified on 2026-11-23 against one MDZ-37-DB (firmware `JL701N_V1.4.2-@20231030`, build `b59e-f77e6245`) and the
public JL701N SDK, revision `62708030d25de40f7bc491d95385c391e93e29fb`.

## 1. Flash map (1 MiB, Puya, JEDEC `0x856014`)

| Range | Content | xsptune |
|---|---|---|
| `0x000000–0x001FFF` | Flash header and boot entries (ENC with structural keys) | read-only |
| `0x002000–0x0020BF` | Application directory: `app_area_head`, `app.bin`, `VM`, `PRCT`, `BTIF`, `USER` | read-only |
| `0x002120–0x0B4397` | `app.bin` (program code) | read-only |
| `0x0B4378–0x0DEDC7` | `tone` directory (26 prompt files) | editable |
| `0x0DEDC8` | `cfg_tool.bin` entry (890 B of data at `0x0DEDE8`) | editable |
| `0x0DF162` | `eq_cfg_hw.bin` entry (2,379 B of data at `0x0DF182`) | editable |
| `0x0DFACD` | `p11_code.bin` (auxiliary core code) | read-only |
| `0x0E3000–0x0FCFFF` | `VM`: runtime settings (pairings, volume), unencrypted, written by the firmware | read-only |
| `0x0FD000` / `0x0FE000` | `BTIF` (MAC, factory calibration) / `USER` | read-only |

There is no free space before `VM`; files cannot grow.

## 2. Encryption

`[0x2000, VM)` is encrypted with JieLi's ENC cipher (CRC16-CCITT LFSR keystream) in 32-byte blocks with key
`chip_key ^ ((address − 0x2000) >> 2)`. The chip key is a 16-bit value read from the loader (`READ_KEY`); it differs between units, so it is never hard-coded.

## 3. JLFS entries

32 bytes: `u16 hdr_crc (bytes 2..31), u16 data_crc, u32 offset, u32 size, u8 attr, u8 reserved, u16 last, char name[16]`.
`app_area_head.size` gives the tone directory address (`0x2000 + size`). Tone entries' offsets are relative to the
tone directory entry; resource entries (`cfg_tool.bin`, …) are chained after it, each relative to itself, the next
one starting at `address + size`. CRC coverage is described in AGENTS.md.

## 4. Prompt tones

11 MP3 files (MPEG-2 Layer III, 16 kHz, mono, 32 kbit/s, 144-byte frames): `power_on`, `power_off`, `bt`,
`bt_conn`, `bt_dconn`, `paired`, `tws_conn`, `tws_dconn`, `tws_pair`, `low_power`, `du`. Each frame's 8-bit
`global_gain` sits at bit 34 of the 9-byte side info; one step is 1.5 dB. Other files: `index.idx`, `0–9.wtg`,
`ring.wtg`, `ring.wts`, `noise.wtg`, `TEST1.wtg` (undocumented synthesiser format). The firmware looks tones up by
name with any extension (`tone/bt_conn.*`).

Sizes in this firmware (frames of 144 bytes = 36 ms): `power_on` 95, `tws_dconn` 93, `tws_conn` 79, `tws_pair` 68,
`low_power` 62, `bt_dconn` 48, `power_off` 47, `bt` 41, `paired` 41, `bt_conn` 36, `du` 25. Files are packed back
to back, so a replacement must have exactly the same size. XSPtune's sound sets (`src/xsptune/tonesets/`) are
encoded to these sizes; LAME with `--nores` produces independent frames that can be cut or padded with silent
frames. `index.idx` (`TIDX`) lists tone ids and names, not offsets.

## 5. `cfg_tool.bin`

`u32 length (= size − 4)`, then items: `u8 check (low byte of CRC16(data)) | 12-bit id | 12-bit length | data`.

| ID | SDK name | Reference unit | Read by this firmware |
|---:|---|---|---|
| 101 | `CFG_BT_NAME` | 20 slots × (u8 enabled + 32-byte name); slot 0 "Xiaomi Sound Pocket" | **yes — verified** |
| 102 / 104 | BT / BLE MAC | `FF…` (use the chip's MAC) | yes |
| 103 | `CFG_BLE_NAME` | "jl_soundbox_ble" | yes |
| 524 | `CFG_AUDIO_ID` | `enabled 1, max 31, default 25, tone 25` | **no — verified (compiled out)** |
| 537 | `CFG_MIC_TYPE_ID` | `0, 16, 2` | no |
| 538 / 539 | combined volume tables | zero | unknown |
| 601 / 615 | BT / BLE RF power | 10 / 6 | yes (do not exceed certified power) |
| 602 | TWS pair code | `0xFFFF` | yes |
| 603 | `CFG_AUTO_OFF_TIME_ID` | 3 (minutes) | no |
| 604 | `CFG_AEC_ID` (`AEC_CONFIG`, 72 B) | mic gain 3, DAC gain 8 | yes |
| 607 | `CFG_LRC_ID` | 480/400/480/140/1 | yes (do not touch) |
| 1022 | unknown | `ff 3f 07` | — |
| 1023 | tool version | "soundbox-1.1.0" | — |

"Read by this firmware" is inferred from the SDK log strings present in the decrypted `app.bin`: each read block of
`cfg_file_parse()` prints its own message, and the messages of compiled-out blocks are absent.

## 6. `eq_cfg_hw.bin`

Header `02 01 00 00 03 fd ff 56 00`, `u8` mode count, mode table `(u16 id, u16 directory, u16 block)`, directories
`u8 count + (u16 group, u16 offset)`, blocks `(u16 id, u16 size)` of records
`u16 CRC16(group+length+data) | u16 group | u16 length | data`, then a zlib-compressed diagram of the vendor tool.

| Mode | Group | Module (xsptune alias) | Reference unit |
|---|---|---|---|
| 4 music | `0x2001` | main EQ (`main`) | flat |
| | `0x2034` | virtual bass | bypassed |
| | `0x2013`, `0x2014`, `0x2002`, `0x2011` | full-band DRC, 300 Hz crossover, low/high DRC | active |
| | `0x2016` | EQ2 (`eq2`) | −1.5 dB; +4/+6/+5 dB at 55/85/120 Hz |
| | `0x2015` | dynamic EQ | +9 dB at 85 Hz at low level |
| | `0x2035` | gain | +1 dB |
| | `0x2041` | post EQ (`post`) | −2.5 dB; high-pass 55/70 Hz; −7 dB at 13.5 kHz |
| 1 call (received) | `0x1101/0x1102`, `0x1105/0x1106` | wide/narrow-band EQ and DRC | flat |
| 2 microphone | `0x1103/0x1104` | wide/narrow-band EQ | flat |

EQ data: `f32 global_gain, i32 band_count, i32 enable_mask`, then 16-byte bands
`u16 index, u16 type (0 HP, 1 LP, 2 peak, 3 high shelf, 4 low shelf, 7/8 advanced HP/LP), i32 freq, f32 gain, f32 Q`.
Verified: changing the post-EQ global gain changes the output level.
