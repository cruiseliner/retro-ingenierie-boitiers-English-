# Emulator of the D200's processor B: calling the image engine's functions

Made in October 2026. It runs the real functions of the D200's firmware B 2.01 (original, or patched by `d40/patch.py`) in the FR core of the D40's emulator, to verify **before a flash** what the firmware writes to the registers of its image chip. Nothing starts up: a scenario prepares the memory (the shooting record), calls the shooting chain then `isp_chargerPuce`, and compares what is written. Point 2 of §7 "Before a flash" of [`d200/recherche/d200-firmware-image.md`](../recherche/d200-firmware-image.md). Nothing is flashed, the camera is not touched.

Each fact is marked *verified* (replayed in the emulator or read in the instructions, at the address given) or *hypothesis*.

## Running it

```
python3 d200/emulateur/d200emu.py verifier                    # everything, exit code 0 if it conforms (64 s on the Mac Studio)
python3 d200/emulateur/d200emu.py scenario nb-origine         # one scenario, original firmware
python3 d200/emulateur/d200emu.py patch d200/patchs/d200-nb-trix.json nb-trix  # builds the firmware (d40/patch.py) then plays the scenario
python3 d200/emulateur/d200emu.py combine preglages           # Tri-X + names + presets (COMBINE list), then the scenario
python3 d200/emulateur/d200emu.py scenario couleur-origine --firmware <B2000201.BIN>
python3 d200/emulateur/d200emu.py desassembler 0xD93A6 48
```

- Prerequisites: those of the D40's emulator (Homebrew JDK, clone of nikon-firmware-tools in `~/Library/Caches/d40-emulateur/nft`), the binary `~/Library/Caches/retro-ingenierie-boitiers/firmware/d200-201/B2000201.bin` (sha256 checked before each scenario played on the original).
- Everything that is compiled or built goes into `~/Library/Caches/d40-emulateur/d200/` (option `--travail`): `classes/`, `firmwares/<name of the patch>/B2000201.BIN`, `d200-combine.json` and `firmwares/d200-combine/` (the Tri-X + names + presets combination, assembled then built by `d40/patch.py`, which refuses an overlap). Nothing is written to `d200/build/` or to the synchronized folder.
- The compilation takes only the two classes of `java/` and the FR core (`javac -sourcepath`); it is redone when a `.java` changes. The D40's code (`d40/emulateur/java`, `d40emu.py`) is not modified: `d200emu.py` imports only `jdk()` and the address of the repository. `python3 d40/emulateur/d40emu.py verifier` still returns 0 (replayed in October 2026).
- The JVM is started and waited for by the script: no process is left behind.
- The scenario `nb-trix` applies to the Tri-X patch; for HP5 or FP4, copy the scenario and change the three coefficients (51, 15, 255 or 72, 34, 255) and the two curve bytes.

## Result of `verifier` (October 2026, presets included)

| Trial | Firmware | Scenario | Expected code | Result |
|---|---|---|---|---|
| a. B&W | original | `nb-origine` | 0 | OK, 403 checks |
| b. Tri-X B&W | `d200/patchs/d200-nb-trix.json` through `d40/patch.py` (10 patches, 3,940 bytes, CRC `f84f`) | `nb-trix` | 0 | OK, 1,738 checks |
| b′. counter-test | original | `nb-trix` | 1 (must fail) | OK: 422 checks fail |
| c. color | original | `couleur-origine` | 0 | OK, 157 checks |
| c′. color | Tri-X | `couleur-origine` | 0 | OK: the color does not change |
| b″. B&W | Tri-X + names + presets combination | `nb-trix` | 0 | OK, 1,738 checks: the B&W stays Tri-X |
| d. presets | combination | `preglages` | 0 | OK, 1,781 checks |
| d′. counter-test | original | `preglages` | 1 (must fail) | OK: 1,218 checks fail |
| d″. counter-test | Tri-X alone (without hooks) | `preglages` | 1 (must fail) | OK: 1,218 checks fail |
| guard, delay slot | original + `LDI:32` placed at `0xD93D6` | `garde-delai` | 2 | OK |
| guard, kernel | original | `garde-noyau` | 2 | OK (`get_tid` in `FUN_0005d444`) |

## The chain that is played

| Step | Function | What it does | Status |
|---|---|---|---|
| 1 | `FUN_0005d616` (`0x5D616`), R4 = record, R5 = 1 | called this way by the shooting task `FUN_0005cc64`; mode 0 if byte `0x35` of the record has bit 7 at 0 (record not yet processed), mode 2 otherwise; calls `FUN_000cd9a2` | verified |
| 2 | `FUN_000cd9a2` | stores the record pointer at `0x97BE3E4C`; in mode 0, metering and white balance (no call to the kernel: 460,000 instructions without an `INT`), then `FUN_000ce4fa` and `FUN_000cf86a` | verified |
| 3 | `FUN_000ce4fa` | reads bytes `0x4C` to `0x4F` of the record; Optimize image = 6: `0x97BE3DBC` = 1 (B&W), `0x97BE3DB8` = bits 6-7 of `0x4E` (variant), hue `0x97BE3DE8` = 3 | verified |
| 4 | `FUN_000cf86a` → `FUN_000d57e6` (isp_matricesEtNB) | chooses the matrix set, stores the camera matrix (9 signed words at `0x97BE09F0`) and Y, Cb, Cr (9 words at `0x97BE09CC`); B&W: hard-coded values, then set forced to 500 | verified |
| 5 | `FUN_000d846a` | copies Y, Cb, Cr to `0x97BE09A8`, then recomputes Cb and Cr (hue rotation, software floating point), bounded to ±0x1FF; Y is not touched; with Cb = Cr = 0 (B&W) they stay at 0 | verified |
| 6 | `FUN_000d93a6` | **conversion** of the words to the record, `+0x33C` (camera) and `+0x34E` (Y, Cb, Cr), see below; also the 16-sector stage (`+0x37A` to `+0x419`) | verified |
| 7 | `isp_chargerPuce` (`0x5D716`), R4 = record | record `+0x33C` → registers `0x50010022` to `0x50010033`, `+0x34E` → `0x50010034` to `0x50010045` (copy of halfwords, without transformation); then the curves at `0x50018400`, `0x5001A400`, `0x5001C400` | verified |

`isp_chargerPuce` is called directly: its real caller, `FUN_0005d444`, calls it then waits for a kernel flag (`get_tid`, `wai_flg`), not emulated (scenario `garde-noyau`). What `FUN_0005d444` writes before that (`0x5001FF04` to `0x5001FF14`, `0x50010002`, `0x50010004`) is therefore not checked.

## Format of the matrix registers (the point to verify)

Read again in the instructions of `FUN_000d93a6` (`0xD93E2` to `0xD9414`) and replayed: **sign and magnitude**, without a mask or a ceiling.

| Matrix | Registers | Record | Sign bit | Positive value | Negative value v | Range carried |
|---|---|---|---|---|---|---|
| camera (/512) | `0x50010022` + 2n, n = 0 to 8, row by row | `+0x33C` | bit 10 (`0x400`) | stored as is (`STH`, 16 low bits) | `0x400 \| abs(v)` (`FUN_000cb07a`, `EXTUH`, `OR`) | −1023 to 1023 |
| Y, Cb, Cr (/256) | `0x50010034` + 2n | `+0x34E` | bit 9 (`0x200`) | as is | `0x200 \| abs(v)` | −511 to 511 |

- Examples read: −223 → `0x04DF`, −9 → `0x0409`, 542 → `0x021E`, −335 → `0x054F`, −50 (Cb) → `0x0232`. Verified.
- **Nothing bounds a positive value**: 1023 → `0x03FF`, but 1024 → `0x0400`, which falls on the sign bit (scenario `nb-origine`, "limit of the format"). Verified for what the firmware writes; that the chip then reads −0 is a hypothesis. Only Cb and Cr go through a bound (±0x1FF in `FUN_000d846a`).
- That the chip does read bit 10 (bit 9) as the sign: hypothesis, consistent with the simulator `d200/outils/d200_simulateur.py`, which interprets the registers this way and reproduces the camera's B&W at median ΔE2000 0.58 to 0.64.
- The curves: 4,096 halfwords per channel, value 0 to 255. In B&W, the 4,096 bytes of `0x3B22DD` copied one by one (`FUN_0005debe`), the same table on R, G, B; in color, the 256 thresholds of the built-in curve expanded by `FUN_0005df82`. Verified.

## What each scenario verifies

An `expect…` command that misses gives code 1; a guard, code 2. Before each call, the words `0x97BE09CC` to `0x97BE0A13`, the record `+0x33C` to `+0x35F` and the matrix and curve registers are filled with `0xEE`: a value that the code did not write makes the check fail.

### a. `nb-origine`: B&W, original firmware (verified)

Record at zero, byte `0x4D` = `0x0C` (Optimize image = 6), `0x4E` = 0.
- `0x97BE09F0` = 744, −223, −9, −41, 656, −103, −23, −7, 542; `0x97BE09CC` = 76, 151, 29, then six 0s; `0x97BE0A14` = 500.
- Record `+0x33C` and registers `0x50010022` = `02E8 04DF 0409 0429 0290 0467 0417 0407 021E`; `+0x34E` and `0x50010034` = `004C 0097 001D` then six `0000`; each halfword recomputed from the source word (`expectconv`) and registers identical to the record byte by byte.
- Curves: `0x50018400`, `0x5001A400`, `0x5001C400` = the 4,096 bytes of `0x3B22DD` (first 0, last 255).
- 16-sector stage neutralized: `0x5001E400` and `0x5001E460` = 16 × `0x00FF`, `0x5001E420` and `0x5001E440` = 16 × 0.
- Sweep of the LDI:8 of coefficient [2] (`0xD7850`, followed by `EXTSB`) from 0 to 255, complete chain replayed at each value: register `0x50010026` holds the sign and magnitude of the sign-extended value (127 → `0x007F`, 128 → `0x0480`, 255 → `0x0401`). This is what the patch would give **without** the `NOP`s.
- Limit of the format: 1023 and 1024 placed in the LDI:20 of coefficient [0] (see above).

### b. `nb-trix`: B&W, Tri-X patched firmware (verified)

- `0x97BE09F0` = 121, 65, 255, 121, 65, 255, −23, −7, 542: **255 is stored positive**, the `NOP`s have indeed replaced the `EXTSB`s; `0x97BE09CC` = 128, 128, 0, then six 0s.
- Registers `0x50010022` = `0079 0041 00FF 0079 0041 00FF 0417 0407 021E`; `0x50010034` = `0080 0080 0000` then six `0000`.
- Curves: the 4,096 bytes of `0x3B22DD` of the patched firmware, on R, G, B; first `0x09` and last `0xF3`, those of the JSON's Tri-X curve.
- 16-sector stage: identical to the original B&W.
- **Sweeps** of the patch's six LDI:8, v = 0 to 255, complete chain (`FUN_0005d616` then `isp_chargerPuce`) at each value: matrix coefficients [2], [3], [5] (`0xD7850`, `0xD7858`, `0xD7868`, registers `0x50010026`, `0x50010028`, `0x5001002C`) and Y row (`0xD7888`, `0xD7892`, `0xD789C`, registers `0x50010034` to `0x50010038`): the register holds v for all 256 values, 128 → `0x0080`, 255 → `0x00FF`. Neither sign nor truncation. The instructions are then put back and the chain gives the patch's values again.
- Sepia variant (byte `0x4E` = `0x40`, absent from the menus), the branch next to the patch: matrix (152, 302, 58) on the three rows, Y, Cb, Cr = (256, 0, 0; 0, −256, 0; 0, 0, 256), registers `0098 012E 003A` ×3 and `0100 0000 0000 0000 0300 0000 0000 0000 0100`, curves `0x39DB30`, `0x39EB30`, `0x39FB30` on R, G, B: identical on both firmwares. The G and B tables end at 0: with this YCbCr matrix, they probably carry the toning (Cb, Cr) as a function of luminance, zero in the whites (hypothesis, useful for a patch that would keep the Nikon B&W and divert the sepia).
- No guard triggered, stack returned at each call (maximum depth 364 bytes for `FUN_0005d616`, 40 for `isp_chargerPuce`).
- **b′**: played on the original firmware, this scenario fails (422 checks out of 1,738, including the three matrix sweeps from v = 128 on): the checks do tell the two firmwares apart.

### c. `couleur-origine`: a set from `tblMatrices` through to the registers (verified)

Five records, one per case. For each case: set number (`0x97BE0A14`) and curve number (`0x97BE0A18`), camera registers = halfwords 0 to 8 of the set converted (bit 10), Y, Cb, Cr registers = halfwords 9 to 17 converted (bit 9), curves = the built-in curve expanded on R, G, B.

| Case | Bytes of the record | Set, curve | What arrives in the registers |
|---|---|---|---|
| c1 | `0x4D` = 0 (Normal) | 11, 2 | the 18 halfwords of set 11, converted; camera `02C9 04C8 0401 041A 0264 044A 0408 0426 022E` |
| c2 | `0x4D` = 2 (Optimize image = 1) | 13, 0 | set 13 converted |
| c3 | `0x4D` = 4 (Optimize image = 2) | 94, 17 | set 94 converted: `02EF 054F 0060 0446 0298 0452 040A 0006 0204` (−335 and a positive 96) |
| c4 | `0x4D` = 6 (Optimize image = 3) | 91, 20 | set 91 converted |
| c5 | `0x4D` = `0x0A` (Custom), `0x4F` = +3 (hue +9) | 11, 2 | camera and Y row of set 11 as they are; **Cb and Cr recomputed** by `FUN_000d846a` (−63, −119, 183; 154, −124, −29 instead of −50, −130, 180; 159, −114, −45), then converted: `023F 0277 00B7 009A 027C 021D` |

- The conversion is the same as in B&W: **an entry of the table arrives converted to sign and magnitude, without any other change**, except Cb and Cr when the hue is not neutral. The last 6 halfwords of the set do not go into these registers (not followed). Verified.
- The set numbers are those that the emulator gives with a record at zero (metering at zero, `0x97BE1C3C` = 85): they depend on the metering in the camera. Curves 0, 17, 20 for Optimize image = 1, 2, 3 agree with the October session (Softer 0, Vivid 17, More vivid 20); the names of modes 1 to 3 come from it (hypothesis).
- **c′**: the same cases on the Tri-X firmware give the same registers: the patch does not touch color.

### d. `preglages`: the four Optimize image renderings (verified)

Scenario written by `python3 -B d200/outils/d200_preglages.py scenario` (do not edit it by hand): the expected values come from the data of the renderings (Chrome, Positive, FP4, HP5), converted to sign and magnitude; the expected curves are placed in free RAM (`0x97F80000`). Details, addresses and results: [`d200/recherche/d200-preglages.md`](../recherche/d200-preglages.md) §6.
- Softer, Vivid, More vivid, Portrait in direct sunlight (F = 1) and incandescent (F = 0), plus shade, fluorescent (F = 4), Adobe RGB and auto white balance: variables sharpening 4, saturation 1, tone 1; set `42 E + 7 F + 3`; camera and YCbCr registers, 64 sectors and 3 curves = the rendering; rest of the registers, ISO and saturation tables = a Custom set by hand played just before.
- Normal, Custom, Black-and-white: registers and record identical to the same record played **without hooks** (macros `sans_crochets` and `avec_crochets`: Nikon's two constants put back for the duration of the pass, then those of the firmware being played; on the original firmware, nothing changes, hence the expected failure of d′).
- Two photos, two white balances (each record carries its set); set 500 or 52 in the record and hard-coded matrix path: Nikon's rendering.

### Guards

- `garde-delai`: `LDI:32` placed in memory in the slot of the `BRA:D` at `0xD93D4`: stop, code 2.
- `garde-noyau`: `FUN_0005d444` reaches `get_tid`: stop, code 2.

## The shooting record

- It is argument R4 of `FUN_0005d616` and of `isp_chargerPuce`; `FUN_000cd9a2` stores its address at `0x97BE3E4C`. In the camera, it comes out of the queues `0x979DAF3C` and `0x979DAF44` of `FUN_00051992` (dynamic address, hypothesis); the emulator places it at `0x97F00000` (`0x97E00000` + n × `0x10000` in color), at zero except for the bytes cited.
- Bytes read by the chain before being written (command `lectures`, verified): `+0x30` to `+0x33`, `+0x35`, `+0x4C` to `+0x4F`, `+0x54`, `+0x56`, `+0x57`, `+0x7C`, `+0x8E` to `+0x90`, `+0xA1`, `+0x105` to `+0x109`, `+0x10B` to `+0x10E`, `+0x110` to `+0x169`, `+0x16E`, `+0x174`, `+0x175`, `+0x199` to `+0x19B`, `+0x1EE` to `+0x1F3`, `+0x6B0`.
- Known role (read in `FUN_000ce4fa`, `FUN_0005d616`, `FUN_000cd9a2`): `0x4D` bits 1 to 4 = Optimize image mode (6 = B&W, 5 = Custom), bits 5-6 and 7 = color mode; `0x4E` bits 6-7 = B&W variant; `0x4F` = hue (−3 to +3, signed); `0x4C` = other settings; `0x35` bit 7 = record already processed (mode 2 on the second pass, reset to 0 by the sweeps to replay the same path); `0x6B0` = 1 reprocessing (mode 3), 2 no calculation. Verified (code).
- The B&W is taken only if `0x97BE3DCC` = 0, that is, bit 4 of byte `0x9798D753`: no write of this bit appears in the pseudo-C (only bits 6 and 7, by `FUN_000994d8`). It is 0 in the emulator, very probably in the camera too (hypothesis).

## What is emulated, what is stubbed

| Block | Treatment |
|---|---|
| FR core (instructions, delay slots) | nikon-firmware-tools, like the D40 |
| ROM `0x50000` to `0x40FFFF` | the file B2000201.bin; a write by the code there triggers a guard |
| RAM `0x9xxxxxxx`, `0x4xxxx`, registers `0x5001xxxx`, `0x5006xxxx`, `0x5009xxxx` | plain memory, zeroed, allocated on demand; no peripheral |
| µITRON kernel (`INT #0x40`) | **not emulated**: guard; `noyau ok` replaces it with a logged E_OK return (not used by the scenarios supplied) |
| Interrupts, timers, startup | absent (interrupts masked during an `appel`) |
| Call stack | private, `0x9FFF0000`, outside the supposed real RAM (`0x90000000` to `0x97FFFFFF`); dummy return `0x9FFFFFF0` |

Guards (code 2): undefined instruction or `0xFFFF`; jump, call, return or multi-word instruction in a delay slot; PC outside ROM and RAM, or in `0xF0000` to `0x11FFFF` and `0x1D0000` to `0x1FFFFF` (never written by the update); write to ROM; `INT`; stack not returned; more than 50 M instructions without returning.

## Scenario language (`scenarios/*.txt`)

One command per line, `#` starts a comment. Numbers: `0x…` in hexadecimal, otherwise signed decimal (`-223`); this differs from the D40, where everything is read in hexadecimal.

| Command | Effect |
|---|---|
| `appel <adr> [r4 r5 r6 r7]` | run a function until it returns (like the D40); displays instructions, R4, stack depth |
| `retour <adr> <v>` | the function immediately returns v |
| `peek`, `peek16`, `peek32 <adr> [n]` | display bytes, halfwords, words (signed value in parentheses) |
| `poke8`, `poke16`, `poke32 <adr> <v>…`, `remplir <adr> <n> <byte>`, `copier <src> <dst> <n>`, `charger <file> <adr>` | write (also in ROM, to place an instruction) |
| `expect8`, `expect16`, `expect32 <adr> <v>…` | verify one or more consecutive values |
| `expectegal <a> <b> <n>` | n identical bytes |
| `expectdemi <half> <bytes> <n>` | n halfwords equal to n bytes (copied curve) |
| `expectcourbe <half> <thresholds>` | 4,096 halfwords = 256 thresholds expanded (rewritten independently of `FUN_0005df82`) |
| `expectconv <reg> <src> <n> <size> <bit>` | n halfwords = sign and magnitude of the n signed values of size 2 or 4 at src; failure if a value exceeds the format |
| `lectures <name> <adr> <n>`, `bilanlectures` | bytes read by the code before it writes them |
| `watch <adr>…`, `watchw <adr> <n> [max]` | passes of the PC, writes in a range |
| `macro <name>` … `fin`, `jouer <name>` | store and replay a sequence of commands |
| `balayage <macro> <ldi8> <from> <to> <reg> <bit> brut\|signe` | for each v: place `LDI:8 #v` at ldi8, play the macro without displaying anything, compare the register with v (brut) or with the sign and magnitude of v sign-extended; the instruction is put back at the end |
| `noyau ok\|garde`, `dis <adr> <n>`, `regs`, `titre <text>` | |

Files: `d200emu.py` (launcher), `java/D200Emu.java` (memory, guards, read tracer), `java/D200Boot.java` (scenarios), `scenarios/`.

## Risks noted for the B&W patch

1. **`NOP` in place of `EXTSB`**: no risk. The three coefficients concerned arrive in the registers as they are for any value from 0 to 255 (sweeps), 255 → `0x00FF`. With the original `EXTSB`, 255 would give `0x0401` (−1/512) and 128 `0x0480` (−128/512): this is what the `NOP`s avoid. Verified.
2. **No ceiling on positive values**: a camera coefficient of 1024 or more (512 or more for Y, Cb, Cr) overflows onto the sign bit without warning. The Tri-X, HP5 and FP4 patches stay below 256; a future patch that wrote an LDI:20 or an LDI:32 beyond 1023 would be silently wrong. Verified.
3. Row 2 of the matrix (−23, −7, 542) keeps its `EXTSB`s and remains correct (`0417 0407 021E`); the Y row (128, 128, 0) does not need `EXTSB` (the original LDI:8 of 151 has none). Verified.
4. The patch touches only the neutral B&W branch: color identical (c′), sepia variant identical (replayed in `nb-trix`); cyanotype (`0x97BE3DB8` = 2) outside the patch's bytes (read, not replayed).
5. Rows 0 and 1 sum to 441/512: white comes out at 0.861 of full scale, compensated by the curve (input divided by k, §5 of the research). Intended, not a defect.
6. Not covered by the emulator: the way the chip really reads these registers (hypothesis above), the rest of the processing (JPEG, sharpening, `FUN_0005d444`), the other paths (reprocessing of a NEF, `FUN_00061ea0`), timing. The choice of the set in color depends on the metering, which is zero here.

## Limits and possible next steps

- The kernel is not emulated: any function that waits for a flag or a semaphore stops on the guard (or, with `noyau ok`, continues on an E_OK that is only a hypothesis).
- The record is at zero apart from the mode bytes: a record read in the camera (metering, white balance) would make the choice of the matrix set realistic; the method would be to read the record over USB or from the MakerNote of a NEF (not studied).
- The names of Optimize image modes 1 to 4 come from the agreement of the curves with the October session, not from a reading of the menus.
