# D200: four Optimize image entries, four renderings (presets)

"Presets" patch of the D200's firmware B 2.01, made in October 2026: Softer, Vivid, More vivid and Portrait each produce their own JPEG rendering; Normal and Custom keep Nikon's; Black-and-white becomes Tri-X through the data patch already prepared. **Nothing was flashed, the camera was not touched.** Each fact is marked *verified* (read in the instructions or the bytes at the address given, or replayed in the emulator) or *hypothesis*. Processor addresses; offset in the file = address − `0x50000`.

Companions: [`d200-choix-des-tables.md`](d200-choix-des-tables.md) (call chain, set number, hue, saturation), [`d200-firmware-image.md`](d200-firmware-image.md) (image engine, B&W, update, free space), [`../emulateur/d200/README.md`](../emulateur/README.md) (emulator). Model ported: the D40's V1 presets ([`../outils/preglages_v1.py`](../../d40/outils/preglages_v1.py), README § "V1: code of the presets").

## 1. In short

| Menu entry (value) | Rendering | How | Status |
|---|---|---|---|
| Normal (0) | Nikon | hooks passed through without changing anything | verified (emulator) |
| Softer (1) | **Chrome** | matrix, YCbCr, sectors, curve of the rendering | verified (emulator) |
| Vivid (2) | **Positive** | same | verified (emulator) |
| More vivid (3) | **FP4** | B&W by the matrix (three equal rows), the film's curve | verified (emulator) |
| Portrait (4) | **HP5** | same | verified (emulator) |
| Custom (5) | Nikon | hooks passed through without changing anything | verified (emulator) |
| Black-and-white (6) | **Tri-X** | data patch `d200/patchs/d200-nb-trix.json` (not the hooks) | verified (emulator, unchanged) |

- For the four renderings: **sharpening Medium high** (4), **saturation Normal** (1), **tone compensation Normal** (1), hue 0 (already forced by Nikon), as on the D40. Verified (emulator).
- Two 4-byte hooks (the constant of an existing `LDI:32`), 364 bytes of code, 18.5 KB of tables and data in the free space `0x177000`–`0x17BA00`, in a sector that each Nikon update already programs (moved from `0x3FA000` in October, §5.1). Verified.
- Files: [`../patchs/d200-preglages.json`](../patchs/d200-preglages.json) (8 patches, 18,654 bytes, `"firmware": "D200B"`), to be combined with `d200-nb-trix.json` and `d200-noms.json` (no overlap: checked by the tool and by `d40/patch.py`). Combined firmware built in the cache only.
- `python3 d200/emulateur/d200emu.py verifier` returns **0** (11 trials); `python3 d40/emulateur/d40emu.py verifier` returns 0. Verified in October 2026.

## 2. Tool and commands

| Command | Effect |
|---|---|
| `python3 -B d200/outils/d200_preglages.py construire` | writes `d200/patchs/d200-preglages.json` (original bytes verified, free space checked at `0xFF`, no forbidden area) |
| `python3 -B d200/outils/d200_preglages.py build [--sortie DIR]` | trial combination Tri-X + names + presets through `d40/patch.py`, in `~/Library/Caches/d40-emulateur/d200/firmwares/d200-preglages-combine/` by default; refuses `d200/build/`. **Never to be flashed**: the file to flash is `d200/build/v2/` (§9) |
| `python3 -B d200/outils/d200_preglages.py scenario` | writes `d200/emulateur/scenarios/preglages.txt` (expected values computed from the renderings' data) |
| `python3 -B d200/outils/d200_preglages.py asm` | labels, bytes, then disassembly of the added code by the emulator |
| `python3 -B d200/outils/d200_preglages.py --self-test` | original bytes of the two sites, no delay-slot instruction in the added code, tables, data (daylight = the recipe's matrix, B&W = three equal rows), combination without overlap, Nikon's tables intact |
| `python3 d200/emulateur/d200emu.py combine preglages` | builds the combination (Tri-X + names + presets) in the cache and plays the scenario |

The file to flash, and that one only, since October 2026: **`d200/build/v2/B2000201.BIN`** (V2, §5.4), built by `python3 -B d40/patch.py d200/patchs/d200-v2.json --sortie d200/build/v2` (37 patches, same sites as V1), 22,688 bytes changed (CRC included), CRC `7a86`, sha256 `428473ff8f915932327add759fd68dcec6c4c5ae2e0ce7b0c6530403e4aedbce`, size `0x3C0000`; reviewed (GO, `d200-v2-relecture.md`); this is the combination that `d200emu.py verifier` now plays (same `d200-nb-trix.json`, `d200-noms.json`, `d200-preglages.json`, regenerated as V2). Before, V1 (flashed in October): `d200/build/v1/B2000201.BIN`, built by `python3 -B d40/patch.py d200/patchs/d200-v1.json --sortie d200/build/v1` (37 patches = Tri-X + names + presets), 22,592 bytes changed (CRC included), CRC `47a1`, sha256 `bb052a6017e3ac922164f55e0c36e03bc647d8f2eb5d5df06ffa5f7b3b151d53`, size `0x3C0000`, CRC of the whole file zero; to rebuild V1: `d200-v1.json` (the source files have moved to V2). The sha256 `389a955b…` (combination in the cache, curves without a shoulder) and `402f00f5…` (block at `0x3FA000`, reviewed in October) are outdated. Verified.

## 3. Mechanism: two hooks

Same technique as the D40: only the constant of an `LDI:32 #function,R12` followed by `CALL @R12` is changed; the instruction, the call and what follows remain Nikon's. The two calls chosen are **without a delay slot** (`971C`), like `0x31B230` on the D40. Verified (original bytes read back by the self-test).

| Hook | Address (offset) | Original bytes | Patched bytes | Function replaced | Added code |
|---|---|---|---|---|---|
| settings | `0xCDFAE` (`0x7DFAE`) | `9F8C 000C F86A` then `971C` | `9F8C 0017 7000` | `FUN_000cf86a` (calculation of the set, hue, sharpening, saturation, conversion to the record), called by `FUN_000cd9a2` right after `CALL FUN_000ce4fa` | `preglage_reglages` (`0x177000`, 96 bytes) |
| chip | `0x5DA28` (`0xDA28`) | `9F8C 000D CFF8` then `971C` | `9F8C 0017 7060` | `FUN_000dcff8` (returns the saturation table `0x97BE7F18`), last call of `isp_chargerPuce` before the copy to `0x5001EC00` | `preglage_puce` (`0x177060`, 268 bytes) |

**Why there.** `FUN_000ce4fa` translates the menu into variables (table §2.3 of the note); it is called by a relative `CALL` (`D2A6`, no constant to divert); the next call, that of `FUN_000cf86a`, goes through an `LDI:32`. The hook therefore fits between the translation of the menu and all the calculation that depends on it, in the three modes of `FUN_000cd9a2` (0, 1, 2, and mode 3 of reprocessing): all end with `FUN_000ce4fa` then `FUN_000cf86a` (verified, l. 94762-94980 of the pseudo-C). On the chip side, `FUN_000dcff8` is the last call of `isp_chargerPuce`: Nikon's matrices, sectors and curves are already written, only the copy of the saturation table remains, which Nikon does itself with the value the hook returns (like the curve returned by the D40's hook).

**`preglage_reglages`**: reads the record through `_DAT_97be3e4c`, mode = (`+0x4D` & `0x1F`) >> 1; if the mode is 1 to 4 and `_DAT_97be3dcc` = 0, writes sharpening `0x97BE3DD4` = 4, saturation `0x97BE3DF8` = 1, tone `0x97BE3E08` = 1 (table of 4 bytes per slot, `0x177220`); then `LDI:32 #0xCF86A,R12 ; JMP @R12`: `FUN_000cf86a` returns directly to `FUN_000cd9a2`. R0, R1, R2, R12, R13 only, no stack. Verified (emulator).

**`preglage_puce`**: saves RP and R8; calls `FUN_000dcff8` (R4 = Nikon's saturation table, kept on the stack); reads the record with `LD @(R14,0x18),R1`, the very instruction of `isp_chargerPuce` (`0x5D8D0`), which stores its argument there; if the mode is 1 to 4, the curve built-in (`+0x424` < 23), `_DAT_97be3dcc` = 0, the set (`+0x422`) < 294 and of a known space, copies from the rendering's slot:

| Data | To | Size | Choice |
|---|---|---|---|
| camera matrix | `0x50010022` | 9 halfwords, sign and magnitude (bit `0x400`) | no. = `tbl_jeu[set]`: F if E = 0 or 2, 6 + F if E = 5 or 6 (Adobe), otherwise Nikon's rendering |
| YCbCr matrix | `0x50010034` | 9 halfwords (bit `0x200`) | only one |
| sectors | `0x5001E400`–`0x5001E47F` | 64 halfwords (bit `0x200`) | **neutral** (256, 0, 0, 256) for the four renderings since October (§7) |
| R, G, B curves | `0x50018400`, `0x5001A400`, `0x5001C400` | 4,096 bytes → 4,096 halfwords | `FUN_0005debe(curve, register, 0x1000)`, Nikon's copy for the B&W curve |

then returns R4 = Nikon's saturation table, restores R8 and RP. R9 to R11 and R14 are not touched (`isp_chargerPuce` uses R8 right after: `0xEC00 + R8`). Verified (emulator: stack released on every call, depth 52 bytes instead of 40).

**The set number carries the family and the space.** `set = 42 E + 7 F + (6 − K)` (note, §2.5): F = (set mod 42) div 7, E = set div 42. The hook reads it in **the photo's record** (`+0x422`, written by `FUN_000d93a6`), not in the global `0x97BE0A14`: that is the lesson of the D40 (October critical review, burst). A table of 294 bytes (`0x177240`) gives the matrix no., without a division. Verified (scenario "two photos, two white balances": record A in direct sunlight then record B in incandescent computed, then the chip loaded for A then for B: each receives its matrix).

**No delay-slot instruction** in the added code (neither `JMP:D`, `CALL:D`, `RET:D`, nor `Bcc:D`): the self-test goes through the code instruction by instruction, and the emulator stops any `LDI:32` or jump placed in a slot (scenario `garde-delai`). Verified.

**Conditions and guards.** Path of Nikon's hard-coded matrices (`_DAT_97be3dcc` ≠ 0, bit 4 of `0x9798D753`, with no known writer): neither of the two hooks acts, like `_DAT_83eb3d3c` on the D40; on this path `FUN_000d57e6` does not even set a set number (verified, l. 101278). Set ≥ 294 (B&W: 500), set of mode II (E = 1), custom curve (23): Nikon's rendering. Verified (emulator, except the custom curve, unreachable for the four entries: their tone is forced).

## 4. What changes for each entry

| Entry | Nikon: tone, sharpening, saturation, E (sRGB / Adobe) | Patched | Set (direct sunlight) | Curve |
|---|---|---|---|---|
| Softer | Less contrast, Low, Auto, 0 / 5 | Normal, Medium high, Normal | 13 → **10** | 0 → 3 (the hook then replaces it with the rendering's) |
| Vivid | Normal, Medium high, Enhanced, 2 / 6 | Normal, Medium high, Normal | 94 → 94 | 17 |
| More vivid | More contrast, High, Enhanced, 2 / 6 | Normal, Medium high, Normal | 91 → **94** | 20 → 17 |
| Portrait | Auto (step ≤ 4), Medium low, Auto, 0 / 5 | Normal, Medium high, Normal | variable → **10** | variable → 3 |

E is not changed: it is now used only for sharpening, for the halfword `0x50010056` ("6 others" of the set, depending on the ISO) and for the choice of the Adobe RGB matrix. Nikon's set and curve no longer depend on the scene (fixed step 3). Registers read in the emulator (direct sunlight, record ISO at zero): sharpening `0x50010054` Softer `0x0069` → `0x0147`, Vivid `0x0147` unchanged; `0x50010056` Softer `0xFF70` → `0xFF86`. For each case played, `0x50010000`–`0x50010021`, `0x50010046`–`0x50010057` (sharpening and `0x50010056` included) and `0x5001E600`–`0x5001F3FF` (ISO and saturation tables) are **identical to those of a Custom set by hand** (sharpening Medium high, tone Normal, saturation Normal, same color mode I or III, same white balance, same space). Verified (emulator).

**Normal saturation: does not re-saturate.** Column of level 0 of `0x3A62DD` (ISO 100, 1,024 bytes, row read as the chroma amplitude, 128 = ×1: hypothesis on the reading, values verified):

| Row | 0 | 8 | 16 | 32 | 50 to 280 | 384 | 512 | 768 | 1023 |
|---|---|---|---|---|---|---|---|---|---|
| Normal | 76 | 80 | 90 | 115 | **128** | 125 | 118 | 98 | 89 |

Never above 128 (no gain > 1), attenuation of low chromas (noise around gray, stronger at high ISO: 38 instead of 76 at row 0 in ISO 1600) and of very high ones. No column of the table is flat at 128 (verified on the 48). This is Nikon's Normal saturation, as on the D40; a flat table of our own would be possible (the hook already returns the pointer), not done: it would also remove the chroma noise reduction.

## 5. Data

### 5.1 Space used (verified)

| Range | Content | Size |
|---|---|---|
| `0x177000`–`0x17716B` | code of the two hooks | 364 bytes |
| `0x177200`–`0x177365` | "PREGLAGES-D200", mode → slot (16), sharpening/saturation/tone (4 × 4), addresses of the slots (4 × 4), set → matrix no. (294) | 358 bytes |
| `0x177400`–`0x17B9FF` | 4 slots of `0x1180` bytes: Chrome, Positive, FP4, HP5 | 17,920 bytes |

In the free space `0x1765EA`–`0x17FFFF` of the 64 KB sector `0x170000`, read back at `0xFF` before writing. This sector carries 24,444 bytes from Nikon (`0x170000`–`0x1765E9`): every official update erases and programs it, so it cannot be write-protected. No `LDI:32` constant of the firmware points beyond `0x176590` in this sector, and the only 32-bit words that fall in `0x177000`–`0x17B9FF` are pairs of instructions (`0017 B750` in Nikon's code) or compressed data. Far from `0xEFBF0`–`0xEFFFF`, from the update chain and the flasher, and from `0x176600`–`0x1766FF` (text "Positive" of `d200-noms.json`). One slot: 12 matrices (`+0x000`, 18 bytes each), YCbCr (`+0x0D8`), sectors (`+0x0EA`), curve (`+0x180`, 4,096 bytes).

First location, abandoned in October: `0x3FA000`–`0x3FE9FF`, in three 8 KB sectors where Nikon never writes anything. The top two (`0x3FC000`–`0x3FFFFF`) can be locked by the WP# pin of the flash chip; the flasher would then fail after having erased the main code (`d200/recherche/d200-v1-relecture.md`, finding 1). Since then, `d40/patch.py` refuses any D200 patch in a sector without a byte from Nikon.

### 5.2 Camera matrices (×512, rows = 512, sign and magnitude when written)

Color: `d200_rendus.recette(name)`: matrix fitted for the D200's sensor to the smallest ΔE2000 against the measured model of the rendering (`d200/recettes/matrices.json`, |coefficient| ≤ 980), **without sectors**; curve from `d40/recettes/mesures/` with a shoulder up to white. Varied like `recettes_v1.decliner`: **M_F = M · N₁⁻¹ · N_F**, N = Nikon's camera matrices of the entry's group (E = 0 for Softer, E = 2 for Vivid), F = 1 (daylight) as reference. Adobe RGB: **M_F,Adobe = N_F(E Adobe) · N_F⁻¹ · M_F**, the conversion Nikon makes between its own sets (rows summing to 1, ≈ sRGB → Adobe RGB matrix). Intended bound 1,000 (register: 1,023): beyond it, the variation is brought closer to the daylight matrix (M · ((1 − t) I + t N₁⁻¹ N_F)). Verified (calculation); family F = 5 (flash, hypothesis) has the matrices of F = 1, as at Nikon.

| Family F (white balance leading to it) | Chrome (Softer) | Positive (Vivid) |
|---|---|---|
| 0 (incandescent, c ≥ 157) | 861 −316 −33 / −11 572 −49 / 65 −221 668 | 820 −94 −214 / −152 803 −139 / −78 −15 605 |
| 1 (direct sunlight, cloudy, manual flash) | **923 −407 −4 / 7 586 −81 / 52 −191 651** (= recipe) | **923 −202 −209 / −115 856 −229 / −82 41 553** (= recipe) |
| 2 (shade) | 951 −461 22 / 13 645 −146 / 38 −156 630 | 973 −235 −226 / −85 942 −345 / −86 116 482 |
| 3 (fluorescent, class 2) | 900 −347 −41 / 35 575 −98 / 53 −121 580 | 905 −230 −163 / −91 769 −166 / −82 64 530 |
| 4 (fluorescent, class 3) | 1000 −495 7 / … (**t = 0.775**) | 1000 −315 −173 / … (**t = 0.725**) |
| 1, Adobe RGB | 642 −128 −2 / 23 560 −71 / 65 −153 600 | 627 83 −198 / −79 823 −232 / −58 85 485 |

**V2** (§5.4): daylight = matrix of `d200/recettes/etage-v2.json`, Chrome 980 −577 109 / 27 604 −119 / 84 −291 719, Positive 980 −269 −199 / −187 980 −281 / −95 46 561, varied in the same way; reduced variations: Chrome F2 t = 0.775, F4 t = 0.175; Positive F2 t = 0.2, F4 t = 0.175 (under class 3 fluorescent, V2 keeps only 17.5% of Nikon's correction: possible cast, to be seen on a shot). The table above is that of V1. Calculated (`d200_preglages.py construire`), reviewed.

B&W: three equal rows = the film's weighting (`films_nb.poids`, camspec sensitivities of the D200) × 512, sum 512, **the same for the 12 matrices** (families and Adobe: a gray stays gray); this is what Nikon's B&W does (a single hard-coded matrix) and the Tri-X patch.

| Film (entry) | R, G, B weighting | Median difference to the film | Rows written |
|---|---|---|---|
| FP4 (More vivid) | 0.199; 0.095; 0.706 | 3.8% | 102, 48, 362 |
| HP5 (Portrait) | 0.158; 0.048; 0.794 | 5.3% | 81, 24, 407 |

### 5.3 YCbCr, sectors, curves

- **YCbCr**: 77, 150, 29 / −43, −85, 128 / 128, −107, −21 (×256, BT.601 of `d200_rendus`) for all four: Cb = Cr = 0 on a gray, hence exact B&W for FP4 and HP5. Hue: forced to 0 by Nikon for the presets, and the matrix is written after the rotation (`FUN_000d846a`). Verified.
- **Sectors**: neutral (256, 0, 0, 256) for the four renderings (64 values → `0x5001E400`, `E420`, `E440`, `E460`). Verified (copy). Reason: §7.
- **Curves**: 4,096 bytes (12-bit linear input, 8-bit output). Chrome and Positive: `recette()['lut']` (already in the format of Nikon's 256 thresholds, expanded). FP4 and HP5: `films_nb.courbe(film, Nikon's B&W)` with the shoulder of `d200_nb.epaule`, the construction of `d200_nb.table_film` without the factor k (the matrix no longer has the limit of the `LDI:8`). Middle gray aligned with Nikon; **white reached (255) at full scale** for the four and for Tri-X, shoulder of the D40's V1s (`recettes_v1.epaule`, soft compression from −1.5 EV), added in October: before, Chrome topped out at 250, Positive 252, FP4 250, HP5 245, Tri-X 243. Verified.
- Why bytes and not the 256 thresholds of the built-in curves: `FUN_0005df82` always writes 0 for entry 0 (its loop starts at output 0), so a lifted film foot (5 or 7) does not fit there; the copy `FUN_0005debe` is exact. Verified (instructions `0x5DF82`–`0x5DFB2`).

### 5.4 V2 (October 2026, in simulation, nothing flashed)

Thomas's feedback on V1: the color and B&W renderings look too much alike. Measured (`d200/images/2026-10-test-v1/LISEZMOI.txt`): Chrome ↔ Positive median ΔE2000 1.4 to 2.4 on Thomas's shots; Tri-X, HP5, FP4 at 5-10 levels out of 255.

- **Color, cause**: this is not a lack of fidelity. On the RAW+JPEG pairs of the original renderings (13 Classic Chrome, 24 Positive Film; `rendus.py extraire`, lists of the source pairs in `../recettes/paires-sources/`, working folder `2026-10-d200-v2` emptied in November 2026), V1 is already at a median ΔE2000 of 1.0 (Chrome) and 1.1 (Positive); the two measured models, applied to the same scenes of Thomas's, differ by only 1.4 to 2.5. They diverge on saturated colors (reds, oranges, violets, magentas: chroma × 0.63-1.11 for Chrome against × 1.06-1.34 for Positive, spectral reflectances under D65), almost absent from the test shots. Calculated (`d200_rendus`, October prototypes).
- **Color, faithful V2**: `d200_rendus.py etage` fits together the matrix and the 64 values of the stage (model `d200_etage`, probes 1 to 3) on these pairs, with one gain per image, 1 image out of 4 held out; writes `d200/recettes/etage-v2.json`. Held out: Chrome median 0.94 → 0.83, 90th percentile 1.90 → 1.64 (training 2.88 → 1.72); Positive 1.10 → 1.00, 2.73 → 2.54. Sectors within 0.5-1.8 (diagonal) and ±0.5 (cross terms), that is, |v| ≤ 285 (register 511). Nodes little covered by the pairs (Chrome: yellows, 180-225°; Positive: 22-45°, 202-270°): held by the smoothing and the pull to neutral. Calculated.
- **Color, typed V2**: the faithful one, (Cb, Cr) × 0.8 for Chrome and × 1.2 for Positive through the sectors (`d200_rendus.TYPE`). Chrome ↔ Positive difference: 5.4 / 3.2 / 7.9 (5298 / 5300 / wheel) against 2.4 / 1.4 / 4.5 in V1. Deliberately departs from the measured renderings. Calculated.
- **B&W**: one print per film (`d200_nb.TIRAGE`, `films_nb.courbe(…, papier=…)`), the scene's gray always at 118. Levels from −2 to +2 EV: Tri-X 17, 47, 118, 200, 241 (hard paper, deep blacks); HP5 55, 78, 118, 162, 203 (soft paper, matte blacks around 37); FP4 34, 64, 118, 180, 224 (medium contrast, long highlights). Calculated.
- Contact sheets: `d200/images/2026-10-test-v1/comparaison-v2-couleur.jpg` and `comparaison-v2-nb.jpg` (`d200_rendus.py planche-v2`).
- **Thomas's choice** (October 2026, 18:17): "I prefer the V2s and the typed ones, yes" → typed color, V2 B&W (`d200_preglages.VARIANTE = 'type'`, `VERSION_NB = 2`). Built: `d200/patchs/d200-v2.json` → `d200/build/v2/` (§2), sha256 `428473ff8f915932327add759fd68dcec6c4c5ae2e0ce7b0c6530403e4aedbce`. Delta against V1: data only (matrices and sectors of Chrome and Positive, curves of FP4, HP5 and Tri-X) and CRC, 11,603 bytes; code, tables, texts identical. Emulator: `verifier` code 0, `preglages` 1,781 checks without a failure. Independent review: GO on this sha256 (`d200-v2-relecture.md`). Card written and sha256 checked on it in October.

## 6. Emulator results (October 2026)

`python3 d200/emulateur/d200emu.py verifier` → **code 0**, 64 s on the Mac Studio:

| Trial | Firmware | Scenario | Expected | Result |
|---|---|---|---|---|
| a. B&W | original | `nb-origine` | 0 | OK, 403 checks |
| b. Tri-X B&W | Tri-X alone | `nb-trix` | 0 | OK, 1,738 checks |
| b′. counter-test | original | `nb-trix` | 1 | OK, 422 failures |
| **b″. B&W** | **combined** | `nb-trix` | 0 | **OK, 1,738 checks: still Tri-X** |
| c. color | original | `couleur-origine` | 0 | OK, 157 checks |
| c′. color | Tri-X alone | `couleur-origine` | 0 | OK |
| **d. presets** | **combined** (Tri-X + names + presets) | `preglages` | 0 | **OK, 1,781 checks, 0 failures** |
| **d′. counter-test** | original | `preglages` | 1 | **OK, 1,218 failures** |
| **d″. counter-test** | Tri-X alone (without hooks) | `preglages` | 1 | **OK, 1,218 failures** |
| guards | original | `garde-delai`, `garde-noyau` | 2 | OK |

`python3 d40/emulateur/d40emu.py verifier` → code 0 (4 trials), replayed in October 2026: the D40 is not affected.

**What `preglages` verifies** (each case: registers and buffers filled with `0xEE` before the call, new record, `FUN_0005d616(record, 1)` then `isp_chargerPuce(record)`, stack released, no guard):

| Case | Checks |
|---|---|
| The 4 renderings × direct sunlight (F = 1) and incandescent (F = 0), sRGB; Chrome and FP4 in shade (F = 2), Positive in fluorescent (F = 4, reduced variation); Chrome, Positive, HP5 in Adobe RGB (sets 220, 255); Chrome in auto white balance (record at zero) | variables sharpening 4, saturation 1, tone 1; expected set and curve (`42 E + 7 F + 3`, 3 or 17); record `+0x4C` = `0x85`; record `+0x33C` = matrix of Nikon's set (not touched); camera, YCbCr registers and 64 sectors = values written in the scenario from the rendering's data; 3 × 4,096 curve halfwords = the rendering's curve; rest of the registers, ISO and saturation tables = reference Custom |
| Normal (direct sunlight, incandescent, Adobe), Custom (settings from the record, mode III; Normal mode I in Adobe), Tri-X black and white (direct sunlight, incandescent) | registers `0x50010000`–`0x50010057`, `0x50018400`–`0x5001F3FF` and record `+0x300`–`+0x45F` **identical** to the same record played without hooks (Nikon's constants put back for the duration of the run) |
| Two photos, two white balances | records computed one after the other (sets 10 and 3), chips loaded afterwards: each its own matrix |
| Set 500 then 52 placed in the record | Nikon's rendering as the record says (camera, YCbCr, sectors, built-in curve 3) |
| Path of the hard-coded matrices (bit 4 of `0x9798D753`) | identical without hooks, `_DAT_97be3dcc` = 1 |

Cost: `isp_chargerPuce` goes from 96,667 to 183,255 instructions when a rendering is active (Nikon's curves then ours, copies); +29 instructions when the hook lets things through. Verified (emulator's count).

## 7. What remains a hypothesis

| Point | Why | How to resolve it |
|---|---|---|
| **D200's sector stage read like the D40's** (blocks t1, t2, t3, t4 → `E400`…`E460`, the D40's nodes) | same chip family, same block addresses | **refuted in practice in October**: on the session shots (mode I, direct sunlight, set 10, of which Nikon modified 6 sectors), applying Nikon's sectors with this model moves the simulator away from the camera JPEG, in all the orders tried (median ΔE2000 of the 10% most affected blocks: 1.8 without, 2.2 to 3.0 with). Hence neutral sectors and matrices refitted without them (`d200_rendus.py`). To reopen them: a probe as on the D40 (`d40/outils/sonde_secteurs.py`).<br>**Hue wheel, October after the flash** (`d200/images/2026-10-roue-teintes/`, 4 shots over USB, (Cb, Cr) difference simulated against JPEG on the uniform areas): mode II flat to within 2%; modes I and III affect almost only the cyans and the blues (θ = atan2(Cr, Cb) from 280 to 345°: gain 0.94 to 1.07, ±4°), nothing visible in the greens where mode I has its sectors 10-11. Best layout searched on mode I (2,880 × 3 trials: start, direction, block order, transposed, sharp or blended transitions, strength): sector 0 around 97°, decreasing direction, blended transitions, **half strength** of the 2×2/256 reading; mode I 1.329 → 1.229, check on mode III (not fitted) 1.128 → 1.022. Partial, hence a **probe**: `d200/patchs/d200-sonde-secteurs.json` → `d200/build/sonde-secteurs/B2000201.BIN` (sha256 `3a959841…6832`, CRC `c953`), V1 to within 15 bytes: sectors of Positive (Vivid) = 0 gray, 4 ×0.5, 8 rotation 45° (b1 181, b2 −181, b3 181, b4 181), 12 ×1.5, the others neutral; emulator (`d200emu.py scenario preglages --firmware d200/build/sonde-secteurs/B2000201.BIN`; `verifier`, for its part, plays V1, not the probe): 40 expected differences, all on these values in the 4 loads of Positive, the rest conforms. The ×1.5 (384) has no precedent at Nikon (diagonals 170 to 256): at worst a wrong color in Vivid, without risk for the camera. Independent review: GO (`d200-v1-relecture.md`, "October probe").<br>**Probe no. 1 flashed and photographed in October** (`d200/images/2026-10-sonde-secteurs/`). Verified: the stage is indeed `[b1 b2 ; b3 b4] / 256` applied to (Cb, Cr), **not transposed** (positive rotation, peak +34° on slices of 5.6°), **at full strength** (sector 0: gain 0.07 at the center; ×0.6 for 0.5; ×1.3 to 1.4 for 1.5, clipping included); control Softer (neutral sectors) flat to within 2% outside the cyans. **The first sector of each group of 4 is on an axis**: 0 → −Cb (yellows, 177°), 4 → +Cb (blues, 357°), 8 → −Cr (cyan-greens, 268°), 12 → +Cr (reds, 85°), to within ±3°; transition over ±15 to 20° around each node. This model (nodes, linear interpolation) brings the probe from 2.18 to 1.62 (floor of the control: 1.32). **Order within each group: not resolved** (decreasing direction for group 1, drawn from Nikon's modes I and III on the wheel; group 2 contradicts itself between wheel and sessions). Hence **probe no. 2**: `d200/patchs/d200-sonde-secteurs-2.json` → `d200/build/sonde-secteurs-2/B2000201.BIN` (sha256 `91bbd9e3…cb6e8`, CRC `e07e`), sectors of Positive in a ramp, sector s → chroma × (64 + 12 s)/256, without rotation: the gain read on the wheel directly gives the sector number at each hue. Emulator (`scenario preglages --firmware` on probe 2): 128 expected differences (32 values × 4 loads of Positive), nothing elsewhere; same 128-byte area as probe no. 1. Independent review: GO (`d200-v1-relecture.md`, "October probe 2").<br>**Probe no. 2 flashed and photographed** (`d200/images/2026-10-sonde-secteurs-2/carte.txt`, tool `d200/outils/d200_etage.py carte`): right gains at the known nodes (s0 0.27/0.25; s4 0.45/0.44; s8 0.62/0.625; s12 0.79/0.81; s14 0.92/0.91). Map: s0 180°, s1 → s3 from 197 to 247° (towards the greens), s8 270°, s7 and s6 292 to 315°, s4 around 355°, s14 around 45°, s13 around 79°, s12 90°. Blurred: 100-160° (s ≈ 9 to 11, control itself at 0.82-0.88), 275-290° (s ≈ 9-10), 320-340° (s ≈ 3-5); no data from 0 to 35° (clipping). A ramp gives only the average of the two neighboring nodes, and the simulator is less accurate in the reds and the cyans. Hence **probe no. 3**: `d200/patchs/d200-sonde-secteurs-3.json` → `d200/build/sonde-secteurs-3/B2000201.BIN` (sha256 `7b40a5d7…49b155`, CRC `2921`), sector number encoded in binary on Chrome and Positive (matrix g·R(r): g = 0.45 or 1, r = ±20°; Positive bits 0 and 1, Chrome bits 2 and 3); emulator: 704 differences, all in `0x5001E400`–`47F` of the 11 loads of Chrome and Positive. Independent review: GO (`d200-v1-relecture.md`, "October probe 3").<br>**Resolved in October (probe no. 3 photographed, `d200/images/2026-10-sonde-secteurs-3/`)**: 16 nodes every 22.5° of θ = atan2(Cr, Cb), linear interpolation between neighbors; node k → sector `[4, 13, 14, 15, 12, 11, 10, 9, 0, 1, 2, 3, 8, 7, 6, 5][k]`: the axes −Cb (yellows), +Cb (blues), −Cr (cyan-greens), +Cr (reds) carry sectors 0, 4, 8, 12; in each quadrant, group g = 2·(Cr > 0) + (Cb > 0), sectors 4g + 1 to 4g + 3 from the Cb axis to the Cr axis (`d200/outils/d200_etage.py`, `NOEUDS`, `appliquer`). (Cb, Cr) difference simulated/JPEG with this model: probe 2 7.08 → 1.09, probe 3 Vivid 5.47 → 1.37, Softer 6.10 → 1.14 (floor of the neutral control: 1.31), probe 1 2.18 → 1.63; optimal angle offset 0 ± 3°. **Independent check on Nikon's settings** (never used to build the map): mode I −19 to −38% on the 14 shots (wheel and two sessions), which reach the floor of mode II; mode II unchanged (neutral); mode III −14% on the wheel, 0 to −3% on the sessions (few cyan-blues in these scenes). The stage is therefore usable for V2: sector 0 acts on the yellows, 1 to 3 on the yellow-greens to greens, 8 on the cyan-greens, 7 to 5 on the cyans to blues, 4 on the blues, 13 to 15 on the violets-magentas, 12 on the reds, 11 to 9 on the red-oranges to orange-yellows |
| **NEF metadata** | the raw data is not touched (the engine reads the RAW buffer, the hooks write only the chip and four variables); the record, for its part, changes at `+0x4C` (sharpening 4, tone 1, saturation 1: verified) and keeps Nikon's set, curve and matrices (`+0x33C`, `+0x422`, `+0x424`: verified). The NEFs of the October session show that the MakerNote gives the effective values of the preset (Vivid: Saturation "High", Softer: ToneComp "Low") and the name of the entry (ImageOptimization "Soft", "Vivid", "Portrait"); the `ContrastCurve` is the same in the 6 NEFs reread (the custom curve buffer) | expected after flashing: ImageOptimization unchanged (Nikon's name of the entry), Sharpness, ToneComp and Saturation at Medium high, Normal, Normal; ColorHue Mode1 or Mode3 unchanged. Capture NX would render the NEF with Nikon's processing of the entry, not Chrome (hypothesis); Lightroom ignores these tags. The JPEG preview embedded in the NEF probably comes from the same pass of the chip, hence with the rendering (hypothesis). To be checked with `exiftool` on the first NEF taken |
| Bit 7 of `+0x4D` is the Adobe RGB space | deduced from the matrices (note §2.4); the hook only follows the conversion Nikon applies between its sets E = 0/2 and 5/6 | a shot in Adobe RGB after flashing |
| The chip reads bit `0x400` (`0x200`) as a sign | already a hypothesis of the B&W patch, consistent with the simulator | a shot after flashing |
| Families and white balances (incandescent = F0, shade = F2, fluorescent = F3 or F4, F5 = flash) | names of modes 1 to 6 of byte `0x56` deduced from the tables (note §2.6); the values of F, for their part, are verified in the emulator | one shot per white balance |
| Cost in time (+86,600 instructions per chip load) | `isp_chargerPuce` is called by `FUN_0005d444` just before starting the engine on a buffer in memory, not during the exposure; clock of processor B unknown (of the order of a millisecond at 100 MHz) | burst of 5 shots/s after flashing |
| `_DAT_97be3dcc` read as a global by the chip hook | same reservation as on the D40; this path seems dead (no writer of bit 4) | moot as long as it is |
| Reading "gain ×128 according to chroma amplitude" of the saturation table | the chip cannot be read | a shot with Normal saturation against Enhanced on a chart |

## 8. Risks noted

1. **Sectors** (§7): neutral, hence without a risk of distorted hues; cost measured against the rendering's model on the two session scenes: Chrome 0.5 to 0.7 median ΔE2000 (against 0.3 to 0.4 with sectors if the D40's model had been right), Positive 0.2 to 0.3 (better).
2. **Reduced variation**: in shade (F = 2) and in class 3 fluorescent (F = 4), Nikon's lighting correction is applied only in part, otherwise a coefficient exceeds 1,000: Chrome F2 67%, F4 17%; Positive F2 20%, F4 45%. In shade, Positive therefore mostly keeps the daylight matrix (the white balance itself is done). Verified (`d200_preglages.py --self-test`).
3. **Whites**: settled in October (shoulder, §5.3).
4. **Metadata** (§7): a Softer NEF would say "Soft" with Medium high sharpening, and software that reads the MakerNote (Capture NX) would not find Chrome.
5. **Combination**: the three patches (Tri-X, names, presets) do not overlap and pass `d40/patch.py` together (37 patches). Removing Tri-X leaves Nikon's B&W on entry 6; removing the presets leaves the new names on Nikon renderings. Verified (combination); consistency of the names: up to Thomas.
6. Not covered by the emulator: the image itself (the chip is only memory), the timing, the other paths that would load the chip without `isp_chargerPuce` (none found: in the pseudo-C, only `isp_chargerPuce` cites `0x50010022`, `0x5001E400` and the three curves; a write by base + offset would escape this search), the execution of the code at `0x177000` by the camera after flashing (no Nikon code is beyond `0x15CA56`).

## 9. Before a flash (only on Thomas's go)

1. `python3 -B d200/outils/d200_preglages.py --self-test`, `construire`, `build`, then `python3 d200/emulateur/d200emu.py verifier`: codes 0.
2. File: `d200/build/v2/B2000201.BIN`, sha256 `428473ff8f915932327add759fd68dcec6c4c5ae2e0ce7b0c6530403e4aedbce` (§2), and no other; full procedure: `d200-firmware-image.md` §10 and §11.
3. First shots: one per entry (0 to 6) on a chart in direct sunlight, then Softer in incandescent and in Adobe RGB; compare with the simulator (`d200_rendus.py planche`); `exiftool` on a NEF for the metadata; a sector probe if Chrome or Positive departs.
