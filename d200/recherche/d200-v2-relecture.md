# D200 V2: independent review before flashing

Review done in October 2026, from 18:22 (times read with `date`), before any flash. Nothing was flashed, no project file was modified apart from this report. The working files (rebuilds, emulator, check scripts, preview) are in `<working folder>/relecture-v2/`.

- File reviewed: `d200/build/v2/B2000201.BIN` (18:19:09), 3,932,160 bytes, CRC `7a86`, sha256 **`428473ff8f915932327add759fd68dcec6c4c5ae2e0ce7b0c6530403e4aedbce`**.
- Recipe: `d200/patchs/d200-v2.json` (18:19:09), 37 patches.
- Reference: V1 `d200/build/v1/B2000201.BIN`, sha256 `bb052a60…151d53`, reviewed (`d200-v1-relecture.md`) and flashed in October.

Marks: *verified* = read in the bytes, replayed or recomputed here, proof cited; *calculated* = result of a model or a simulator, not of the camera; *hypothesis* = deduced, not proven.

## Verdict: GO on `428473ff8f915932327add759fd68dcec6c4c5ae2e0ce7b0c6530403e4aedbce`

V2 is V1 with other **data**, nothing else: 11,603 different bytes, all in the B&W curve (Tri-X), the matrices and sectors of Chrome and Positive, the curves of FP4 and HP5, plus the CRC. Code, hooks, tables, texts and update chain are byte-for-byte identical to those of V1. All the values are within the registers' bounds, in the right format, and within the envelope the camera has already gone through (V1 and probes 1 to 3). The camera will accept the file, the recipe rebuilds it identically, the emulator conforms on this exact file.

Reservations (none is blocking for the bytes):
1. **Procedure**: the documentation still designates V1 as the "only file to flash" (`d200-firmware-image.md` §10, `d200-preglages.md` §2 and §9). No project document cites the sha256 of V2. When flashing, check **`428473ff…aedbce`** on the card, not `bb052a60…`. The rest of §10 applies as is (A 2.01 / B 2.01, battery full, return card). Finding 9.
2. **"Typed" choice**: V2 is built with the typed variant (Chrome (Cb, Cr) × 0.8, Positive × 1.2). `d200-preglages.md` §5.4 says that the faithful / typed choice is Thomas's; only a comment in the code (`d200_preglages.py`, "Thomas's choice in October 2026") says it was made. To be confirmed by Thomas. Finding 8.
3. **Rendering, not camera**: under class 3 fluorescent (F = 4), Chrome and Positive now apply only 17.5% of Nikon's lighting correction (Positive: 45% in V1); HP5 has deliberate matte blacks at 37/255. Finding 7.

## Findings

### 1. The BIN is rebuilt identically from the recipe (verified)

- `python3 -B d40/patch.py d200/patchs/d200-v2.json --sortie <temporary>`: 37 patches, 22,688 bytes changed from the original (CRC included), CRC `7a86`, sha256 `428473ff…aedbce`. `cmp`: **identical** to `d200/build/v2/B2000201.BIN`. `controler_d200` (rewritten ranges, forbidden areas, no blank sector) passes: code 0.
- Same command on `d200-v1.json`: sha256 `bb052a60…`, identical to `d200/build/v1/`. `patch.py --self-test`: OK.
- Original: `d200/build/origine/B2000201.BIN` and the cache `~/Library/Caches/retro-ingenierie-boitiers/firmware/d200-201/B2000201.bin` are identical, sha256 `b7cee24d…07d1`.
- **Rebuild independent of `patch.py`** (a script of mine: applying the 37 patches with a check of the `avant` bytes, CRC16 XMODEM computed bit by bit, without `patch.py`'s table): same file, same sha256.
- **Regeneration from the tools** (in memory, without writing): `d200_preglages.rendus()` + `emplacement_octets()` give back the BIN's 4 slots byte for byte; `d200_nb.fabriquer('trix', 2)` gives back the Tri-X curve; `assembler()` and `tables_octets()` give back the code and the tables. Tool settings: `VARIANTE = 'type'`, `VERSION_NB = 2`.
- The recipe is exactly `d200-nb-trix.json` (10) + `d200-noms.json` (19) + `d200-preglages.json` (8), in that order (offset, avant, après). No overlap between patches. The 6 blocks placed in free space have an `avant` entirely at `0xFF`.
- Self-tests: `d200_preglages.py`, `d200_nb.py`, `d200_etage.py`: OK (code 0).

### 2. Size, CRC, signature, version: the camera will accept the file (verified)

| Update check (`d200-firmware-image.md` §6) | V2 |
|---|---|
| Exact size `0x3C0000` | 3,932,160 |
| CRC16 XMODEM of the whole file = 0 | `0x0000` (bit-by-bit calculation), big-endian CRC at the end: `7a86` = CRC of the first 3,932,158 bytes |
| Signature: pointer at `0xEFBF4` | `0x16CAB0`, `Q220FirmwareSignature\0`, identical to the original |
| Version: pointer at `0xEFBF0` | `0x16CAC8`, `Ver.2.01 `, identical to the original |

### 3. V1 → V2 differences: 11,603 bytes, all in data (verified)

Byte-by-byte comparison of the two files (238 contiguous ranges):

| Area (processor addresses) | Content | Different bytes | Safe? |
|---|---|---|---|
| `0x3B22DD-0x3B32DC` | Nikon's B&W curve replaced by Tri-X (patch 10), read only by `FUN_000dcf50` for the Black-and-white mode | 3,223 / 4,096 | yes: same place, same format, already patched in V1 |
| `0x177400-0x1774D7` | Chrome: 12 camera matrices | 140 / 216 | yes: data copied into the chip, finding 4 |
| `0x1774EA-0x177569` | Chrome: 64 sectors | 128 / 128 | yes |
| `0x178580-0x178657` | Positive: 12 camera matrices | 111 / 216 | yes |
| `0x17866A-0x1786E9` | Positive: 64 sectors | 87 / 128 | yes |
| `0x179880-0x17A87F` | FP4: curve | 3,870 / 4,096 | yes |
| `0x17AA00-0x17B9FF` | HP5: curve | 4,042 / 4,096 | yes |
| `0x40FFFE-0x40FFFF` | CRC (`47a1` → `7a86`) | 2 / 2 | yes |
| **outside these areas** | | **0** | |

Unchanged between V1 and V2: YCbCr and padding of the 4 slots, curves of Chrome and Positive, matrices, YCbCr and sectors of FP4 and HP5.

On the recipe side, only 5 patches differ from `d200-v1.json` (no. 10, 34, 35, 36, 37), by their `apres` and their text; `offset` and `avant` are identical.

### 4. Decoded data of the four slots (verified)

Direct decoding of the BIN, format from `d200-preglages.md` §3: matrices in sign and magnitude bit `0x400`, YCbCr and sectors in sign and magnitude bit `0x200`, curve of 4,096 bytes at `+0x180`.

**Format, for the 4 slots**:
- 48 matrices: no halfword above `0x7FF`, no "negative zero" `0x0400`, **no value in two's complement**; |coefficient| ≤ 1,000 (register 1,023); the 144 rows are worth 512.
- YCbCr: BT.601 (77, 150, 29 / −43, −85, 128 / 128, −107, −21), rows 256, 0, 0: a gray stays gray. Negatives encoded `0x22B`, `0x255`, `0x26B`, `0x215`.
- Sectors: no halfword above `0x3FF`, no `0x0200`, |v| ≤ 317 (register 511).
- Padding `+0x16A-+0x17F`: 22 bytes at 0 everywhere.
- Curves: 4,096 entries, non-decreasing, from their foot to 255.
- No sign of an offset: the row sums (512, 256, 0, 0) would break at the slightest 2-byte shift; the addresses in `tbl_base` (`0x177230`) are `0x177400`, `0x178580`, `0x179700`, `0x17A880`, as in V1; the end is at `0x17B9FF`.

**Chrome** (Softer):
- Daylight matrix (F = 1, sRGB): 980 −577 109 / 27 604 −119 / 84 −291 719, equal to `d200/recettes/etage-v2.json`. Maximum 1,000 (F = 2). Adobe: maximum 739.
- Sectors (b1 / b2 / b3 / b4): diagonal b1 166 to 181, b4 210 to 228; cross terms b2 −8 to −23, b3 −11 to −59. These are the values of `etage-v2.json` × 0.8, rounded.
- Reduced variations: F = 2 at 77.5%, F = 4 at 17.5%.

**Positive** (Vivid):
- Daylight matrix: 980 −269 −199 / −187 980 −281 / −95 46 561, equal to `etage-v2.json`. Maximum 1,000 (F = 4). Adobe: maximum 973.
- Sectors: diagonal b1 306 to 317, b4 276 to 287; cross terms b2 −13 to +10, b3 −11 to 0. Values of `etage-v2.json` × 1.2.
- Reduced variations: F = 2 at 20%, F = 4 at 17.5% (45% in V1).

**FP4** (More vivid): 12 identical matrices, three rows 102, 48, 362 (unchanged); neutral sectors; curve from 6 to 255 (V1: 5 to 255).

**HP5** (Portrait): three rows 81, 24, 407 (unchanged); neutral sectors; curve from **37** to 255 (V1: 7), matte blacks intended by the print (`d200_nb.TIRAGE`, R 1.45, dmax 1.75).

**Tri-X** (`0x3B22DD`, data patch): 4,096 increasing entries, from 0 to 255, 255 reached at entry 3,496 (k = 0.861: 4,095 × k ≈ 3,526). Neighboring bytes (`…59595959` before, `4c4c4d4d` after) identical to the original: no overflow. Instructions of the matrix and of the Y row (`0xD7840-0xD789D`) identical to V1 (121, 65, 255; 128, 128, 0).

### 5. Forbidden areas, free space, code: nothing touched (verified)

- **Identical to the original**: `0xEFBF0-0xEFFFF` (pointers, vectors), `0x9A680-0x9B14A` (update chain), `0x54552-0x54751`, `0x15D284-0x15D483` (CRC table), `0x15C72C-0x15CA63` (flasher), the whole `.data` section `0x15387C-0x15C72B` (flasher tables included), `0x15E008-0x15E107`, `0x16C760-0x16C85F`, `0x16CB18-0x16CC17`, `0x16CAB0-0x16CAFF`, reset `0xDF48A-0xDFAAF`, relay `0x72BC0-0x72C0F`, `0xF0000-0x11FFFF`, `0x1D0000-0x1FFFFF`, PTP table `0x8D164-0x8D3E2`, Nikon's matrix sets, built-in curves and saturation table.
- **Identical to V1**: code `0x177000-0x17716B`, tables `0x177200-0x177365` (signature `PREGLAGES-D200`, mode → slot `ff 00 01 02 03 ff…`, settings `04 01 01 00` × 4), hooks `0xCDFAE` (`9F8C 0017 7000`, then `971C`) and `0x5DA28` (`9F8C 0017 7060`, then `971C`), B&W instructions, French texts, pointer of id 252, text "Positive" at `0x176600`. The emulator's disassembler gives the same 127 instructions on both files (empty diff), without any `:D` form, ending with `RET` at `0x17716A`. The review of V1's code (`d200-v1-relecture.md`, findings 3 and 6, delta D2) therefore holds for V2.
- **Free space**: at `0xFF` in the V2 file: `0x1765EA-0x1765FF`, `0x176612-0x176FFF`, `0x17716C-0x1771FF`, `0x177366-0x1773FF`, `0x17BA00-0x1CFFFF`, and `0x3F72A8-0x40FFFD` (the never-programmed sectors `0x3F8000-0x3FFFFF` are intact). In the original, Nikon ends at `0x1765E9`.
- **Sectors touched** (original → V2): `0x050000`, `0x0C0000`, `0x0D0000`, `0x170000` (24,444 bytes from Nikon), `0x240000`, `0x250000`, `0x3B0000`, `0x400000` (Nikon's CRC). The same 8 as V1, all programmed by every official update.

### 6. Emulator (verified)

- `python3 -B d200/emulateur/d200emu.py --travail <temporary> verifier`: **exit code 0**, 11 trials conform. The combined file it builds from the current recipes has the sha256 **`428473ff…aedbce`**: it is indeed the file reviewed.
  - a: 403 checks; b and b″: 1,738; c and c′: 157; d: 1,781, 0 failures.
  - Counter-tests: b′ 420 failures (the documentation says 422); d′ and d″ 1,218 failures each.
  - Guards: code 2. Stack of `isp_chargerPuce`: 52 bytes instead of 40, released on every call.
- On the file itself: `scenario preglages --firmware d200/build/v2/B2000201.BIN`: code 0, 1,781 checks, 0 failures. `scenario nb-trix --firmware d200/build/v2/B2000201.BIN`: code 0, 1,738 checks (first halfword of the curve `0x0000`, last `0x00FF`).
- **A counter-test of mine**: the same `preglages` scenario played on V1 fails with 812 differences, in the camera matrices (`0x50010022-0x50010032`), the sectors (`0x5001E4xx`) and the curves. The scenario therefore really checks V2's data, not V1's.
- **Limit**: the scenario's expected values are written by `d200_preglages.py scenario` from the same data as the patch. The emulator proves that the code copies this data to the right place, not that the data is sound; that is the purpose of finding 4, done independently on the bytes.

### 7. Risks for the camera and for the rendering

**For the camera: nothing new** (verified on the byte and code side, strong hypothesis on the chip side).
- The data path is V1's: `LDUH`/`STH` loops and `FUN_0005debe`, with no calculation, no index, no jump that depends on a value. An unexpected value can only affect the pixels.
- Envelope the camera has already gone through: sectors up to 384 and cross terms ±181 (probe 1, photos taken), ±88 (probe 3); V2 goes up to 317 and −59. Matrices up to 1,000: like V1 (Chrome V1 also at 1,000). Curves in the same format as V1.
- Code executed at `0x177000`: already done by the camera with V1 and probes 1 to 3, according to their photos (`d200-v1-relecture.md`, U2).
- Only bricking route identified, unchanged: a power cut during writing.

**For the rendering** (calculated, simulator `d200_rendus.rendre` fed with the bytes decoded from the BIN, on `THM_5298.NEF`; preview `apercu-v1-v2.jpg` in the temporary folder):
- Nothing absurd: Chrome cooler and more muted than V1, Positive warmer and more saturated, FP4 and HP5 softer, Tri-X more contrasty. Grays neutral by construction (rows of 512, YCbCr BT.601).
- Positive clips a little more in saturated blacks (1.3% of the pixels with a channel at 0, against 0.2% in V1): effect of the × 1.2.
- Chroma noise gain per matrix row: Chrome 2.32 (V1 2.17), Positive 2.07 (V1 2.08), against 1.84 at most for Nikon's 294 sets. The × 0.8 of Chrome's sectors partly compensates for it. To be looked at at high ISO, without risk for the camera.
- Class 3 fluorescent (F = 4): variation reduced to 17.5% for Chrome and Positive (Positive: 45% in V1). White balance is still done by Nikon, but the color correction for this lighting is almost absent: a possible cast under these tubes.
- This simulator uses the stage model (`d200_etage`) that served for the fit: it does not prove fidelity, only the absence of aberration.

### 8. Color variant: "typed", to be confirmed by Thomas (verified for the bytes; decision not verifiable)

The BIN's sectors are those of `etage-v2.json` × 0.8 (Chrome) and × 1.2 (Positive), that is, `d200_rendus.TYPE`. The recipe ('Chrome and Positive "typed"') and the code (`VARIANTE = 'type'`) say so. `d200-preglages.md` §5.4 still writes "The faithful / typed choice is Thomas's before any build". If Thomas wanted the faithful one, this file is not the right one: the bytes do not change in safety, only in rendering.

### 9. Documentation and procedure (verified)

- `d200-firmware-image.md` §10: "`d200/build/v1/B2000201.BIN` … **Only file to flash**; any other sha256 is outdated". `d200-preglages.md` §2 and §9: same, `bb052a60…`. Searching for `428473`, `build/v2` and `d200-v2` in the project finds only the recipe. Following §10 to the letter would mean checking `bb052a60…` on the card and refusing V2. These three passages must be updated, or at the least `428473ff8f915932327add759fd68dcec6c4c5ae2e0ce7b0c6530403e4aedbce` must be checked on the card at the time of flashing.
- The rest of §10 applies as is: A 2.01 / B 2.01, battery full, return card.
- Going back: V2's update chain is identical to Nikon's. One returns to V1 (`bb052a60…`, already flashed and good) or to the original (`b7cee24d…`) from the same menu. Whatever firmware is in place today (V1 or a probe), its update chain is Nikon's (previous reviews).

### 10. Minor points (no effect on the bytes)

- The note of patch 10 says only "B&W curve trix"; the description of `d200-nb-trix.json` does specify "V2 print" (R 0.75, dmax 2.15).
- `d200-preglages.md` §5.2 gives for V1 daylight matrices (Chrome 923 −407 −4…, Positive 923 −202 −209…) that are not those of the V1 BIN (980 −443 −25… and 950 −220 −218…, those of `d200/recettes/matrices.json`). That table is outdated.
- Counter-test b′: 420 failures, the documentation announces 422.

## What remains a hypothesis

- Accesses to the chip's registers by computed address (not followed).
- The boot loader `0x0F0000-0x11FFFF` (absent from the file).
- A power cut during writing: the only known bricking route.
- The real fidelity of the V2 renderings on the camera (the simulator relies only on the stage model).
