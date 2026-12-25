# D200: firmware B 2.01, image engine, black and white and update

Map of the D200's firmware B (version 2.01, that of Thomas's camera) for data patches as on the D40. Read only: **nothing was flashed**. Each fact is marked *verified* (read in the code or the bytes, at the address given) or *hypothesis*. The addresses are the processor's, with the file loaded at `0x50000`: **offset in the file = address − 0x50000**.

Companions: [`d200-ptp-usb.md`](d200-ptp-usb.md) (what can be set over USB without firmware), `perspectives-d200-xt4-d750.md` §1 (opening the package, comparison with the D40).

## 1. In short

- **Color rendering**: chain camera matrix → curve per channel → YCbCr matrix → 16-sector stage → saturation table, loaded into the image chip (registers `0x5001xxxx`) by `isp_chargerPuce` before each photo. 294 matrix sets, 21 curves. The simulator replays the chain on a NEF: median ΔE2000 of 1.3 to 2.7 against the camera JPEG on six NEFs from "Test D200". Verified.
- **Black and white**: matrix and Y row hard-coded in the code, a curve of 4,096 bytes, no setting. Sepia and cyanotype exist in the code but the interface does not offer them. Verified.
- **Firmware V2 ready in October 2026** (§11): `d200/build/v2/B2000201.BIN`, sha256 `428473ff8f915932327add759fd68dcec6c4c5ae2e0ce7b0c6530403e4aedbce`, reviewed (GO); same entries as V1, Chrome and Positive "typed" with the 16-sector stage, Tri-X, HP5, FP4 with one print per film.
- **Firmware V1 flashed in October 2026** (§10; first shots: `d200/images/2026-10-test-v1/`, each entry applies its rendering, but Chrome and Positive, Tri-X, HP5 and FP4 are too close to one another: `d200-preglages.md` §7): `d200/build/v1/B2000201.BIN`. Normal and Custom keep Nikon's rendering; Softer → **Chrome**, Vivid → **Positive**, More vivid → **FP4**, Portrait → **HP5**, Black-and-white → **Tri-X**; menu names and help in French. 37 patches, verified in the emulator register by register.
- **USB session of October 2026** (library and crankset, 25 shots each, `d200/images/2026-10-seance-*`, `analyse.txt`): simulated B&W faithful (median ΔE2000 0.58 to 0.64); custom curves sent reproduced (1.5 to 1.8); each menu choice associated with its built-in curve (§3). Verified.
- **Update**: same family as the D40 (signature "Q220FirmwareSignature", CRC16 XMODEM, fixed size 0x3C0000), no version check, flasher that rewrites three fixed ranges. What must not be touched is listed in §6. Verified.

## 2. Files and tools

| What | Where |
|---|---|
| Binary B 2.01 (outside the repository, Nikon package opened with `unar`) | `~/Library/Caches/retro-ingenierie-boitiers/firmware/d200-201/B2000201.bin` |
| Ghidra analysis (project, pseudo-C of the whole firmware) | `d200/desassemblage/regenerer.sh <folder outside the repository>`; symbols in [`symboles.tsv`](../desassemblage/symboles.tsv), applied by `D200Setup.java` |
| Pseudo-C of the passages read | [`d200/desassemblage/`](../desassemblage/regenerer.sh): custom curve (`ptp-courbe.c`, `lecteurs-courbe.c`, `expansion-courbe.c`, `courbe-2.c`, `appelant.c`), white balance (`prewb.c`), update (`maj-lot1.c`, `maj-flasheur.c`, `maj-ecrivains.c`, `maj-liaisonA.c`) |
| Simulator | [`d200/outils/d200_simulateur.py`](../outils/d200_simulateur.py): `rendu`, `valider`, `--self-test` |
| Choice of the tables (matrix set, curve, hue, saturation), read in the code in October | [`d200-choix-des-tables.md`](d200-choix-des-tables.md) |
| Emulator by function calls (record placed in RAM, chip registers read back) | [`d200/emulateur/README.md`](../emulateur/README.md): `python3 d200/emulateur/d200emu.py verifier` |
| Color renderings in the D200's format, titled contact sheet | [`d200/outils/d200_rendus.py`](../outils/d200_rendus.py): `recette`, `planche`, `--self-test`; figure |
| Film B&W patches | [`d200/outils/d200_nb.py`](../outils/d200_nb.py): `patch <film>`, `planche <nef> <output>`, `--self-test`; JSON in `d200/patchs/d200-nb-{trix,hp5,fp4}.json` |
| Calibration session over USB | [`d200/outils/d200_seance.py`](../outils/d200_seance.py): `plan <folder>`, `analyser <folder>`; shooting: [`d200/outils/d200_seance.swift`](../outils/d200_seance.swift) `<folder> [--depuis N]` |
| Building the file to flash | `python3 d40/patch.py d200/patchs/d200-nb-trix.json --sortie <folder>` (`"firmware": "D200B"`, sha256 of the original checked, CRC recomputed) |

## 3. Image engine (color)

| Stage | Data | Status |
|---|---|---|
| Loading | `isp_chargerPuce` (`0x5D716`) copies the shooting record to the registers `0x5001xxxx` (the D40 uses `0x4001xxxx`), then the three curves | verified |
| Camera matrix | 3×3, ×512, sign and magnitude on 11 bits; table of **294 sets** at `0x384BF8` (24 halfwords per set: camera 9, YCbCr 9, 6 others); sets 126 to 209 empty; number of the set chosen in `FUN_000d57e6` (variable `0x97BE0A14`) | verified |
| Tone curve | a table of 4,096 entries per channel (12-bit linear input, 8-bit output), copied to `0x50018400`, `0x5001A400`, `0x5001C400`; **21 built-in curves** at `0x3884D8`, 256 16-bit thresholds each, expanded by `FUN_0005df82`; number = 7 × group + step (`FUN_000d3ee6`); custom curve: §5 of [`d200-ptp-usb.md`](d200-ptp-usb.md) | verified |
| YCbCr matrix | 3×3, ×256 (Y, Cb, Cr), same set as the camera matrix | verified |
| 16 hue sectors | 4 blocks of 16 halfwords copied to `0x5001E400`, `E420`, `E440`, `E460` from the record (offsets `0x39A` to `0x419`); tables at `0x38B6C0` (0x50 halfwords per set) | verified (copy); **format and map verified by three probes** in October: 2×2 matrix `[b1 b2 ; b3 b4]/256` on (Cb, Cr), 16 nodes every 22.5°, interpolated (`d200-preglages.md` §7, `d200/outils/d200_etage.py`) |
| Saturation | table at `0x5001EC00` | verified (address); format: hypothesis |

**What each setting does** (October 2026 session, `d200_seance.py analyser`, two scenes):

| Setting | Built-in curve (library, crankset) | Matrix set | (Cb, Cr) relative to the reference Custom |
|---|---|---|---|
| Normal, Portrait | 2, 1 (Tone compensation Auto: the step follows the scene) | 9, 11 | — |
| Softer; Custom tone Less contrast | 0, 0 | 11, 12 | — |
| Reference Custom (tone Normal, mode I, saturation Normal) | 3, 3 | 8, 9 | reference |
| Custom tone More contrast | 6, 6 | 21, 7 | unchanged |
| Color mode II (Adobe RGB) | 10, 10 | 66, 52 | scale 0.69 and 0.81 (encoded Adobe RGB) |
| Color mode III; Vivid | 17, 17 | 93, 94; 19, 97 | rotation +6 to +7°, scale 1.09 |
| More vivid | 20, 20 | 15, 93 | — |
| Saturation Moderate, Enhanced | 3, 3 | 72, 7; 26, 12 | scale 0.82 to 0.84; 1.16 to 1.21 |
| Hue −9, −6, −3, +3, +6, +9 | 3 | unrelated | rotation −5.3 / −2.7 / −0.5 / +3.7 / +5.3 / +6.4° (library); −7.8 / −4.9 / −2.4 / +1.0 / +2.9 / +4.3° (crankset), scale 0.96 to 1.01 |

- **Curves**: stable from one scene to another and consistent with "number = 7 × group + step": group = color mode (I: 0 to 6, II: 7 to 13, III: 14 to 20), step 0 = Less contrast, 3 = Normal, 6 = More contrast, 1 and 2 for Auto. Verified.
- **Matrix sets**: **set = 42 × E + 7 × F + (6 − K)**, E = color class (mode I, II, III, and Adobe RGB variants), F = lighting family (depending on the white balance: warm, medium, cool, two classes of fluorescent, flash), K = curve number modulo 7; E = 3 and 4 never produced (sets 126 to 209 empty). The presets Normal, Softer, Vivid, More vivid and Portrait are only Customs set in advance (`FUN_000ce4fa`): **no table belongs to a single preset**. The set of the fit changes from one scene to another because Auto tone chooses its step according to the scene and because the fit has neither saturation nor hue at its disposal. Details: [`d200-choix-des-tables.md`](d200-choix-des-tables.md). Verified (code; translation of the tree replayed on 8,918 cases).
- **Hue**: `FUN_000d846a` rotates the Cb and Cr rows of the YCbCr matrix already chosen (table of 7 rotations at `0x388318`: −7.2 / −4.5 / −2.1 / 0 / +1.9 / +3.55 / +5.0°), only in Custom; neither set nor sector touched. The angles measured on the JPEGs (about 0.6° per menu degree, offset depending on the scene) agree with it. Verified (code and measurement).
- **Saturation**: one column out of 48 of the 1,024 × 48 table at `0x3A62DD`, copied to `0x5001EC00` (`FUN_000dd1ca`); Normal, Moderate (plateau 0.84), Enhanced (up to ×1.30), Auto depending on the scene. Verified.
- **Factory custom curve** (`0x17329C`): sent as it is in Custom, it **does not equal** the Normal curve (3): darker in the shadows and the midtones (output 89 against 104 at a quarter of the input, 139 against 151 at half). Verified (shot 20: ΔE2000 1.80 with the curve sent, 4.57 with curve 3).

**Simulator** (`d200_simulateur.py valider`): for each NEF, LibRaw gives the camera RGB balanced by the camera's white balance; the best curve and the best matrix set are searched for, then compared with the camera JPEG embedded in the NEF: **median ΔE2000 1.29 to 2.71** on the six NEFs from "Test D200" (uniform blocks). Not simulated: sectors, saturation, sharpening, noise. Verified.

## 4. Black and white

Chosen when the Optimize image mode is 6 (bits 1 to 4 of byte `0x4D` of the record).

| Item | Where | Original value | Status |
|---|---|---|---|
| B&W camera matrix | `LDI` instructions in `FUN_000d57e6`, `0xD7840` to `0xD7880` | (744, −223, −9; −41, 656, −103; −23, −7, 542) / 512 | verified |
| Y row | `LDI:8` at `0xD7888`, `0xD7892`, `0xD789C` | (76, 151, 29) / 256; Cb = Cr = 0 | verified |
| Curve | `0x3B22DD`, 4,096 bytes, **the same on R, G, B**; only reference: `FUN_000dcf50` (`0xDCF52`), called only by `isp_chargerPuce` | Nikon B&W curve | verified |
| Variant | byte `0x4E` of the record, bits 6-7, translated by table `0x162978` = (0, 1, 2, 0): 0 = B&W, 1 = sepia (tables `0x39DB30`, `0x39EB30`, `0x39FB30`), 2 = cyanotype (`0x3A2CCB`, `0x3A3CCB`, `0x3A4CCB`) | always 0 from the menus | verified (code) |

Sepia or cyanotype toning is reachable only on the path that reprocesses a NEF (`FUN_00061ea0`, `0x622D8`); the camera's menus do not offer it (manual p. 45). A patch that opened it up at capture would also touch the YCbCr matrix (Cb, Cr): not studied. Hypothesis.

## 5. "B&W film" patch (Tri-X, HP5, FP4)

**Principle** (the same as the D40's film renderings): gray = curve(film) applied to a weighted sum of the camera RGB that reproduces the film's spectral sensitivity.

1. **Weighting**: `films_nb.poids` fits (R, G, B) of the balanced camera RGB to reproduce the film's response on natural reflectances, under D65, with the D200's spectral sensitivities (camspec, Jiang et al. 2013). Weights ≥ 0, sum 1.
2. **Matrix**: rows 0 and 1 of the B&W camera matrix = k × weighting × 512. Three of the six coefficients are loaded by `LDI:8` followed by `EXTSB` (sign extension, range −128 to 127): the `EXTSB` is replaced by `NOP` to obtain 0 to 255. k brings the largest coefficient to 255.
3. **Y row** = (128, 128, 0) / 256: Y = R′ = G′, the blue channel drops out of the calculation.
4. **Curve**: `films_nb.courbe` (film, then print on grade 2 paper), middle gray aligned with that of the original Nikon B&W, input divided by k.

| Film | R, G, B weighting | Median difference to the film | k | Coefficients written |
|---|---|---|---|---|
| Tri-X | 0.274; 0.148; 0.578 | 4.3% | 0.861 | 121, 65, 255 |
| HP5 | 0.158; 0.048; 0.794 | 5.3% | 0.627 | 51, 15, 255 |
| FP4 | 0.199; 0.095; 0.706 | 3.8% | 0.705 | 72, 34, 255 |

**Patch**: 10 replacements of equal length (6 matrix instructions, 3 for the Y row, the curve), about 4,000 bytes changed with the CRC. All in the ranges rewritten by the update and outside the update chain (§6). `d200_nb.py --self-test` reads back the original instructions, applies the Tri-X patch and checks the rows obtained. Verified.

**Simulated renderings** on the six NEFs from "Test D200" (left to right: Nikon B&W, Tri-X, HP5, FP4):

!Nikon B&W, Tri-X, HP5, FP4

Foliage darkens (films more sensitive to blue than to green), the shadows close up in HP5, FP4 has the softest shoulder.

**Limits**:
- The simulated B&W is **validated** on the camera's B&W JPEGs (October session, two scenes, start and end of the batch): median ΔE2000 0.58 to 0.64, 90th percentile 3.0 to 5.5. Tools: [`d200/outils/d200_seance.py`](../outils/d200_seance.py) (plan) and [`d200/outils/d200_seance.swift`](../outils/d200_seance.swift) (shooting), 25 shots per scene on a tripod, library and crankset as for the D750: the 7 Optimize image choices, the steps of Custom (tone, color mode, saturation, hue from −9 to +9 for the 16-sector stage), 5 custom curves (factory, linear, Classic Chrome, Hasselblad, Positive), B&W at the start and at the end; starting settings and curve restored and read back at the end. Session done in October (`d200/images/2026-10-seance-*`); analysis: `d200_seance.py analyser <folder>` (B&W, color, custom curves, hue), results in §3.
- `NOP` in place of `EXTSB`: each coefficient follows the same pattern, `LDI` to R0, `EXTSB R0` for the negatives, then `ST R0` into a word of RAM (`0x97BE09F0` + 4 n for the matrix, `0x97BE09CC` and following for the Y row); the `EXTSB` serves only the value stored right after. Verified (bytes `0xD783A`–`0xD78AE`). Conversion to the registers (`FUN_000d93a6`): sign and magnitude, bit 0x400 for the camera matrix, 0x200 for Y, Cb, Cr, positive value stored as is. **Replayed in the emulator in October**: the Tri-X patch arrives in the registers (`0x50010022` = 0x79, 0x41, 0xFF twice then the original 3rd row; `0x50010034` = 0x80, 0x80, 0) and each of the six coefficients swept from 0 to 255 gives v in the register; with the original `EXTSB`, 255 would have given −1/512. No ceiling on positive values: a coefficient beyond 1,023 would fall on the sign bit without warning. Verified (emulator, `d200/emulateur/README.md`).
- The patch replaces Nikon's B&W: to keep both, another entry would have to be diverted (sepia, or an unused built-in curve). Not studied.

## 6. Update and flasher

Read in October 2026 in the installed firmware (it is the one that checks and flashes the new file). Pseudo-C: `d200/desassemblage/maj-*.c`. Verified unless stated otherwise.

**Chain**:
- Search at the root of the card (`0x9A680`, traversal `0x9B0B0`, case ignored): `B200????.BIN`, otherwise `A200????.BIN`, otherwise `_WT3????.BIN` (WT-3 transmitter). The first one found wins. Started from the Version screen of the Setup menu.
- Checks on B (`0x9ACAC`): size **exactly 0x3C0000**; word at `0xEFBF4` → 32 bytes compared with the signature of the running firmware ("Q220FirmwareSignature", zero included); pointer `0xEFBF0` → 9 bytes of version, **for display only**: an equal or older version passes.
- Checks on A (`0x9AD1E`): size 0x40000 or 0x40002, version at offset 0x200, no signature.
- Execution (`0x9A9FC`): file loaded into RAM at `0x90000000`, **CRC16 XMODEM over the whole file = 0** (`0x54552`, table `0x15D284`); command `0x27` to processor A, which must answer `0x28`; backup of the settings; jump to the flasher in RAM.

**Flasher** (copied at startup from `0x15C72C` to RAM `0x9798CFB0`, 0x338 bytes): AMD-type flash, 64 KB sectors (8 KB in `0x3F0000`–`0x3FFFFF`), erase verified then write read back, fixed sequence restarted up to 3 times:
1. erases `0x0E0000`–`0x0EFFFF` (vectors, signature and version pointers), then `0x050000`–`0x0DFFFF`, `0x120000`–`0x1CFFFF`, `0x200000`–`0x40FFFF`;
2. writes `0x120000`–`0x1CFFFF`, then `0x200000`–`0x40FFFF`, then **last** `0x050000`–`0x0EFFFF`.

**Never written by the update**: `0x0F0000`–`0x11FFFF` (boot loader, strong hypothesis), `0x1D0000`–`0x1FFFFF` (settings log in two copies at `0x1D0000` and `0x1E0000`, factory configuration "Q220" at `0x1F0000`), beyond `0x410000` (second log, factory settings `SYSTEMFIXADJUST` at `0x430000`). The file's bytes in these ranges count in the CRC but are not flashed. The flasher is also used for each backup of the settings.

**Free space really flashed**: `0x0E3600`–`0x0EFBEF` (≈ 50 KB), `0x1765EA`–`0x1CFFFF` (≈ 358 KB), `0x3F72A8`–`0x3F7FFF` (3 KB) and `0x400000`–`0x40FFFD` (≈ 64 KB, a sector that carries only the CRC). **To be avoided**: `0x3F8000`–`0x3FFFFF`, four 8 KB sectors where Nikon writes no byte. They are erased at each update but never programmed, and nothing proves that they can be programmed: the WP# pin of the chip can lock the top two, and the flasher would then fail after having erased the main code (October review, [`d200-v1-relecture.md`](d200-v1-relecture.md), finding 1). Bytes from Nikon per 8 KB sector, from `0x3F0000` to `0x3FE000`: 8,150, 8,144, 8,140, 4,746, then 0, 0, 0, 0.

**Rules for a modified B** (checked by `d40/patch.py`: size, original, CRC, and since October points 3 to 5 and the rewritten ranges, `controler_d200`):
1. Name `B2000201.BIN` at the root of the card, the only `B200….BIN` file.
2. Size 3,932,160 bytes; CRC16 XMODEM = 0, big-endian CRC at the end.
3. Touch neither `0xEFBF0`–`0xEFFFF` (pointers, vectors), nor the signature, nor characters 4, 6 and 7 of the version (sent to processor A at startup, command `0x10`; use on the A side not read).
4. Touch neither the update chain (`0x9A680`–`0x9B14A`, `0x54552`, `0x15D284`), nor the flasher (`0x15C72C`–`0x15CA63`), nor its tables (`0x1538CC`, `0x1538EC`, data section `0x15387C`), nor the table of commands to A (`0x15E008`), nor the log pointers (`0x16C760`, `0x16CB18`).
5. Write only in a sector that already carries at least one byte from Nikon (64 KB sectors, 8 KB in `0x3F0000`–`0x3FFFFF`): those are programmed at each official update.

**The risk**: a B that breaks this chain prevents any later update, including the return to Nikon's firmware; only the loader, not read, would remain. The B&W patch touches none of these areas (instructions `0xD7840`–`0xD78A0`, table `0x3B22DD`–`0x3B32DC`).

## 7. Before a flash (only on Thomas's go)

1. ~~Validate the simulator's B&W on a real B&W JPEG from the D200~~: done in October (§5).
2. ~~Replay the patched `FUN_000d57e6` and `isp_chargerPuce` in an FR emulator~~: done in October for B&W (`d200emu.py verifier`, code 0).
3. Rename the menu entries: **patch ready** `d200/patchs/d200-noms.json` (19 patches, 400 bytes, built by `d200/outils/d200_textes.py renommer d200/patchs/d200-noms-entree.json --repointer --zone 0x176600`): in French, Moins nette → Chrome, Saturée → Positive (longer text, placed at `0x176600`, table pointer changed), Plus saturée → FP4, Portrait → HP5, Noir et blanc → Tri-X, and their help lines; Normale and Personnalisée unchanged (Thomas's choice in October). Other languages unchanged. Appearance on screen: not seen (§9).
4. Code of the presets verified in the emulator (`d200emu.py verifier`, 11 trials): done in October.
5. Flash `d200/build/v1/B2000201.BIN` alone (A does not change), on Thomas's go: procedure and going back in §10.

## 8. What remains uncertain

- The loader `0x0F0000`–`0x11FFFF`: does it check the signature before starting? Not read.
- What processor A does with the version characters received at startup.
- Exact meaning of the four blocks of 16 sectors and format of the saturation table.
- Meaning of the lighting classes `e40`, of the flag of byte `0xA1` (flash?), of the scene metering `e48` ([`d200-choix-des-tables.md`](d200-choix-des-tables.md) §7).
- Does the chip read bit 0x400 or 0x200 as a sign (consistent with the simulator, not read in the hardware).

## 9. Menu texts

Read in October 2026 in B 2.01 (bytes and Ghidra pseudo-C), nothing is flashed. Tool: [`d200/outils/d200_textes.py`](../outils/d200_textes.py) (`langues`, `chercher`, `lister`, `id`, `optimiser`, `renommer`, `--self-test`). *Verified* = read in the code or the bytes, at the address given; *hypothesis* = deduced, not read. Processor addresses (offset in the file = address minus `0x50000`).

### 9.1 In short

- The texts of 13 languages are in 13 tables of 2395 pointers. The text identifier is the index in the table, the same in all the languages. There is **no single resolving function**: everywhere the code reads `*(u32 *)(0x9799112C + 4 × identifier)`. Verified.
- The strings of a language follow one another **without gaps**, in the reverse order of the identifiers: string i occupies exactly from its pointer to the pointer of string i-1. The available space is therefore the length of the current string, `0xFFFF` included. Verified on the 13 × 2395 strings (`--self-test`).
- A shorter name ends earlier. A longer name **is possible**: the text is written in a free area and the table's pointer is changed (the 364 strings concerned have no other reference in the binary). Verified (bytes); effect on screen not tested.
- The 7 Optimize image names are identifiers 214, 251, 252, 253, 217, 221, 254; their help occupies identifiers 506 to 522. Other copies of the name: pictograms (bitmaps) and three families of 8-bit ASCII strings (§9.5).
- Space in French (characters, terminator deducted): Normale 7, Moins nette 11, Saturée 7, Plus saturée 12, Portrait 8, Personnalisée 13, Noir et blanc 13. Width: see §9.6.

### 9.2 How the firmware finds a string

| Item | Where and how | Status |
|---|---|---|
| Language tables | 13 tables of 2395 big-endian 32-bit pointers (table below) | verified |
| Identifier | index 0 to 2394; same text in the 13 languages (254 = "Noir et blanc" in French, "Black-and-white" in English, etc.) | verified |
| Storage of the strings | right after the table, reverse order of the identifiers, contiguous: string i goes from pointer i to pointer i-1; the highest (id 0) ends at the start of the next table, to within 2 bytes | verified |
| Format of a string | big-endian 16-bit words, end `0xFFFF` (counted in the space) | verified |
| Choice of the language | `FUN_001389E4` (`0x1389E4`) reads bits 3 to 6 of byte `0x9799106A` (0 to 12) and stores the address of the table in the RAM word `0x9799112C`; unknown value = English | verified |
| Resolving an identifier | no function: `*(u32 *)(0x9799112C + 4 × id)` is written inline at each call (more than 100 places), then the pointer goes to the text drawer `FUN_00085224` (`0x85224`, draws until `0xFFFF`) or to the width calculation `FUN_00085D68` (`0x85D68`) | verified |
| Menu line | `FUN_00143DA4` (`0x143DA4`): icon = word +0 of the entry, label = identifier at word +2; an identifier of `0xE001` or more calls a function from table `0x17165C` (computed text) | verified |
| Title and subtitle of a screen | `FUN_0014321C` (`0x14321C`): identifiers at words 12 and 13 of the menu header | verified |
| Copy of the strings in RAM | none: the ROM table's pointer is read at each display | verified (drawer and width read the pointer received) |

| Code | Selector | Language | Pointer table | Strings | Status of the language |
|---|---|---|---|---|---|
| de | 0 | German | `0x21F3D0`-`0x22193B` | `0x22193C`-`0x233F05` | verified (text) |
| en | 1 | English | `0x233F08`-`0x236473` | `0x236474`-`0x2465FF` | verified |
| es | 2 | Spanish | `0x29A504`-`0x29CA6F` | `0x29CA70`-`0x2AE357` | verified |
| **fr** | **3** | **French** | **`0x246600`-`0x248B6B`** | **`0x248B6C`-`0x25ABD7`** | verified (text); selector 3 for Thomas's camera: deduced |
| it | 4 | Italian | `0x26661C`-`0x268B87` | `0x268B88`-`0x27A503` | verified |
| nl | 5 | Dutch | `0x286548`-`0x288AB3` | `0x288AB4`-`0x29A503` | verified |
| pt | 6 | Portuguese | `0x35D894`-`0x35FDFF` | `0x35FE00`-`0x3713F9` | verified |
| ru | 7 | Russian | `0x341708`-`0x343C73` | `0x343C74`-`0x35400B` | verified (Cyrillic readable) |
| sv | 8 | Swedish | `0x20D188`-`0x20F6F3` | `0x20F6F4`-`0x21F3CF` | verified |
| zh1 | 9 | Chinese | `0x35400C`-`0x356577` | `0x356578`-`0x35D893` | hypothesis (language deduced from the one-character "yes/no") |
| zh2 | 10 | Chinese | `0x3713FC`-`0x373967` | `0x373968`-`0x37ACD5` | hypothesis (simplified or traditional: not distinguished) |
| ja | 11 | Japanese | `0x27A504`-`0x27CA6F` | `0x27CA70`-`0x286545` | hypothesis ("yes/no" of 2 and 3 characters) |
| ko | 12 | Korean | `0x25ABD8`-`0x25D143` | `0x25D144`-`0x26661B` | hypothesis ("yes/no" of 1 and 3 characters) |

The pointer cell of identifier i in language L is `base(L) + 4 × i` (French: `0x246600 + 4 × i`).

### 9.3 Character encoding

| Character | 16-bit code | Status |
|---|---|---|
| Space, punctuation, ASCII letters | `0x200` + ASCII code (`0x220` space to `0x27E`); proportional menu font | verified |
| Digits 0 to 9 | `0x230` to `0x239` ("3872x2592/10,0M", "2500 K") | verified |
| Accented lowercase letters | `0x280` à, `0x281` á, `0x282` â, `0x283` ã, `0x284` ä, `0x285` ç, `0x286` è, `0x287` é, `0x288` ê, `0x289` ë, `0x28A` ò, `0x28B` ó, `0x28C` ô, `0x28D` õ, `0x28E` ö, `0x28F` ù, `0x290` ú, `0x291` û, `0x292` ü, `0x293` í, `0x294` å, `0x295` î, `0x296` ì | verified (words read in the 8 Latin languages) |
| Others | `0x297` ï, `0x298` ≈ | hypothesis (shape of the glyph only) |
| Accented uppercase letters | `0x201` À, `0x202` Á, `0x203` Â, `0x204` Ã, `0x205` Ä, `0x206` Ç, `0x207` È, `0x208` É, `0x209` Ê, `0x20A` Ë, `0x20C` Ó, `0x20E` Õ, `0x20F` Ö, `0x211` Ú, `0x213` Ü, `0x219` Í, `0x21B` Å, `0x21F` Ñ | verified (words read); `0x20B` Ò, `0x20D` Ô, `0x210` Ù, `0x212` Û: hypothesis (shape) |
| Miscellaneous | `0x214` ß, `0x215` Ø, `0x216` ñ, `0x217` ¡, `0x218` ¿, `0x21A` º | verified ("Weißabgleich", "Ø10mm", "Español", "N° version") |
| Cyrillic | uppercase `0x2A0` + rank (А to Я, Ё in 6th place), lowercase `0x2D0` + rank | verified ("Нормальный", "Мягче") |
| Fixed font | code below `0x100`: raw ASCII, advance 11 px (the ":" of the help lines, titles 0 to 3); the accents of this font are not recorded | verified (drawer); accents: not read |
| Pictograms | `0xF001` to `0xFEFF`: table `0x2AE598` (rows, columns, tile); `0xFF0D` to `0xFF41`: another drawer (`FUN_00087508`) | verified (calls); meaning of the `0xFFxx`: hypothesis |
| Chinese, Japanese, Korean | codes `0x0300` to `0x0F7F`: tiles of separate fonts (advance 21 px) | verified (codes), characters not decoded |

Menu font: glyph of 40 × 40 buffer dots (20 screen units, screen of 320 × 240 units) at `0x3219F8 + 200 × (code & 0xFF)`, 5 bytes per row, most significant bit on the left; advance of each glyph in the table of 256 words `0x2AE398` (for example space 5, `i` 7, `e` 11, `m` 17, `W` 19). Verified (reading of `FUN_00085224`, `FUN_00085D68` and rendering of the glyphs).

### 9.4 Optimize image: the 7 entries

**Structure** (verified): the choice menu is copied to RAM at `0x9798A428`; its 7 entries of 20 bytes are in ROM at `0x159BE0 + 0x14 × k` (RAM `0x9798A464`, ROM to RAM offset `0x97830884`). Fields of an entry: +0 icon, +2 label, +4 = 1, +8 text of the hint to the right of the highlighted line (9 = "OK", 8 = arrow alone for Custom, `0xD` = empty), +A attributes (3), +C first help identifier (`0x1FA`), +E number of help lines (21; 0 for black and white), +0x10 action (`0x13CBBC` for the 7). The action stores the rank of the entry (0 Normal, 1 Softer, 2 Vivid, 3 More vivid, 4 Portrait, 5 Custom, 6 B&W) in bits 1 to 4 of byte `0x97991159 + 0x5A × shooting menu bank`; `FUN_0013CB90` reads it back to place the highlight.

**Labels in French** (the table is that of Thomas's camera):

| Entry (English) | Menu entry | Id | Pointer cell | String | Bytes | Max characters | Width | Text | Status |
|---|---|---|---|---|---|---|---|---|---|
| Normal | `0x159BE0` | 214 (`0xD6`) | `0x246958` | `0x259598` | 16 | 7 | 77 px | Normale | verified |
| Softer | `0x159BF4` | 251 (`0xFB`) | `0x2469EC` | `0x259292` | 24 | 11 | 112 px | Moins nette | verified |
| Vivid | `0x159C08` | 252 (`0xFC`) | `0x2469F0` | `0x259282` | 16 | 7 | 70 px | Saturée | verified |
| More vivid | `0x159C1C` | 253 (`0xFD`) | `0x2469F4` | `0x259268` | 26 | 12 | 111 px | Plus saturée | verified |
| Portrait | `0x159C30` | 217 (`0xD9`) | `0x246964` | `0x25955A` | 18 | 8 | 70 px | Portrait | verified |
| Custom | `0x159C44` | 221 (`0xDD`) | `0x246974` | `0x2594F2` | 28 | 13 | 127 px | Personnalisée | verified |
| Black-and-white | `0x159C58` | 254 (`0xFE`) | `0x2469F8` | `0x25924C` | 28 | 13 | 117 px | Noir et blanc | verified |

**Labels in the 13 languages**: address of the string and, in parentheses, the number of characters the space allows (terminator already deducted). Command: `d200_textes.py optimiser --langue toutes`. Verified.

| Language | Normal | Softer | Vivid | More vivid | Portrait | Custom | Black-and-white |
|---|---|---|---|---|---|---|---|
| de | `0x232912` (6) Normal | `0x23261E` (7) Weicher | `0x23260C` (8) Brillant | `0x2325FA` (8) Intensiv | `0x2328DC` (7) Porträt | `0x232888` (17) Benutzerdefiniert | `0x2325E2` (11) Schwarzweiß |
| en | `0x245256` (6) | `0x244FE6` (6) | `0x244FDA` (5) | `0x244FC4` (10) | `0x245226` (8) | `0x2451EC` (6) | `0x244FA4` (15) |
| es | `0x2ACCF6` (6) | `0x2ACA48` (5) Suave | `0x2ACA3A` (6) Vívida | `0x2ACA24` (10) Más vívida | `0x2ACCCA` (7) Retrato | `0x2ACC7C` (13) Personalizado | `0x2ACA06` (14) Blanco y negro |
| **fr** | `0x259598` (7) | `0x259292` (11) | `0x259282` (7) | `0x259268` (12) | `0x25955A` (8) | `0x2594F2` (13) | `0x25924C` (13) |
| it | `0x278F5A` (7) Normale | `0x278CC0` (4) Soft | `0x278CB2` (6) Satura | `0x278C9C` (10) Più satura | `0x278F20` (8) Ritratto | `0x278ED2` (14) Personalizzata | `0x278C80` (13) Bianco & Nero |
| nl | `0x298F80` (7) Normaal | `0x298CEE` (7) Zachter | `0x298CDC` (8) Levendig | `0x298CBE` (14) Extra levendig | `0x298F4C` (7) Portret | `0x298F0C` (5) Eigen | `0x298CAA` (9) Zwart-wit |
| pt | `0x36FD80` (6) Normal | `0x36FABA` (5) Suave | `0x36FAAA` (7) Vividez | `0x36FA90` (12) Mais vividez | `0x36FD4C` (7) Retrato | `0x36FCFE` (13) Personalizada | `0x36FA72` (14) Preto e Branco |
| ru | `0x352AF8` (10) | `0x352822` (5) | `0x352816` (5) | `0x352804` (8) | `0x352ABC` (7) | `0x352A68` (13) | `0x3527EC` (11) |
| sv | `0x21E0FE` (6) Normal | `0x21DE86` (7) Mjukare | `0x21DE74` (8) Intensiv | `0x21DE54` (15) Extra förstärkt | `0x21E0C8` (8) Porträtt | `0x21E090` (4) Egen | `0x21DE40` (9) Svartvitt |
| zh1 | `0x35CF60` (2) | `0x35CE5C` (2) | `0x35CE56` (2) | `0x35CE4E` (3) | `0x35CF48` (4) | `0x35CF22` (6) | `0x35CE48` (2) |
| zh2 | `0x37A3AA` (2) | `0x37A2AC` (2) | `0x37A2A6` (2) | `0x37A29C` (4) | `0x37A396` (2) | `0x37A374` (4) | `0x37A296` (2) |
| ja | `0x2859A2` (2) | `0x285834` (4) | `0x28582A` (4) | `0x28581C` (6) | `0x285980` (6) | `0x28594A` (6) | `0x285816` (2) |
| ko | `0x265B26` (2) | `0x2659E2` (4) | `0x2659D8` (4) | `0x2659C8` (7) | `0x265B0C` (2) | `0x265AE0` (6) | `0x2659C2` (2) |

**Help lines** (the menu's help button; same identifiers in all the languages, addresses through `optimiser --langue toutes`). The name is at the start of the first line of each paragraph, followed by the ":" of the fixed font. Black and white has no help (number of lines 0). The 21 lines `0x1FA` to `0x20E` form a single page; identifiers 523 to 526 are empty. The addresses below are those of the French. Verified (text and addresses); the role "one page of 21 lines displayed for the whole menu" comes from fields +C and +E of the entries, the function that draws the help has not been read: hypothesis.

| Id | Cell | String | Bytes | Max char. | Width | French text | Entry |
|---|---|---|---|---|---|---|---|
| 506 | `0x246DE8` | `0x257E3A` | 46 | 22 | 223 px | Normale`:` convient pour | Normal |
| 507 | `0x246DEC` | `0x257E0C` | 46 | 22 | 192 px | des sujets très variés | Normal |
| 508 | `0x246DF0` | `0x257DDA` | 50 | 24 | 228 px | Moins nette`:` adoucit les | Softer |
| 509 | `0x246DF4` | `0x257DA8` | 50 | 24 | 219 px | contours et le contraste | Softer |
| 510 | `0x246DF8` | `0x257D84` | 36 | 17 | 179 px | Saturée`:` augmente | Vivid |
| 511 | `0x246DFC` | `0x257D5C` | 40 | 19 | 158 px | le contraste et la | Vivid |
| 512 | `0x246E00` | `0x257D32` | 42 | 20 | 185 px | saturation pour des | Vivid |
| 513 | `0x246E04` | `0x257D02` | 48 | 23 | 209 px | images nettes et vives. | Vivid |
| 514 | `0x246E08` | `0x257CD4` | 46 | 22 | 220 px | Plus saturée`:` augmente | More vivid |
| 515 | `0x246E0C` | `0x257CA4` | 48 | 23 | 210 px | contraste et saturation | More vivid |
| 516 | `0x246E10` | `0x257C76` | 46 | 22 | 218 px | pour des images encore | More vivid |
| 517 | `0x246E14` | `0x257C44` | 50 | 24 | 208 px | plus nettes, plus vives. | More vivid |
| 518 | `0x246E18` | `0x257C12` | 50 | 24 | 225 px | Portrait`:` contraste doux | Portrait |
| 519 | `0x246E1C` | `0x257BE0` | 50 | 24 | 215 px | pour portraits naturels, | Portrait |
| 520 | `0x246E20` | `0x257BB0` | 48 | 23 | 206 px | effet trois dimensions. | Portrait |
| 521 | `0x246E24` | `0x257B82` | 46 | 22 | 213 px | Personnalisée`:` réglage | Custom |
| 522 | `0x246E28` | `0x257B50` | 50 | 24 | 224 px | personnalisé des teintes | Custom |

The ":" is the character `0x3A` of the fixed font (notation `` `: `` in the tool), not the `0x23A` of the proportional font.

**Other copies of the same word or of the same string** (what must be neither confused nor forgotten):

| Id | Role | French | English | Status |
|---|---|---|---|---|
| 221 | label of the Custom entry (`0x159C44`) **and** subtitle of the Custom screen (menu header `0x156850`, words `00D5 00DD`: title "Optimisation image", subtitle "Personnalisée"): a single string for both | `0x2594F2` | `0x2451EC` | verified |
| 236 | label "Personnalisée" of Tone compensation (entry `0x156760`): another option, another identifier | `0x259394` | `0x2450DC` | verified |
| 540 | help line of Tone compensation ("L'option "Personnalisée"...") | `0x257988` | `0x2438D2` | verified (text), role: hypothesis |
| 248 | "Noir et blanc" of the Monochrome menu (`0x156544`: Black-and-white, Sepia, Cyanotype); no pointer in the binary points to this menu (RAM structure `0x97986D8C`): it is not reachable | `0x2592B8` | `0x245014` | verified (entry); unreachable: strong hypothesis |
| 213 | title "Optimisation image" (choice screen and header of the submenus): not one of the 7 | `0x2595A8` | `0x245264` | verified |
| 225, 233, 243 | "Normale" of sharpening, tone and saturation | | | verified: not to be renamed |
| 215, 216, 218, 219, 220 | Plus saturée, High Key, Couleurs chaudes, Artistique, Naturelle: labels from another generation of menus; no menu entry references them (scan of the entries) | | | verified |

### 9.5 Abbreviations, pictograms and ASCII strings

| Where the name or its abbreviation is displayed | What | Status |
|---|---|---|
| Control panels (top, rear) | segment LCDs: no Optimize image text. The viewfinder has only the B&W indicator (manual p. 6) | verified (manual) |
| Shooting menu (first-level list) | the line "Optimisation image" **takes the icon of the current choice** (entry 4 of the RAM table `0x9798A7E4` filled by `FUN_0013ADE0` from the icon of the entry chosen); no text | verified |
| Optimize image list | column of icons to the left of the labels (x = 44) | verified |
| Page 2 of the playback data | line "DEVELOPMENT :" = ASCII string of **family B** below, **in English whatever the language** | verified (code) |
| JPEG and NEF files | Nikon tag "ImageOptimization" (tag `0x00A9`), **families A and C** below | writing and reading verified (tag tables `0x16E374` and `0x16B694`); name of the tag: hypothesis |

**Pictograms** (bitmaps, not text; shared by all the languages). Each is made of 2 tiles of 40 × 40 dots (200 bytes): the camera on the left, the letters on the right. Verified (rendering of the tiles); letters read on the rendering.

| Entry | Code | Entry of table `0x2AE598` | Font | Tile of the letters | Letters |
|---|---|---|---|---|---|
| Normal | `0xF040` | `0x2AE694` | 5 | `0x3043A8` | N |
| Softer | `0xF15F` | `0x2AEB10` | 9 | `0x2ED7E8` | SO |
| Vivid | `0xF041` | `0x2AE698` | 5 | `0x304538` | VI |
| More vivid | `0xF160` | `0x2AEB14` | 9 | `0x2ED978` | VI+ (hypothesis on the plus sign) |
| Portrait | `0xF043` | `0x2AE6A0` | 5 | `0x304858` | PO |
| Custom | `0xF047` | `0x2AE6B0` | 5 | `0x304E98` | pictogram, no letters |
| Black-and-white | `0xF048` | `0x2AE6B4` | 5 | `0x305028` | BW |

**8-bit ASCII strings** (English only, independent of the language):

| Family | Addresses | Room | Role | Status |
|---|---|---|---|---|
| **B**, display | table of 7 pointers `0x16BC90` (index = rank 0 to 6): NORMAL `0x16BD34`, SOFT `0x16BD2C`, VIVID `0x16BD24`, MORE VIVID `0x16BD18`, PORTRAIT `0x16BD0C`, CUSTOM `0x16BD04`, BLACK AND WHITE `0x16BCF4` | 8, 8, 8, 12, 12, 8, 16 bytes (NUL included); copied into a 16-byte buffer, 15 visible columns | `FUN_0006F0F2` (`0x6F0F2`) copies the string into the RAM block `0x9798E348 + 0x1B4`; `FUN_00121E90` (`0x121E90`) displays it to the right of "DEVELOPMENT :". The block is rebuilt when each image is displayed, from the rank read in the file: all the images take the new name, old ones included | verified (code); "rebuilt for all the images": hypothesis |
| **A**, reading of the files | VIVID `0x16AF84`, MORE VIVID `0x16AF74`, PORTRAIT `0x16AF64`, SOFT `0x16AF54`, CUSTOM `0x16AF44`, BLACK AND WHITE `0x16AF34` (step of 16 bytes; NORMAL = default case) | 16 bytes | `FUN_0006651E` (`0x6651E`, tag `0x00A9` in the read table `0x16B630`) compares the string read in the file with these constants and derives the rank from it | verified (code); **not to be modified** |
| **C**, writing to the files | NORMAL `0x16D18C` (default) and `0x16D1FC`, BLACK AND WHITE `0x16D19C`, CUSTOM `0x16D1AC`, PORTRAIT `0x16D1BC`, MORE VIVID `0x16D1CC`, VIVID `0x16D1DC`, SOFT `0x16D1EC` | 16 bytes (count `0x10` of the tag) | `FUN_0007EF28` (`0x7EF28`, write table `0x16E374`) writes the string of the rank to the file | verified (code); **not to be modified**: the camera reads its files back with family A |

Consequence: for the data page to display "TRI-X", only family B is changed; families A and C are a file format (Capture NX, Lightroom and exiftool read the string written).

### 9.6 Rules for renaming without risk

1. **Shorter or equal name**: write the codes then `0xFFFF`, and fill the rest of the space with `0xFFFF` (the tool does it). Characters allowed = bytes / 2 - 1. The remaining bytes are never read.
2. **Longer name**: write the string (same encoding, final `0xFFFF`, even address) in a free area of §6 (`0x0E3600`-`0x0EFBEF`, `0x1765EA`-`0x1CFFFF`, `0x3F72A8`-`0x3F7FFF`; original bytes `0xFF`; **never** `0xEFBF0`-`0xEFFFF` nor the blank sectors `0x3F8000`-`0x3FFFFF`, §6 point 5), then replace the 4-byte pointer of the language's table (cell `base + 4 × id`) with the new address. Possible because the pointer is reread at each display and because the 364 strings concerned (28 identifiers × 13 languages) have no other reference in the binary (search for their addresses on 4 bytes). The table and the free areas are in the ranges rewritten by the update (`0x200000`-`0x40FFFF`). The tool places the texts from `0x3F7300` (option `--zone`).
3. **One identifier = one place**: "Normale", "Portrait" exist under other identifiers in other menus (`chercher` lists them all); rename only those of §9.4.
4. **Name in the help**: the name is repeated at the start of the help line (§9.4); rename it too, otherwise the menu says "Tri-X" and the help "Moins nette". The ":" must remain the character of the fixed font. A help line can reach 265 px (factory maximum in English), the factory French goes up to 228 px.
5. **Personnalisée** (id 221) also serves as the subtitle of the Custom screen: a single string to change; do not touch id 236 (option of Tone compensation).
6. **Languages**: change at least the French (table `0x246600`); the other languages keep the old names.
7. **Width**: the label is drawn at x = 88 in the selection bar (x from 42 to 309), with the hint "OK" (46 px) aligned to the right of the highlighted line. Displayable from the factory in this list: "Black-and-white" 154 px (line with the hint "OK") and "Benutzerdefiniert" 163 px (Custom line, hint of 20 px). Calculated limit: 309 - 2 - 46 - 88 = 173 px with "OK". Verified (formulas read); limit not tried on screen. Widths of the intended names: Tri-X 47 px, HP5 35, FP4 31, Chrome 70, Positive 73, Hasselblad 99: all fit. A letter is on average 10 to 11 px, that is, 15 to 16 letters across.
8. **Characters**: only those of §9.3; the tool refuses a character without a code (`<xxxx>` for a raw code).
9. **Family B** (data page): 15 characters at most, uppercase by habit, and the original 8-byte room accepts 7 characters ("TRI-X", "CHROME" fit); beyond that, repoint table `0x16BC90` (not handled by the tool).
10. Nothing can be verified before a flash apart from reading the bytes: the patch produced is checked (original bytes, CRC) but never tried on the camera.

Space offered by the French, for the record: Normale 7, Saturée 7 ("Chrome" fits, "Positive" and "Hasselblad" require `--repointer`), Portrait 8 ("Positive" fits), Moins nette 11 and Plus saturée 12 ("Hasselblad" fits), Personnalisée 13 and Noir et blanc 13.

### 9.7 Tool

```
python3 d200/outils/d200_textes.py langues
python3 d200/outils/d200_textes.py chercher "Noir et blanc"          # 0x25924C (fr:254) and 0x2592B8 (fr:248)
python3 d200/outils/d200_textes.py lister 0x25924C 2                  # decodes 2 consecutive strings
python3 d200/outils/d200_textes.py id fr 254                          # by identifier
python3 d200/outils/d200_textes.py optimiser --langue toutes          # the 7 entries and their help
python3 d200/outils/d200_textes.py renommer names.json --sortie d200/patchs/d200-noms.json [--repointer] [--avec d200/patchs/d200-nb-trix.json]
python3 d40/patch.py d200/patchs/d200-noms.json --sortie <folder>         # builds the B (never flashed without Thomas's go)
python3 d200/outils/d200_textes.py --self-test
```

`names.json`: `{"fr:254": "Tri-X", "0x259292": "Chrome", "0x16BD34": "CHROME"}` (key = address of a string, or `langue:id`, or ASCII slot of family B). A name that does not fit is refused, unless `--repointer`. `--avec` adds the patches of an existing file (for example the Tri-X B&W) and refuses an overlap. Checks: the self-test reads "Noir et blanc" at `0x25924C`, verifies the 13 tables, the encoding round trip on the Latin languages and Russian, applies a short patch, a repointed patch and an ASCII slot through `d40/patch.py` (CRC at zero).

### 9.8 What remains uncertain

- On-screen rendering of the longest names (limit of 173 px calculated, not seen) and of the modified help lines.
- Function that draws the help page (21 lines, hypothesis), and exact effect of an empty help identifier (`0xD`).
- That page 2 of the data rebuilds its string from the rank for old images (family B): read in `FUN_0006F0F2`, but the source of the rank (rereading of the file) is not followed to the end.
- Real language selector of Thomas's camera (3 expected); exact language of the Chinese, Japanese and Korean tables.
- Accents of the fixed font, glyphs `0x297` and `0x298`, uppercase `0x20B`, `0x20D`, `0x210`, `0x212`.
- An integrity check of the texts by the loader (not read, as for the rest of the loader, §8).

## 10. D200 firmware V1 (October 2026)

**Flashed in October 2026** on Thomas's go (EXIF of the first shots: Ver.2.01); first shots in `d200/images/2026-10-test-v1/`.

| | |
|---|---|
| File | `d200/build/v1/B2000201.BIN`, 3,932,160 bytes, CRC `47a1`, sha256 `bb052a6017e3ac922164f55e0c36e03bc647d8f2eb5d5df06ffa5f7b3b151d53`. Replaced by V2 (§11) for any new flash; any other sha256 is outdated (`402f00f5…`: presets block at `0x3FA000`, moved; `389a955b…`: trial combination from the cache) |
| Recipe | `d200/patchs/d200-v1.json` (37 patches, 22,592 bytes changed) = `d200-nb-trix.json` + `d200-noms.json` + `d200-preglages.json`; to rebuild: `python3 d40/patch.py d200/patchs/d200-v1.json --sortie d200/build/v1` |
| Space | code and data of the presets at `0x177000`–`0x17BA00`, in sector `0x170000` that Nikon programs (24,444 bytes of its own). In October, the review moved the block out of `0x3FA000`–`0x3FEA00` (sectors never programmed, §6 point 5). Difference with `402f…`: the block moved identically, except 9 relocated internal addresses, the constants of the two hooks and the CRC |
| Return to Nikon's firmware | `d200/build/origine/B2000201.BIN`, sha256 `b7cee24dd2034645337cca500109d2ce987bee4ba8bfb521c3285c623f3407d1` (Nikon's 2.01, same name, equal version accepted, §6) |

**What each Optimize image entry does** (Thomas's choice in October: Normal and Custom kept, Hasselblad left aside):

| Entry (menu) | Name displayed | Rendering | Mechanism | Verified |
|---|---|---|---|---|
| 0 Normal | Normale | Nikon | unchanged | emulator (identical to the original firmware) |
| 1 Softer | Chrome | measured Classic Chrome (X-T4) | hooks ([`d200-preglages.md`](d200-preglages.md)): matrix fitted for the D200, YCbCr BT.601, neutral sectors, curve with shoulder; sharpening Medium high, saturation Normal | emulator |
| 2 Vivid | Positive | measured Positive Film (Ricoh GR III) | same | emulator |
| 3 More vivid | FP4 | Ilford FP4 Plus | hooks: three matrix rows = the film's weighting, film curve + print | emulator |
| 4 Portrait | HP5 | Ilford HP5 Plus | same | emulator |
| 5 Custom | Personnalisée | Nikon (settings by hand, custom curve over USB) | unchanged | emulator |
| 6 Black-and-white | Tri-X | Kodak Tri-X | data (§5), without a hook | emulator |

**Expected differences** (median ΔE2000): recipe against the real rendering (held-out photos) Chrome 0.67, Positive 0.97; D200 matrix against the rendering's model, 424 reflectances: Chrome 1.27, Positive 0.72; on the two session scenes: Chrome 0.5 to 0.7, Positive 0.2 to 0.3. Simulated preview, titled columns: figure; menu drawn with the firmware's font: figure.

**Checks passed** (redone after the move): `python3 d200/emulateur/d200emu.py verifier` code 0, on a combination with the same sha256 as the file to flash (11 trials: original B&W 403 checks, Tri-X 1,738, color 157 × 2, presets on the combined firmware 1,781, three counter-tests that fail as expected, two guards); `d40/emulateur/d40emu.py verifier` code 0; `d40/patch.py` (original, CRC, rewritten ranges, forbidden areas, no blank sector: the 8 sectors touched already carry bytes from Nikon); self-tests of `d200_nb`, `d200_rendus`, `d200_preglages`, `d200_textes`, `d200_seance`.

**Flashing** (Thomas, at the camera):
1. Setup › Firmware version: read **A 2.01 and B 2.01**. Any other version: do not flash (the file is built on B 2.01).
2. EN-EL3e battery full, or AC adapter (no interruption during writing: it is the only real risk of bricking).
3. First prepare a **return card**: a second card, formatted in the D200, with only `d200/build/origine/B2000201.BIN` (sha256 `b7ce…07d1`) at the root.
4. Flashing card formatted in the D200; copy `d200/build/v1/B2000201.BIN` to its root, the only `B200….BIN` file; check the sha256 `bb052a60…151d53` on the card.
5. Setup › Firmware version › update › Yes; touch nothing until the final message; switch off, switch on again.
6. Check: Optimize image displays Normale, Chrome, Positive, FP4, HP5, Personnalisée, Tri-X.
7. First shots: one per entry, in daylight, NEF + JPEG; compare them with the simulator (`d200_rendus.py planche`); then Chrome in artificial light.

**Going back**: same procedure with the return card (`d200/build/origine/B2000201.BIN`). The hooks run only when a picture is taken and the texts are used only by the menus: even if a rendering caused a problem, the Setup menu stays reachable for reflashing (strong hypothesis: startup calls none of the diverted functions).

**Known limits**:
- 16-sector stage left neutral: it is not read like the D40's (§3 of [`d200-preglages.md`](d200-preglages.md), §7); Chrome loses a little fidelity there.
- In shade and in class 3 fluorescent, Nikon's lighting correction is applied only in part for Chrome and Positive (register bounds).
- NEF metadata: it keeps Nikon's name of the entry ("Softer", etc.) and the imposed sharpening; Capture NX does not know Chrome.
- Reading of the registers' sign bit by the chip, cost of the hook in real time (183,000 more instructions per photo, unknown clock): not measured on the camera.

## 11. D200 firmware V2 (October 2026)

| | |
|---|---|
| File | `d200/build/v2/B2000201.BIN`, 3,932,160 bytes, CRC `7a86`, sha256 `428473ff8f915932327add759fd68dcec6c4c5ae2e0ce7b0c6530403e4aedbce`. **Only file to flash** |
| Recipe | `d200/patchs/d200-v2.json` (37 patches, 22,688 bytes changed); to rebuild: `python3 -B d40/patch.py d200/patchs/d200-v2.json --sortie d200/build/v2` |
| Content | V1, with other data in the four slots and the Tri-X curve: Chrome and Positive "typed" (matrix and 16-sector stage fitted on the original pairs, (Cb, Cr) × 0.8 and × 1.2), Tri-X, HP5 and FP4 with one print per film. Thomas's choice: [`d200-preglages.md`](d200-preglages.md) §5.4 |
| Delta against V1 | 11,603 bytes, all in the data of the slots (`0x177400`–`0x17BA00`), the B&W curve (`0x3B22DD`) and the CRC; code, hooks, tables, texts identical |
| Checks | `d200emu.py verifier` code 0 on a combination with the same sha256; scenario `preglages` 1,781 checks without a failure; independent review GO: [`d200-v2-relecture.md`](d200-v2-relecture.md) |
| Card | written in October, sha256 checked on the card, ejected |

**Flashing**: the procedure of §10, with this file and this sha256 (check `428473ff…aedbce` on the card, not `bb052a60…`). **Going back**: V1 (`d200/build/v1/`, reviewed) or Nikon's firmware (`d200/build/origine/`).

**To be looked at on the first shots**: one per entry in daylight; Chrome or Positive under class 3 fluorescent (variation reduced to 17.5%, possible cast); HP5 blacks around 37/255 (intended).

