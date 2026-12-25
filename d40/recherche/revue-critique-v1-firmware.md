# Critical review of the V1 firmware (B processor)

Independent review, read only, before the first flash on the camera (October 2026, according to `date`). The purpose is to look for what can go wrong on the real D40, not to confirm that all is well.

**Files reviewed**
- Original: `firmware/BD400111.bin` (3,997,696 bytes, loaded at 0x40000: offset = address − 0x40000).
- Build with two hooks: `scratchpad/v1-code/build-nettete/BD400111.BIN`, sha256 `81b4b4fe…3f7687`. Reviewed in full: byte-by-byte diff against the original and disassembly of all the added code.
- Build with the real recipes, with the tone: `scratchpad/verif-v1/vraies/BD400111.BIN`, sha256 `d3b85f5d8b15f4cb5a7408d0d4b42402a8a5643d158b11026040242719cac539`, CRC of the file = 0. Reviewed by difference from the previous build. The differences are limited to four areas:
  - the end of hook 2 (0x3F30E3–0x3F3138);
  - `tbl_reglages`, changed to 4 bytes per slot (0x3F324A);
  - the data of the 5 slots (0x3F3400–0x3FE578);
  - the CRC.
- **Not reviewed**: step 5 "tabs as a banner" (`outils/pipboy.py`, modified). `patchs/pipboy-5-onglets.json` does not exist yet. Only its architecture has been read (§6.3).

**Legend**: **[V]** = verified in the disassembly or the bytes; **[H]** = hypothesis (strong when stated as such).

## Summary

| # | Point | Verdict | Short proof | Proposed correction |
|---|---|---|---|---|
| 1 | Areas written | **OK** | Code and tables added in originally free space (0xFF), without any Nikon reference. In-place modifications on data that Nikon already reads. Everything is in the ranges programmed by the flasher. [V] | Nothing. |
| 2 | Flash written at run time | **OK** | The camera writes only 0x160000, 0x180000/0x190000, 0x1A0000, 0x410000/0x420000 and 0x430000. Our areas 0x3E8000–0x40FFFF are never erased. [V] | Nothing. |
| 3 | Persistence of block 10 (0x83CED24E/F) | **Low risk** | No checksum, length 0xC unchanged, bytes never touched by Nikon. [V] Programme and Si trop sombre survive "Réinitialiser" (Reset). [strong H] | Say in the tutorial that "Réinitialiser" does not put Programme or Si trop sombre back to zero, or add them to it. |
| 4a | Hooks: stack, registers, slots, width | **OK** | RP and R8 saved and restored. No delay slot in the added code. 16-bit STH writes as at Nikon. Hook 2 with the tone: 32-bit ST on variables that Nikon reads in 32 bits. [V] | Nothing. |
| 4b | Hook 1: state read in globals | **Risk** | The matrix index `0x83EB3AB4` and the special path `0x83EB3D3C` are read when the chip is loaded, not in the record of the photo. If the development is deferred (burst, retouching), they can come from another photo. [V] for the code, [H] for the visible effect. | Draw the index from the record, or store it in the record at the time of `image_parametres`. Add the emulator test §8.1. |
| 4c | Bounds of the matrices | **Low risk** | The maximum is 995 (real recipes), against 969 at Nikon. The bound of the register is 1023. No bit outside the mask 0x7FF. [V] No known internal saturation between 969 and 1023. [H] | Keep the fitting bound at ±1000 and check the first photo of each rendering. |
| 5 | Forgotten paths | **Low risk** | Scenes, Auto, Nikon and Custom: factory rendering. [V] Retouches (D-Lighting, Trim, Image overlay): the V1 rendering applies again according to the mode of the record, which gives a possible double application. [H] | Camera test: D-Lighting on a V1 JPEG (§5). If the colors change, exclude the retouches from the hook. |
| 6a | Rescue route | **Risk** | The update code, the flasher, the CRC, the signature and screens 105 and 106 are unchanged. [V] But screen 105 is never reached in a scenario. If a Pip-Boy screen crashes on entry, the memorized tab can make CONFIG unreachable. [H] | Emulator scenario up to CONFIG › Firmware version › Yes. Leave the menu on this screen before flashing. Keep a card with the original. |
| 6b | Step 5 on the rescue route | **Risk (not reviewed)** | `ecran105_action` and `ecran106_action` call `FUN_00149220`. `ecran106_action` also calls `FUN_0007d72a`. These are two of the 11 functions that step 5 diverts. [V] | Do not flash step 5 before a scenario that goes through 105 and 106 up to the confirmation. Better: hand back to the original Nikon code on screens 105 and 106. |
| 7a | CRC, size, signature | **OK** | CRC16 XMODEM of the file = 0. Size 0x3D0000. "Q330FirmwareSignature" unchanged. [V] | Nothing. |
| 7b | Other languages, Simple and My menu modes | **Low risk** | Outside French, the labels are recycled. Help texts 141–144 point to well-formed texts. [V] My menu mode: the entry is removed from the list. [V] Effect at startup not tested. | Scenario in English and in My menu mode (§8.3, §8.4). |
| 7c | Build procedure | **Risk** | `build/v1` (CRC 95c6) is outdated: 115 bytes of difference, no hook 2. `patchs/preglages-v1.json` does not have hook 2. The tone and step 5 are in progress. Several BINs are in circulation in the scratchpad. [V] | A single final build. Note its sha256. Replay all the scenarios on this exact file. Flash in stages (§6.4). |

No blocking point found in what was reviewed.

## 1. Areas written

**Diff of the build with two hooks against the original**: 56 ranges [V].

**Free space**. These ranges were all 0xFF in the original [V]:
- 0x3E8000–0x3E82B1: code of the Pip-Boy menus;
- 0x3EA000–0x3EC4D9 and 0x3ED000–0x3F2904: relocated French texts, glyphs;
- 0x3F3000–0x3F312B: the two hooks;
- 0x3F3200–0x3F3251: tables;
- 0x3F3400–0x3FE57E: 5 slots of 0x2380 bytes;
- 0x400000–0x40351F: value glyphs.

The original data ends at 0x3E66EB, on the end of a JPEG (`ff d9`) [V]. The original code contains no LDI:32 to 0x3E7000–0x40FFFF, with three exceptions, which are not accesses to this area [V]:
- the masks and flags 0x3FF000 and 0x400000;
- the command addresses of the flash.

**In-place modifications**. Nikon already reads all this data, which is intended [V].

Code and constants:
- 0x4B5B5–7: constant of hook 1;
- 0x31B233–5: constant of hook 2;
- 0x9B177–9: pointer D of French, 0x2B124C → 0x3EA07C;
- 0x132090 and 0x13218C: navigation of the tabs;
- 0x143889 and 0x143899: LDI #6 → #7;
- 0x146CC7 and 0x146DE1: CMP #5 → #4.

Data:
- palettes 0xD87C3 and 0x1B0006–0x1B019F;
- `TBL_N` 0x155BDD–0x155CB3 ;
- `tblEcrans` (0x1566F1, 0x1567C9, 0x156979, 0x15698C–0x1569BB) ;
- menus 0x1598DB–0x15BB3B;
- language table 0x15C7D9–0x15C7DF (pointers B and C of French);
- sheet descriptor 0x1B01D9 and tile lists 0x1B0697–0x1B1745;
- glyphs 0x20FF8C–0x2107FB.

The old French texts 0x2B1D33–0x2B6496 are rewritten, but nothing reads them any more once the pointer 0x9B177 has been moved [V].

**Recycled menu area 0x15B920–0x15BC3F**. It is an area of initialized data: it is copied into RAM at startup, at +0x83B8BAEC. Its readers [V]:
- `ecran072/073/074_entree`: recycled or inaccessible screens;
- `FUN_00146f44`: address comparisons for the pencil;
- `FUN_00134788` and `ecran057_entree`: they write at positions 0x15BC02 and 0x15BC30 of this area, outside the Pip-Boy data.

**Ranges programmed by the flasher** (CARTE §3): 0x40000–0xEFFFF, 0x120000–0x15FFFF, 0x1B0000–0x40FFFF, and 0x160000 under a condition. All our areas are in them [V]. No patch falls in 0xF0000–0x11FFFF or in 0x160000–0x1AFFFF [V]. Step 5 (code 0x40C000, data 0x40D000–0x40FFFD) stays in 0x1B0000–0x40FFFF, just before the CRC at 0x40FFFE [V, according to the constants of `pipboy.py`].

`patch.py` pads with spaces an "après" (after) shorter than the "avant" (before). The 143 patches of `v1.json` have equal lengths, so nothing is padded by mistake [V].

## 2. Flash written at run time

**Flash commands**. The AMD-type sequences (0x400AAA/0x400554 and 0x4AAAA/0x45554) exist only in the flasher block 0x15C000–0x15DFFF. They are copied and executed in RAM [V]. The RAM trampolines are called only by the two original sites [V].

**Writes at run time** [V]:
- 0x160000: wallpaper;
- 0x180000 and 0x190000: settings log;
- 0x1A0000: 0x2468 bytes, sites 0x8F67C and 0xA91FC;
- 0x410000 and 0x420000: second log (data 0x8385D900, table 0xD5588);
- 0x430000: 0x64 bytes, site 0x9322C.

**Sectors**. They are 64 KB, except for (addr & 0x3F0000) == 0x3F0000: 8 sectors of 8 KB (table 0x83CE0154/0x83CE0174) [V]. No erasing targets 0x3E0000–0x40FFFF [V]. The hooks and the slots (0x3F3000–0x3FE57E) are in the 8 KB sectors, which are never erased outside an update [V]. Step 5 is in the sector 0x400000–0x40FFFF. The nearest sector written at run time is 0x410000, separate [V].

**Concurrency**. The writes are done under `loc_cpu`. No task runs during this time, so the hooks cannot read the flash while it is being programmed [V].

**Update**. The flasher erases everything, then programs. It ends with 0x40000–0xEFFFF, the code [V]. An interruption during an update does the same damage as with a Nikon firmware: V1 changes nothing there.

## 3. Persistence of Programme and Si trop sombre (block 10)

**Format of the log** [V]:
- records `{id u16, length u16, data}`, validated by 0xAA55 with a generation counter;
- **no checksum of the data**;
- a record is read back only if its length equals that of `tblBlocsReglages`. That of block 10 is 0xC, unchanged;
- a modified block is detected by a byte-by-byte comparison between the RAM and the flash. Changing 0x24E or 0x24F therefore does trigger a rewrite.

**Bytes unused by Nikon** [V]. No access to 0x83CED24E or 0x83CED24F, according to three searches:
- grep of the pseudo-C;
- tracking of the registers loaded with a base between 0x83CE9000 and 0x83CED253, over 600 instructions. Positive control: 18 accesses found on known neighboring bytes;
- calls that pass a pointer in 0x83CED000–0x83CED24F: these are only copies of 5-byte names.

**"Réinitialiser" (Reset)**. Nikon's resets (`FUN_001437ea`, `FUN_00143478`) do not touch these two bytes. Programme and Si trop sombre therefore keep their value [strong H: read in the code, not executed]. This is an interface discrepancy, not a danger.

**First startup** [V]: the area is in the BSS (0x83CE9018–0x83D02147), set to zero at startup. The code of the menus bounds the value read. With the log of the old firmware, these bytes were 0, since Nikon never writes them: the first startup after the flash therefore gives 0/0 [strong H].

## 4. The two hooks

### 4.1 Hook 1: `preglage_crochet` (0x3F3000)

**Call site 0x4B5B2**, in `isp_chargerPuce` [V]:
- the sequence is LDI:32, CALL:D @R12, then MOV R10,R4 in the delay slot. Only the constant changes, the slot remains Nikon's;
- on return, MOV R4,R10, and the curve copies that follow use R10;
- R8 (0x40010000) and R9 (record + 0x26C) are preserved.

**Body** [V]:
1. ST RP, ST R8, MOV R4,R8, call to the original function 0x323C22.
2. Tests:
   - PSAM mode (+0x5A>>4 < 4);
   - `_DAT_83eb3d3c` == 0 ;
   - optimization mode → slot (table 0x3F3210);
   - index `_DAT_83eb3ab4` < 18, by BNC (unsigned);
   - `k` = table 0x3F3220, base = table 0x3F3234.
3. 16-bit STH copies:
   - 9 values to 0x40010022 (camera matrix, sign + magnitude bit 0x400);
   - 64 to 0x4001E400 (sectors, bit 0x200);
   - 9 to 0x40010034 (YCbCr, bit 0x200).
4. R4 = base + 0x380 (curve), then LD @R15+,R8; LD @R15+,RP; RET.

No delay slot, no multi-word instruction in a forbidden position [V]. The writes have the same width as Nikon's on these registers [V].

**Values** [V]:
- real recipes: maximum of the matrix 995 (slots 1 and 2), 979 (slot 0), 309 and 415 (the two B&W);
- no bit outside the mask 0x7FF;
- sectors ≤ 0x21E;
- BT.601 YCbCr identical for all 5.

Nikon goes up to 969 at most. The bound of the register (1023) is respected, and the generator ensures it (`signe_grandeur` with an assert). Nothing says that an internal stage of the chip saturates between 969 and 1023 [H]: low risk.

**Context** [V]: the hook is called from the development task (task 8) and from the paths `FUN_0004ae0e`, `FUN_0004ae5e` and `FUN_0004aeae` (retouches). Never in an interrupt. The hook writes no static variable, only registers of the chip. A re-entry would therefore leave no inconsistent state.

**Risk (4b)** [V for the code]:
- the matrix index `_DAT_83eb3ab4` (0 to 17) and `_DAT_83eb3d3c` are **globals**;
- `image_parametres` sets them for the current photo;
- `FUN_0004b168` skips `image_parametres` if the record already has its parameters (+0x1D & 0x40). This is the case of the paths coming from task 16 and of the burst;
- `isp_chargerPuce` can then run with the globals of another photo.

The record keeps the balance information at +0x3A4 [strong H], but the hook does not read it. Possible effect [H]: in a burst with auto balance, the matrix of a photo can come from the balance of the previous one. It would be a color shift, not a crash.

Correction: draw `k` from the record (+0x3A4, or a free byte of the record filled by a third hook after `couleur_chargerMatrice`, `FUN_0031b362`). Test: §8.1.

### 4.2 Hook 2: `preglage_reglages` (0x3F30C8)

**Site 0x31B22E**, in `FUN_0031b22e` [V]: ST RP; LDI:32; CALL @R12, without a slot; LD RP; LDI #1,R4; RET. Only caller: `image_parametres` (0x31A64E).

**Body**, disassembled in the build with the real recipes [V]:
1. ST RP, call to `modesScene_reglages` (0x31ED1A).
2. R1 = *(0x83EB5864), then the same tests as hook 1. `_DAT_83eb3d3c` is read **after** `modesScene_reglages`, which sets it: here, the order is the right one.
3. Slot < 5 (CMP #5 + BGE: signed, but R0 comes from an LDUB, so it is 0 to 255).
4. `tbl_reglages` (0x3F3248, 4 bytes per slot): 32-bit ST of the sharpness into 0x83EB3D20, of the saturation into 0x83EB3D44 and of the tone into 0x83EB3D50.
5. LD @R15+,RP; RET.

Registers touched: R0–R2, R12, R13, all free in the Softune convention [V].

**Width** [V]: in the pseudo-C, Nikon accesses these three variables only in 32 bits (`_DAT_83eb3d20`, `_DAT_83eb3d44`, `_DAT_83eb3d50`). No access to an inner byte or halfword (0x…51 to 0x…53, 0x…21 to 0x…23, 0x…45 to 0x…47). Nikon copies the tone into the record +0x2C, bits 2 to 4 (`(tons & 7) << 2`). The metadata will therefore say "Normal".

**Tables** [V]: `04 01 01 00` × 5, that is sharpness Medium high, saturation Normal, tone Normal. The Nikon slots not recycled hold 0xFF in the slot table, so the hook does not apply.

**Emulator**. The scenario `preglages-v1` replayed on the build with two hooks gives 136 checks passed and 5 failures. The 5 failures concern the tone byte 0x83EB3D53 and byte +3 of the sharpness 0x40010054. They are expected: the scenario was updated for the tone after this build. It is not a defect [V]. The scenario was not replayed on the build with the real recipes in this review.

## 5. Forgotten paths

- **Auto and scenes** (+0x5A>>4 ≥ 4): both hooks exit immediately. Nikon rendering [V].
- **Nikon and Custom**: slot 0xFF, factory rendering [V]. Color mode II and color mode can be set only in Custom, so there is no conflict with V1 [V].
- **Factory B&W**: its slot (mode 6) is recycled as HP5. No more original Nikon B&W [V]. This is intended, but the tutorial must say so.
- **D-Lighting, Trim, Image overlay, wallpaper** (screens 110, 116, 142, 158, 160, 166): `isp_lancer` always redevelops from the RAW (tables 0xC656C–0xC65FC, sensor sizes 0xBE0×0x7D0…), through `FUN_0004ae0e`, `FUN_0004ae5e` and `FUN_0004aeae` [V]. Hook 1 therefore acts there, according to the mode of the record, subject to reservation 4b. This is the intended behavior, since the retouched JPEG keeps the V1 rendering [strong H].
- **Monochrome, Filter effects**: they probably go through the resizing engine 0x40020000, without the matrix [H].
- **Double application** [H]: test on the camera. Apply D-Lighting to a JPEG taken in Chrome. If the colors shift compared with the original, the rendering has been applied twice. The retouching paths will then have to be excluded from hook 1.
- **NEF alone and NEF+JPEG**: the RAW data is not touched. The preview embedded in the NEF comes out in V1 rendering [strong H]. The metadata keeps the optimization name of the recycled Nikon slot, with the sharpness and saturation really applied (`passe-critique-v1.md`).
- **Preview and thumbnails**: they are produced by the same development, hence in V1 rendering [strong H].

## 6. Rescue route (Firmware version, update)

### 6.1 What has not changed [V]

- The update code, the flasher, the check of the CRC and of the signature, the expected file names.
- The menu headers 0x15AEC0, 0x15B040 and 0x15B080.
- Entries 105 ("Firmware version", 0x140FE4/0x141014) and 106 ("Version up", 0x141376/0x141398) of `tblEcrans`.
- Table A of the messages.
- The relocated French labels are identical: "Version du firmware" (Firmware version), "Version/MAJ" (Version/update), Oui (Yes), Non (No).

Two flashes of probes succeeded on the camera: a same-version update from a modified firmware is accepted. The hooks act only during the development of an image, not on these screens [V].

### 6.2 What is not proven

- The scenario `pipboy` reaches the CONFIG tab, but **no scenario opens screen 105**, let alone the confirmation of 106 [V].
- If a Pip-Boy screen crashes on entry and MENU reopens the last memorized tab, the user can no longer reach CONFIG [H]. The menu is then of no use any more, and the rescue route with it.

### 6.3 Step 5 (not reviewed): it puts modified code on the rescue route

Step 5 diverts 11 drawing functions with trampolines:
- `FUN_0007d72a` (rect, 424 calls in the pseudo-C);
- `FUN_0007e0a0` (gradient);
- `FUN_0007cde2` and `FUN_0007d00e`;
- `FUN_0007c904` (icon);
- `FUN_0007f5e4` ;
- `FUN_00146f44` (title);
- `FUN_00146c48` and `FUN_0014777c` (tabs);
- `FUN_00149220` and `FUN_0014947c` (messages).

Yet [V]:
- `ecran105_action` calls `FUN_00149220`;
- `ecran106_action` calls `FUN_00149220` and `FUN_0007d72a`;
- `FUN_0007d72a` has 117 callers, which makes it a primitive common to almost all the screens.

With step 5, a defect in this code would therefore prevent the update confirmation from being displayed. The variables of step 5 (`VARS` = 0x83CE75CC) are the RAM copy of 0x15BAE0, a box of step 4 that V1 no longer reads, according to the comment in `pipboy.py` [not verified].

Correction:
- in each trampoline of step 5, hand back to the original Nikon function when the current screen is 105 or 106;
- failing that, an emulator scenario that goes up to "Yes" of 106 with step 5;
- do not flash step 5 before.

### 6.4 Recourse if the menu crashes

**Before flashing** [H, precautions]:
- leave the menu open on CONFIG › Firmware version: it is the screen reopened by MENU at startup;
- prepare a second SD card with the original `BD400111.bin` and `AD400111.bin`;
- flash in stages: Pip-Boy menu alone, back to the original, then V1. Each stage proves that the rescue route works from the modified firmware.

No other known recourse outside the menu: neither a button combination at startup, nor an automatic update from the card [H: not searched in detail in this review]. Otherwise, what remains is Nikon's after-sales service or hardware reprogramming of the NOR. A firmware that dumps the flash, flashed once, would give a reference image of the real camera [suggestion].

## 7. Other risks

- **CRC and checks** [V]:
  - CRC16 XMODEM of the whole file = 0 (bytes 0x40FFFE–0x40FFFF), for the build with two hooks as for the build with the real recipes;
  - size 0x3D0000;
  - signature "Q330FirmwareSignature" in its place, through the pointers 0xEFBF0/0xEFBF4;
  - no other integrity check seen on the code or the data [H: no exhaustive search].
- **Other languages** [V]:
  - the recycled entries display Nikon labels from other menus;
  - help texts 141–144 = B[141..144] = C[0..3]: these are the help titles of the scene modes, well-formed strings, without an out-of-table pointer;
  - no crash expected, but an inconsistent interface outside French.
- **My menu mode**: the Nikon list is filtered from 0x83CE53EC and the My menu entry is removed from it [V]. A camera set to My menu before the flash starts in a mode whose entry no longer exists [H: low risk, to be tested §8.4]. The Simple mode has not been tested.
- **First startup with the settings of the old firmware**: the lengths of the log are unchanged, so all the blocks are read back [V]. Programme and Si trop sombre are 0 (§3). A camera set to the factory B&W goes to HP5 [V].
- **Procedure** [V]:
  - `build/BD400111.BIN` is dated October;
  - `build/v1` (CRC 95c6) does not have hook 2 and differs by 115 bytes from the build reviewed;
  - `patchs/preglages-v1.json` does not have hook 2;
  - at least six different BINs exist in the scratchpad (`build-nettete`, `build-tons`, `build-temoin-reglages`, `verif-v1/vraies`, `bandeau/fw/menu4`, `menu5`).

  The risk is flashing a file that is not the one that was tested. Correction:
  - regenerate a single final build in `build/v1` from an up-to-date `patchs/v1.json`;
  - note its sha256 in the README;
  - replay all the scenarios on this exact file;
  - copy this file to the card, and check its sha256 on the card.

## 8. Tests to add to the emulator

1. **Stale global (4b)**. Record A with matrix index k = 1, `image_parametres` on a record B with k = 4, then `isp_chargerPuce` on A. Expected result: the matrix of A (k = 1) in 0x40010022. The test must fail with the current hook, otherwise the hypothesis is false.
2. **Rescue route**. Navigation MENU → CONFIG → Firmware version (105) → Version/update (106) → confirmation screen, without validating. To be done on the V1 build, then on the build with step 5.
3. **English language**. All the Pip-Boy entries, with the ? button (help) on each new entry.
4. **Startup in My menu mode and in Simple mode**, with the RAM prefilled as by the old firmware.
5. **Reading block 10 back** from a log written by the original (bytes 0x24E and 0x24F at 0), then at 3 and 1, then "Réinitialiser": observe that the values remain.
6. **Retouches**. D-Lighting, Trim and wallpaper with `appel` on a V1 record: note the registers of the chip and count the passages through hook 1.
7. **Extreme values**. A synthetic recipe at ±1023 and one at 0: the hook writes exactly these values.
8. **Replay everything** (`pipboy`, `preglages-v1` and the navigation scenarios) on the final build, identified by its sha256.
