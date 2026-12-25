# Map of the D40's B firmware (v1.11)

Working reference, established in October 2026. Each fact carries its level of confidence:
**verified** (read in the code or the data, cross-checked), **probable** (a strong clue, no complete proof), **hypothesis** (lead to be tested). The addresses are those of the processor: address = offset in `firmware/BD400111.bin` + `0x40000`.

The verified or probable symbols are in [`desassemblage/symboles.tsv`](desassemblage/symboles.tsv) (address, name, type, confidence, proof), applied to Ghidra by `D40Setup.java`. Everything can be regenerated from the binary:

```
desassemblage/regenerer.sh <working folder outside the repository>                 # import + complete analysis
desassemblage/regenerer.sh <working folder outside the repository> --sans-analyse  # project already analyzed
```

Output: `d40-tout.c` (pseudo-C of the 3,188 functions of the B, each preceded by `//@@ address name callers:`), `a-tout.c` (the 1,133 of the A), `appels-systeme.tsv` (~1,620 kernel calls, with the calling function), the Ghidra project; and in `desassemblage/`: `ecrans.tsv`, `menus.txt` (menu tree), `liaison-a.tsv` (commands to the A). From scratch: 1 min 30 on the Mac Studio (verified in October 2026).

## 1. Layout of the file (4 MB, loaded from 0x40000 to 0x40FFFF)

| Range | Contents | Confidence |
|---|---|---|
| 0x040000–0x0C3FFF | Main code (tasks, PTP, interface, files, flash) | verified |
| 0x0C1400–0x0C35FF | REALOS real-time kernel (Softune, µITRON 3) | verified |
| 0x0C3A88 | CRC16 table | verified |
| 0x0C4000–0x0E2FFF | Data: curves, PTP tables (0xD9EC4…), service strings | verified |
| 0x0E4B80–0x0E4BD8 | File names: wallpaper, `AD40????.BIN`, `BD40????.BIN`, `A:\MISC\AUTPRINT.MRK` | verified |
| 0x0EA85C–0x0EAE03 | Kernel configuration (tasks, semaphores, flags) | verified |
| 0x0EB000–0x0EFBEF | Empty (0xFF), **written** by the update: 16 KB usable | verified |
| 0x0EFBF0–0x0EFFFF | Version and signature pointers, table of the 256 vectors (0xEFC00) | verified |
| 0x0F0000–0x11FFFF | 0xFF in the file, **never written** by the update (see §3) | verified |
| 0x120000–0x152FFF | Code (second block: interface, menus, playback) | verified |
| 0x1544C4–0x15D528 | Initialized data, copied to RAM at startup: menus (0x158500–0x15C000), screens (0x156644), flash driver, languages | verified |
| 0x15E000–0x15FFFF | Empty, written by the update: 8 KB usable | verified |
| 0x160000–0x16FFFF | Custom wallpaper: 16-byte header + JPEG | verified |
| 0x170000–0x1AFFFF | 0xFF in the file, **never written** by the update | verified |
| 0x1B0000–0x28AFFF | Graphics: palette (0x1B0000), glyph sheets (descriptors 0x1B01A0), fonts (widths at 0x1B05E4 and 0x1B064C), icons | verified (palette, fonts) |
| 0x28B000–0x31FFFF | Texts of the 15 languages (messages, help, labels) | verified |
| 0x30E000–0x325FFF | Image processing code (matrices, scene modes) | verified |
| 0x325000–0x393FFF | Image processing data (matrices 0x331B98, 0x33270E, 0x332888; index tables) | verified |
| 0x394000–0x3A3FFF | Code called from PTP (0x90C0, 0x90C2, 0x90CA) | probable |
| 0x3A4000–0x3E6FFF | Data | — |
| 0x3E7000–0x40FFFD | Empty (0xFF), **written** by the update: 164 KB usable | verified |
| 0x40FFFE | CRC16 of the file, on 2 bytes | verified |

## 2. Startup and memory

- **Reset** (`0xC0F90`, vector 0): sets up the bus and the memory chips, zeroes the BSS (`0x83CE9018`–`0x83D02147`), copies the initialized data from ROM `0x1544C4`–`0x15D528` to RAM `0x83CDFFB0`–`0x83CE9014` (constant offset **RAM = ROM + 0x83B8BAEC**), then calls `0xC1610`. Verified.
- Consequence: many `0x83CExxxx` addresses in the code designate tables in ROM. Example: the language table is at `0x15C7A4` in ROM and at `0x83CE8290` in RAM.
- **Memory**: `0x68000000` = internal RAM (kernel variables, task control blocks); `0x83xxxxxx` = external RAM (variables, task stacks from `0x83EB9308` to `0x83ED5B08`); `0x81000000` = large buffer area (the update file is loaded there whole). Verified.
- **Hardware registers** (blocks read in the code): `0x40010000` (conversion tables of the image processing, loaded by `0x4BE82`), `0x40020000`–`0x40021FFF` (resizing engine with a 3×4 matrix and two 8-bit tables), `0x40030000`, `0x40040000`, `0x40060000` (838 accesses, 50 functions; computes a 256-bin histogram, read at `0x40060400` by `0x12337E`), `0x40070000` (memory controller, set up by the reset), `0x400E0000`, `0x50000000` (processor ports). Exact role of each block: hypothesis.
- **Settings kept when switched off** (verified, October 2026): 12 RAM blocks described by `tblBlocsReglages` (`0xD5364`, {address, length}), including the color mode and the optimization mode (block 2, `0x83CED21A`), the language (block 1, `0x83CED0F8`), the custom settings (block 3) and the two custom curves. Log in flash at `0x180000` / `0x190000` (area never written by the update): `reglages_sauver` (`0x6B708`, through `0x403FA`, task 4) writes only the blocks that changed, `reglages_lire` (`0x6B44C`) copies them back at startup if the length is right. The V1 Pip-Boy menu stores Programme and Si trop sombre there (`0x83CED24E/F`, block 10, bytes never cited by Nikon's code). PERSO (Custom) › Réinitialiser (Reset) (screen 37, action `0x135536` → `reglagesPerso_reinitialiser`, `0x135570`) resets the custom settings, some bits of block 10 and `0x83CE974D`, then sends the settings to the A twice (`0x138546`); V1 also resets Programme and Si trop sombre to 0 there (`preglage_reinit`, verified in the emulator, scenario `reinitialiser`).

## 3. Firmware update: what is checked, what is written

Complete chain read in the code (verified):
1. `maj_chercherFichiers` (`0xAB5CC`) looks for `BD40????.BIN`, otherwise `AD40????.BIN`, at the root of the card.
2. `majB_ouvrir` (`0xABBFE`) requires a size of **0x3D0000 bytes** exactly.
3. `majB_verifierSignature` (`0xABCE4`) follows the pointer at `0xEFBF4` and compares 32 bytes with "**Q330FirmwareSignature**" (Q330 = internal code name of the D40), then reads 9 version bytes through the pointer `0xEFBF0`.
4. `maj_executer` (`0xAB88E`) loads the whole file at `0x81000000`, computes the CRC16 (`0x44CCC`, polynomial 0x1021, table `0xC3A88`) over the entire file including the CRC: it must be 0. Then it notifies the other processor and jumps to the flasher.
5. The **flasher** (`0x15CBE2`, executed from RAM at `0x83CE86CE` because the flash cannot be read while it is being erased) erases and programs **only**:
   - `0x040000`–`0x0EFFFF`;
   - `0x120000`–`0x15FFFF`;
   - `0x1B0000`–`0x40FFFF`;
   - `0x160000`–`0x16FFFF` (wallpaper) only if the 16-byte header in flash **differs** from that of the new file **and** is not `NIKOND40_WP_USER` (comparison `0x15D3AA`). A custom wallpaper therefore survives the update, and the factory wallpaper is rewritten only if its version changes (`WPVER01` → something else).

Consequences:
- **The areas `0x0F0000`–`0x11FFFF` and `0x170000`–`0x1AFFFF` are never written.** In the camera, they contain something other than the file's 0xFF. The processor's power-on vectors are at `0xFFC00` (FR default value), in this area: there is very probably a separate **boot loader** there, never updated, and data specific to the camera (settings, factory calibration). Probable. Good news for the risk: a failed B firmware does not overwrite this loader.
- **Free space really usable for additions** (written by the update): 164 KB at `0x3E7000`–`0x40FFFD`, 16 KB at `0xEB000`–`0xEFBEF`, 8 KB at `0x15E000`–`0x15FFFF`. Nothing elsewhere.
- What `patch.py` must respect: size unchanged, pointers `0xEFBF0` and `0xEFBF4` intact, CRC recomputed. This is already the case.
- The A branch (`AD40`, 0x40002 bytes, CRC also checked) sends the file to the other processor (`0xABA80`) then restarts. Probable.
- **The path in the menu** (verified in the emulator, scenario `secours`, October 2026): CONFIG (Setup) › Firmware version = **screen 105** (menu RAM `0x83CE6B2C`, ROM `0x15B040`). Its entry "Version/MAJ" (version/update) exists on screen only if `maj_chercherFichiers` returned 1 (file found on the card): without a card, the screen shows only the version. It opens **screen 106** (`0x83CE6B6C`, ROM `0x15B080`, No / Yes, highlight on No), provided the battery is sufficient: byte `0x83CE950C`, bits 6-7 = 3. Yes leads to **screen 104** (execution). `ecran105_action` and `ecran106_action` call `message_afficher` (`0x149220`) and `rectangle_remplir` (`0x7D72A`): any change to the interface must leave these screens to the original code (this is what the banner's airlock does, README "Pip-Boy menu"). The flasher itself calls nothing in ROM.

## 4. REALOS real-time kernel

- System call: `INT #0x40`, negative number in R12 (µITRON/Softune convention). The handler (`0xC1586`) jumps to `0xC157E + table[R12]`. 56 calls implemented, named `krn_<call>` by `D40Noyau.java`; the numbers match the list of the ghidra-fr60 module. Verified.
- **Static** objects (no `cre_tsk`): descriptors in ROM `{u16 count, u16 size, elements}`, read by `0xC275E`. **24 tasks, 29 semaphores, 15 event flags**, no mailbox, no pool, no cyclic handler. Verified.
- Most used calls: `set_flg` 458, `clr_flg` 423, `wai_flg` 217, `sig_sem` 87, `wai_sem` 77, `tslp_tsk` 68, `dly_tsk` 66, `sta_tsk` 29. The tasks talk to each other almost only through event flags.
- Counter-check of the table: for 11 tasks (1, 2, 3, 8, 12, 13, 14, 18, 20, 21, 23), the call `sta_tsk(n)` is 4 to 18 bytes from the entry read in the table; the others are started from the same module. Task 17 is launched from 4 places (`0x9BA5C`…).

| Task | Priority | Entry | Top of stack | Stack | Role |
|---|---|---|---|---|---|
| 1 | 12 | 0x6D8D0 | 0x83EB9308 | | |
| 2 | 10 | 0xAAECE | 0x83EB9B08 | 0x800 | |
| 3 | 16 | 0x406FE | 0x83EB9F08 | 0x400 | the lowest priority (background task) |
| 4 | **1** | 0x400F0 | 0x83EBA708 | 0x800 | the highest priority; writes to flash, strings `SYSTEMFIXADJUST`, `END_OF_Q330_CONFIG`: camera settings (probable) |
| 5 | 3 | 0x45624 | 0x83EBC708 | 0x2000 | |
| 6 | 2 | 0x4653E | 0x83EBCB08 | 0x400 | |
| 7 | 5 | 0x45F1A | 0x83EBCF08 | 0x400 | |
| 8 | 7 | 0x4A8A6 | 0x83EBEF08 | 0x2000 | **image processing**: reaches the color matrices, the scene modes, the hardware tables (probable) |
| 9 | 7 | 0x47D10 | 0x83EC0F08 | 0x2000 | |
| 10 | 7 | 0x47E86 | 0x83EC1308 | 0x400 | |
| 11 | 7 | 0x48464 | 0x83EC1708 | 0x400 | |
| 12 | 13 | 0x77686 | 0x83EC3708 | 0x2000 | strings `A:\DCIM`: image files (hypothesis) |
| 13 | 13 | 0x776D2 | 0x83EC5708 | 0x2000 | |
| 14 | 4 | 0xA9280 | 0x83EC5B08 | 0x400 | **serial link with the A processor** (verified, details in §10 bis) |
| 15 | 8 | 0x4D896 | 0x83EC7B08 | 0x2000 | |
| 16 | 10 | 0x14D804 | 0x83ECAB08 | 0x3000 | **interface**: language choice, histogram, 800 functions reached (probable) |
| 17 | 10 | 0x123606 | 0x83ECAF08 | 0x400 | |
| 18 | 8 | 0x694B2 | 0x83ECB308 | 0x400 | |
| 19 | 11 | 0x9343C | 0x83ECD308 | 0x2000 | |
| 20 | 9 | 0x78670 | 0x83ED1308 | 0x4000 | **memory card**: formatting, `NO NAME`, `NIKON D40`, `A:\DCIM` (probable) |
| 21 | 6 | 0x8E32E | 0x83ED3308 | 0x2000 | |
| 22 | 7 | 0x89A8C | 0x83ED5308 | 0x2000 | |
| 23 | 8 | 0x8BE7C | 0x83ED5708 | 0x400 | |
| 24 | 8 | 0x936E0 | 0x83ED5B08 | 0x400 | |

The roles come from the functions and strings reachable from each entry (call graph of the pseudo-C). The PTP handlers are called through pointers, hence invisible in this graph.

## 5. Texts and languages

- **Language table** at `0x15C7A4` (RAM `0x83CE8290`): 15 languages × 3 pointers. `langue_choisir` (`0x9B14E`) copies the triplet of the chosen language to `0x83CE3FF8` (A), `0x83CE3FF4` (B), `0x83CE3FF0` (C), and places at `0x83CE3FEC` a fourth table, D, which starts 31 pointers after C. Verified for the 15 languages. The menu's language number is not the index of the table (case 1 → index 3, Finnish).
- Order in the table: 0 German, 1 English, 2 Spanish, 3 Finnish, 4 French, 5 Italian, 6 and 7 (Japanese, Korean?), 8 Dutch, 9 Polish, 10 Portuguese, 11 Russian, 12 Swedish, 13 and 14 (Chinese?). The 11 Latin-script languages and Russian are verified on the title of the Playback menu; 6, 7, 13, 14 are hypotheses.
- Four tables per language: **A** 266 messages, **B** 141 help texts, **C** 31 help titles of the scene modes, **D** 602 menu labels (`D0` = `MENU VISUALISATION` (playback menu), `D34` = "Optimiser l'image" (Optimize image)). A, B and C start with a "number of lines" byte, the lines are separated by `\n`; D does not have this byte. Verified.
- **Text identifier** (16 bits, `texte_parIdentifiant` `0x7C1A0`): bits 13 to 15 = the table (`0x0000` D, `0x2000` C, `0x4000` B, `0x6000` A), bits 0 to 12 = the number. Example: `0x0022` = "Optimize image", `0x4049` = its help. This is what the menus store. Verified.
- **Length rule** read in the accessors (around `0x7C50E`): string `n` goes from `table[n]` to `table[n+1]`. There is no terminator. Verified.
- **Consequence for the interface**: a longer string does not fit in place, but **the whole table of a language can be rebuilt** in the free space (`0x3E7000`, 164 KB; a language takes ~36 KB), with texts of free length, and the language's triplet pointed to it. This is the route for renaming, and later adding, menu entries. Probable (the principle is verified, not yet tested on the camera).
- Accents: 2 bytes, `0x81` then a code (`0x21` é, `0x0F` É, `0x19` à, `0x20` è, `0x15` ×, `0x12` Ó, `0x0D` Ç, `0x0A` Ã, `0x1F` ç, `0x22` ê, `0x27` ñ, found from the context). Any byte ≥ `0x80` opens a 2-byte sequence; `0x0F n` changes the font (found while writing the banner titles, step 5 of the Pip-Boy).
- Tool: `outils/chaines.py` (`langues`, `liste --langue 4 --table D`, `cherche "MENU"`, `--self-test`); the 3rd column of `liste` is the text identifier.

## 5 bis. Menus

The whole tree is in data (ROM `0x158530`–`0x15C440`, copied to RAM), no menu is built by code. Verified on the binary and through the functions of the screens. Tool: `outils/menus.py` (`arbre`, `tsv`, `ecrans`, `--self-test`); complete tree in English in `desassemblage/menus.txt`, screens in `desassemblage/ecrans.tsv`.

- **173 menus, 576 entries, 143 screens.** Roots: Playback (`0x1592D0`), Shooting (`0x1598E0`), Custom settings (`0x15A380`), Setup (`0x15AEC0`), Retouch (`0x15BDC0`), plus Language, PictBridge and its settings.
- **Menu header, 32 bytes**: `+0` title, `+2` subtitle (text identifiers, `0xFFFF` = none), `+4` attributes, `+8` number of selectable entries, `+0xA` number of stored entries, `+0x12` **screen number**, `+0x14` parent menu, `+0x18` positions on the screen (list of `x<<16 | y`), `+0x1C` pointer to the entries (= header + 0x20). The pointers are RAM addresses (ROM + `0x83B8BAEC`).
- **Entry, 16 bytes**: `+0` icon (`0x8xxx`, index in `tblIcones` `0x157904`), `+2` label, `+4` help, `+0xA` global entry number, `+0xC` submenu (0 = none).
- **`tblEcrans`** (`0x156644`, 170 × 12 bytes, RAM `0x83CE2130`) indexed by the screen number: `+0` attributes, `+4` entry function, `+8` action function. The current menu is pointed to by `0x83CEE49C`; the highlighted entry is at `+0xC`. `D40Menus.java` creates and names the 167 functions (`ecranNNN_entree`, `ecranNNN_action`, `menu_action_XXXXXX` when it is shared); Ghidra did not find them by itself.
- **The values are not the positions**: the entry function of each screen reads the setting in a settings byte and places the highlight. Verified example, Optimize image (`ecran014_entree`, high nibble of `0x83CE957F`): 0 Normal, 1 Softer, 2 Vivid, 3 More vivid, 4 Portrait, **5 Custom, 6 Black-and-white**, whereas on screen Black-and-white comes before Custom.
- Custom settings (bytes `0x83CED224`–`0x83CED226`, same encoding as bytes `+0x2C`–`+0x2E` read by the image processing, verified screen by screen):

| Setting | Field | Values |
|---|---|---|
| Sharpness | `+0x2C` bits 5-7 (`d20`) | 0 Auto, 1 Normal, 2 Low, 3 Medium low, 4 Medium high, 5 High, 6 None |
| Tone compensation | `+0x2C` bits 2-4 (`d50`) | 0 Auto, 1 Normal, 2 Less contrast, 3 Medium low, 4 Medium high, 5 More contrast, 6 Custom |
| Saturation | `+0x2C` bits 0-1 (`d44`) | 0 Auto, 1 Normal, 2 Moderate, 3 Enhanced |
| Color mode | `+0x2D` bits 6-7 | 1 Ia, 2 II, 0 IIIa |
| Hue | `+0x2E` (`d34` − 3) | −3 to +3, no doubt in steps of 3° (probable) |

- **Screen attributes** (`tblEcrans +0`, read at `0x83CE2130 + 12 × screen`): bit `0x8000` = screen with tabs (`FUN_00146a08` then draws the background and the column through `menu_fond` `0x146EE2`, and erases the "?" help through `0x7EDF4`); bit `0x1000` = cursor in the list (at 0, it is on the tabs; `onglets_navigation` resets it to 0 when the tab changes). Verified in the emulator.
- **Current tab**: byte `0x83CE3FE8` (0 VISU (playback), 1 PRISE DE VUE (shooting), 2 PERSO (custom), 3 CONFIG (setup)). **Interface mode**: word `0x83CED23A`, which is 5 as long as a menu is displayed (verified throughout the scenarios; the other values were not noted).
- **The headers are modified while running** (`ecran019_entree` rewrites `+8`), hence their place in RAM. The initialized data are followed by the BSS: a menu cannot be added there. Two routes for one more entry: **reuse an entry of little use** (change label, icon, submenu and the screen function: data patch only), or copy a new menu into free RAM at startup (code patch). Hypothesis, nothing tested.

## 6. USB and PTP

- USB descriptors at `0x156E60` and `0x156E84`: Nikon (VID `0x04B0`), products `0x0414` (PTP, known to libgphoto2) and `0x0413` (mass storage, probable). Verified for the values.
- Three operation tables (opcode, 2 null bytes, address of the handler), all named in `symboles.tsv`: **19 standard** at `0xD9F54` (including `InitiateCapture` 0x100E and `FormatStore`), **12 Nikon** 0x90C0–0x90CB at `0xD9EEC` (including `InitiateCaptureRecInSdram` 0x90C0, `AfDrive`, `CurveDownload` 0x90C5, `CurveUpload` 0x90C6, `GetVendorPropCodes`), **4 MTP** at `0xD9EC4`. Verified.
- The presence of 0x100E and 0x90C0 with real code suggests that **shooting controlled over USB** exists in the camera. Hypothesis, to be tested with gphoto2.

## 7. Image processing

**Custom tone curve** (verified):
- Format of the block: **0x1044 bytes = 68 header bytes + 2,048 16-bit values** (a complete table, 12-bit output, 0 to 4095).
- `ptp90C5_CurveDownload` (`0x85072`) returns the RAM buffer `0x83E89310` if it is filled, otherwise a factory curve in ROM at `0xDC250` (empty header, S-shaped table from 9 to 4095).
- A second identical block at `0xDB20C` (table from 14 to 4095), not referenced directly.
- Since the camera stores the entire table, **any curve shape** can be sent through `ptp90C6_CurveUpload`, not only 19 points. Probable (remains to be verified by reading back a curve that was sent).

**Built-in tone curves** (verified, `outils/courbes.py`):
- `tonalite_construire` (`0x323C22`) fills the tone table of **4,096 12-bit entries** in RAM at `0x83EB586C`, according to the curve number (byte `+0x466` of the shooting settings). Then it adds, entry by entry, a signed 8-bit correction read in `0x33692E` (column chosen by byte `+0x6AE`).
- Numbers 0 to 20: 21 compressed curves at `0x34BC56` (2,047 bytes each). Numbers 0x2F to 0x35: 7 others at `0x348433`. Number 0x17: the custom curve.
- **Format** (`courbe_decoder`, `0x324306`): two starting values on one byte (tables `0x34BC41`/`0x34BC2C`, and `0x34842C`/`0x348425`), then a "second derivative" on 4 bits per point: `y[k] = 2·y[k−1] − y[k−2] + (q − 8)`.
- Proof that the decoding is right: the decoded curve 17 coincides with the factory custom curve `0xDC250`, and 50 with `0xDB20C`. The custom format keeps one point out of two; the difference is 1/4095 at most, on the interpolated points. Moreover, `courbes.py --self-test` re-encodes the Nikon curves byte for byte.
- Organization: groups of 7 contrast levels, the softest first, "Normal" in the middle (3, 10, 17, 50). The number is **`7 × group + level`**, and this same number also chooses the YCbCr matrix (21 matrices): contrast and saturation go together.
  - The group (`cd4`) comes from the setting `d48`: 0, 3 and 5 give group 0; 1 gives group 1; 2, 4 and 6 give group 2. **Group 0 = Ia, group 1 = II, group 2 = IIIa** (verified, see "Color mode" below).
  - The level (`cc4`, 0 to 6) comes out of the large parameter table `0x32AE90` (`parametres_lire` `0x31F6B8`: 5,880 32-bit entries, index `cd8·3 + cd4 + ce4·12 + ce0·84 + cdc·588 + s·2940`, level in bits 3-5). Verified:
    - the tone compensation gives a contrast class `ce4` (`couleur_parametresYcc`): Less contrast → 0, Medium low → 1, Normal → 3, Medium high → 5, More contrast → 6, Auto → a computed class (`0x83EB3E54`), Custom → 3 (the custom curve replaces the curve anyway);
    - the level is this class, minus 1 in the brightest scene class (`ce0 = 6`), and tightened to 1–5 in the highest ISO class (`cdc = 4`). Levels 2 and 4 are therefore used only in Auto and in these corrections.
    - Example: Normal in Ia → curve 3; More contrast in IIIa → curve 20.
  - Set 2 (47 to 53) is used when byte `+0x2D` indicates optimization mode 6, which is **Black-and-white** (verified through the menu, §5 bis). Its custom curve has its own buffer (`0x83E882CC`, default `0xDB20C`).
- The input is very probably **linear** (12 bits from the sensor): Normal returns 124/255 at 1/8 of full scale, the usual place of middle gray with ~3 EV of headroom. Probable.
- **Consequence: a film rendering without USB.** The curves of a group are replaced by an encoded curve, with `patch.py`. `courbes.py patch` makes the JSON from a measurement of `recettes/mesures/`: Normal curve of the D40 + difference (simulation − Provia). The rise to white thus remains that of the D40 (the raw Fuji curve leaves the whites gray, because the Fuji keeps ~6 EV above gray against ~3.5 for the D40). First patch: `patchs/classic-chrome-groupe0.json` (curves 0 to 6, encoding difference 1.9/4095, not tested). Group 0 is used by **color mode Ia**: Custom set to Ia, Softer, Portrait, and the scene modes Portrait, Child, Night portrait (verified through the tables below). Normal, Vivid, More vivid, Auto and Landscape do not touch it: they serve as a reference. Plot: `recettes/mesures/courbes-d40.svg`.

**Matrices**: see the README, "Color in the firmware" (`0x332888`, `0x33270E`, `0x331B98`); loaded by task 8. Choice of the camera → RGB matrix (`couleur_chargerMatrice`, verified for the logic):
- 3 groups of 6 according to `d48`: 3 → matrices 0 to 5, 1 → 6 to 11, 4 → 12 to 17; 0 and 2 change nothing here.
- Within a group (base `g`), according to the type of light (`cd0`) and a value bounded to 0x33 and 0x9D (`eb8`, no doubt the color temperature):
  - `g+0`: `eb8` ≥ 0x9D;
  - `g+1`: `cd0` = 1 or 4, between the two bounds;
  - `g+2`: `cd0` = 1 or 4, `eb8` ≤ 0x33;
  - `g+3`: `cd0` = 2;
  - `g+4`: other `cd0`;
  - `g+5`: if `_DAT_83eb5854` ≠ 0.

**Color mode ↔ `d48` ↔ matrices and curves** (verified end to end):
1. the Color mode menu (`ecran019_entree`) stores the choice in bits 6-7 of `0x83CED225`: Ia = 1, II = 2, IIIa = 0;
2. the image processing reads the same bits in `+0x2D` (`modesScene_reglages`): 1 → `d48 = 3`, 2 → `d48 = 1`, 0 → `d48 = 4`;
3. on return, `tblModeCouleurBits` (`0x3251C4`: `01 02 00`) rewrites these bits from the group `cd4`, the loop is consistent.

| Color mode | Bits | `d48` | Camera matrices | Curves (group) |
|---|---|---|---|---|
| Ia (sRGB) | 1 | 3 | 0 to 5 | 0 to 6 (0) |
| II (AdobeRGB) | 2 | 1 | 6 to 11 (close to identity) | 7 to 13 (1) |
| IIIa (sRGB) | 0 | 4 | 12 to 17 | 14 to 20 (2) |

**Optimize image presets** (`modesScene_reglages`, verified; values according to the table of §5 bis):

| Mode (value) | Sharpness | Tone | Color | Saturation | Hue |
|---|---|---|---|---|---|
| Normal (0) | Auto | Auto | IIIa | Auto | 0 |
| Softer (1) | Low | Less contrast | Ia | Auto | 0 |
| Vivid (2) | Med. high | Normal | IIIa | Enhanced | 0 |
| More vivid (3) | High | More contrast | IIIa | Enhanced | 0 |
| Portrait (4) | Med. low | Auto | Ia | Auto | 0 |
| Custom (5) | user settings | | | | |
| Black-and-white (6) | Normal | Normal | Ia | Normal | 0; `d1c = 1` (B&W path, `tblMatrices3`), `d18` = bit 0 of `+0x2D` |

**Scene modes**: code `+0x5A >> 4` on the B side, from 4 to 11; 0 to 3 = P, S, A, M. The same code is in `0x83CE9823` (high nibble), received from the A through command 0x14 (§10 bis). White balance forced to Auto (`cfc = cf8 = 0`).

| B code | A code | Mode | Sharpness | Tone | Color | Saturation | Hue | AF area | Flash |
|---|---|---|---|---|---|---|---|---|---|
| 11 | 15 | Auto | Auto | Auto | IIIa | Normal | 0 | closest subject | auto |
| 10 | 14 | Auto (flash off) | Auto | Auto | IIIa | Normal | 0 | closest subject | off |
| 9 | 13 | Portrait | Med. low | Auto | Ia | Normal | 0 | closest subject | auto |
| 8 | 12 | Landscape | Med. high | Auto | IIIa | Normal | 0 | closest subject | off |
| 7 | 11 | Child | Normal | Auto | Ia | Enhanced | +1 step | closest subject | auto |
| 6 | 10 | Sports | Med. high | Auto | IIIa | Normal | 0 | dynamic | off |
| 5 | 9 | Close up | Normal | Normal | IIIa | Normal | 0 | single point | auto |
| 4 | 8 | Night portrait | Med. low | Normal | Ia | Normal | 0 | closest subject | auto, slow sync |

Identity of the codes: verified by cross-checking, each row matching the D40 manual on four independent points (AF area of `modeScene_appliquerDefauts`, flash off of `flash_modesScene`, minimum shutter speed with flash of `expo_limiterVitesse`, physical order of the mode dial in `molette_versMode`); the Portrait mode takes over the sharpness, the tone and the color of the "Portrait" preset of Optimize image (saturation Normal instead of Auto). AF assist off in Sports and Landscape (bit 0x40 of `0x83CE974E`). The B code is the A code minus 4 for the scenes (probable: the conversion itself was not read).

**A "Street" mode**: replace the constants of one branch of `modesScene_reglages` (color, curves, sharpness) and, on the A side, the program line and the minimum shutter speed of the mode (§10). Candidate: a little-used scene mode, for example Child (B code 7).

**Loading the chip for each photo** (verified, played in the emulator in October 2026, scenario `preglages-v1`): `fiche_copierReglages` (`0x4793A`, task 5) copies the settings into the shooting record (+0x2C = `0x83CED224`…: +0x2D carries the color mode, bits 6-7, and the **optimization mode, bits 2-5**, as the menu stores them in `0x83CED225`); `image_parametres` (`0x31A0F8`) computes everything (`modesScene_reglages`, `couleur_chargerMatrice`, `tonalite_choisirNumero`); `isp_lancer` (`0x4B260`) calls `isp_chargerPuce` (`0x4B41C`), which copies the record into the registers then calls `tonalite_construire` (`0x4B5B2`). Format of the matrix and sector registers: **sign + magnitude** (bit 0x400 for the camera matrix, 0x200 for YCbCr and sectors). The index `_DAT_83eb3ab4` chooses both the camera matrix and the sector set. **What the record keeps of the photo** (verified in October 2026): `FUN_0004b168` calls `image_parametres` only if the record does not already have its parameters (+0x73C ≠ 2 and, unless requested, +0x1D bit 0x40 at 0; it sets this bit afterwards, `0x4B252`); otherwise the chip is loaded from the record as it is, and the globals may be those of another photo. Right after `FUN_0031b362`, `image_parametres` copies into the record block +0x498 (pointed to by `_DAT_83eb3a48`) a series of the photo's globals: +0x66 (record **+0x4FE**) = `_DAT_83eb3ab4`, +0x67 = `_DAT_83eb3ab0`, +0x68 = `_DAT_83eb3ab4` again. The records are copied as one block (loops of 0x734 or 0x738 bytes, including `0x5BC50`, which then sets bit 0x40). The path of the hard-coded matrices (`_DAT_83eb3d3c`) is not copied; it leaves `_DAT_83eb3ab4` as it is and puts the "daylight" matrix of the group (no. 1 or 13). Hook of the V1 presets on this call: README, "V1: code of the presets".

**Sharpness, saturation, tone and hue in the chip** (measured in the emulator in October 2026): the sharpness `_DAT_83eb3d20` (`+0x2C` bits 5-7, or constant of the preset) gives, through `FUN_003229ca`, the halfword `_DAT_83eb78ae` → record +0x3D8 → register `0x40010054` (Medium high: `0x012C` in Ia, `0x0156` in IIIa, `0x010E` in B&W; Auto in IIIa, emulator scene: `0x00D5`); the next halfword, `0x40010056` (`_DAT_83eb78be`), follows the tone, not the sharpness or the saturation: `FUN_00322504` (called at `0x321D28`) interpolates it in table `0x3471FC`, row = `_DAT_83eb3aac`, set in the code that chooses the matrices (`0x3211DE`–`0x321720`) and which follows the tone (Normal 4, Less contrast 7, More contrast 1, measured), column = `_DAT_83eb5858` bounded to 120, in steps of 12 from 60 on (probably the ISO, in 1/12 EV); in B&W (`d1c`), fixed table `0x3471ED`. Measured: Ia Normal `0x0087`, Less contrast `0x0057`, More contrast `0x0000`; IIIa Normal `0x006F`, More contrast `0x004B`; B&W `0x0015`. The higher the contrast, the lower the value. **Role not established**: the B's code only computes it and sends it to the chip, nothing says what it is used for (contrast or black level: neither can be read in the code). The hue (`_DAT_83eb3d34`, read by `FUN_00322606`) acts only on the YCbCr matrix: on a Custom in Ia, the 12 I/O pages touched were compared between 0° and +9°, only `0x4001003B`–`0x40010045` change; the tone changes only the YCbCr, `0x40010057` and the three curves. The saturation `_DAT_83eb3d44` chooses, through `FUN_003232d8`, the table of 1,024 values loaded at `0x4001EC00` (Enhanced and Moderate change it; Auto follows the brightness; B&W has its own): it therefore also acts outside the YCbCr matrix.

**Hardware tables loaded at startup** (`0x4BE82`, verified):
- `0xCA60C` (256 values, straight line 0→4095) to `0x40010200`;
- `0xC860C` (4,096 values, square root) to `0x40010400`;
- `0xC660C` (4,096 values, square) to `0x40012400`, `0x40014400` and `0x40016400`, one per channel no doubt.

This is the classic square root / square encoding of a 12-bit pipeline. Precise role: hypothesis.

**Family of 21 8-bit curves** at `0xD2750`–`0xD3B50` (256 bytes each): from very dark to very light, identity in the middle (`0xD3150`). They are loaded by `0x66510` into the engine `0x40020000`, two at a time, chosen by two index tables (`0xD3C50`, `0xD3CC9`, grid of 11 columns). Verified for the mechanism. Use (D-Lighting, retouch or display brightness?): hypothesis.

**JPEG compression**: standard quantization tables at `0xA23C4` (luminance) and `0xA2404` (chrominance). The hardware encoder is called by `0x49A7C` (640×480 for the wallpaper). Verified for the tables.

**Scene modes**: `modesScene_reglages` (`0x31ED1A`), tables above.

## 8. Custom wallpaper

`fondEcran_enregistrer` (`0xAB3D8`, verified):
1. resizes the chosen image to 640×480 (YCbCr 4:2:2);
2. encodes it as JPEG with the hardware encoder;
3. erases the 64 KB flash block at `0x160000`;
4. writes the header `NIKOND40_WP_USER` there, then the JPEG at `0x160010` (65,520 bytes at most).

The factory file contains `NIKOND40_WPVER01` and a 16 KB JPEG at this place: this is the original wallpaper. **A factory Pip-Boy wallpaper can therefore be put in the firmware**: replace this JPEG **and change the version in the header** (for example `NIKOND40_WPVER02`), otherwise the flasher does not rewrite the block (§3). Nor does it rewrite it if a custom wallpaper is saved: delete it first, or go through "Select wallpaper" with an image, which requires no flashing. Probable. The flash routines (`flash_effacer` `0x6B40C`, `flash_ecrire` `0x6B41E`) run from RAM.

## 9. Interface: palette and fonts

- **Fonts**: `0x1B064C` = width of each 1-byte character, `0x1B05E4` = pointers to the widths of the 2-byte characters (`0x81 xx`…), read by the text layout (`0x7C440`…). Verified.
- **Palette** at `0x1B0000` (verified): 104 entries of 4 bytes `00 Y Cb Cr`. Proof: `icone_dessiner` (`0x7C904`) takes the color of each tile from the table pointed to by `0x83CE3FD8`, which is `0x1B0000` (initialized from ROM `0x1584EC`); `osd_tracerBloc` (`0x7BD56`) writes byte 1 into the luminance plane and bytes 2 and 3 into the two chrominance planes. The order Cb then Cr is confirmed by the values: entry 1 (`46 58 F6`) is exactly pure red (235, 0, 0) in BT.601. A second palette of 3 bytes at `0xD87C3` is used when the caller imposes a color. The test `pipboy-palette.json` remains to be done to see which areas of the screen change.
- **Interface screen**: YCbCr 4:2:0 buffer at `0x83CE0230` (pointer): luminance 640×480 (row of `0x280` bytes), then two chrominance planes 320×240 at `+0x4B000` and `+0x5DC00`. Verified for the format.
- **Icons** (verified for the mechanism): `tblIcones` (`0x157904`, RAM `0x83CE33F0`) gives for each icon a list of 4-byte tiles: position (nibbles), color index in the palette, sheet and glyph number. The sheet descriptors (12 bytes: width, height, bits per pixel at `+6`, data at `+8`) start at `0x1B01A0` (pointer `0x83CE3FDC`). The menu entries refer to them by their icon number `0x8xxx`.
- **Drawing primitives of the menu** (arguments read on entry in the emulator, 1 unit = 2 dots): `rectangle_remplir` (`0x7D72A`, R4 = box {x, y, width, height} in units, R5 = color from `0xD87C3`); gradient of the selection bar (`0x7E0A0`, same box); texts `0x7CDE2` (x in dots at word 2 of the stack), `0x7D00E` (x in dots at word 1), `0x7F5E4` (called by `FUN_0013e58c`, x in units at word 1); `icone_dessiner` (`0x7C904`, x and y in dots in R6 and R7); `osd_tracerBloc` (`0x7BD56`, R4 x, R5 y in dots, R6 data 1 bit per dot, most significant bit first, continuous stream, 0 = transparent; R7 = dots per row; stack: height, Y, Cb, Cr). Verified (the Pip-Boy banner is drawn with it).
- **Menu colors**: tables indexed by 2 × style, style = `FUN_0004c1c2` (`style_courant`) = setting Setup › Info display format: 0 in Classic, 1 in Graphic or Wallpaper (`0x83CE987C`, set by `FUN_0004c1d4` according to `0x83CED0FF`, bits 6-7 or 4-5). Verified in October 2026, after the first flash ([`recherche/ecran-reel-composition.md`](recherche/ecran-reel-composition.md)). Each table therefore has two columns, set 0 and set 1; the roles below and the Pip-Boy palette were noted in set 1 only, hence the navy blue and green menus of the first flash (camera in Classic). Since step 6 of the Pip-Boy, `style_courant` always returns 1 (`0x4C1CE`: `C0 04` → `C0 14`). Tables: background `0xD8724`, thin line of the column `0xD8728`, text `0xD8744`, gray `0xD8748`, title `0xD8750`, help box `0xD8758`. The values are indices into palette `0xD87C3`. Verified.
- **Named menu functions**: `menu_fond` (`0x146EE2`, background and vertical line of the column at x = 0x26), `menu_titre` (`0x146F44`, text identifier, color), subtitle (`0x147216`, probable), `onglet_actifDessiner` (`0x14777C`), `aide_icone` (`0x7ED4E`, pictogram `0x8157`/`0x8158` at (6, 0xCF) units), `aide_effacer` (`0x7EDF4`, box (6, 0xCF, 0x1B, 0x1B)), centered messages `0x149220` and `0x14947C`.
- **Diverting an interface function** (step 5 of the Pip-Boy): 8 bytes at the entry, `LDI:32 #new,R12 ; JMP @R12` (NOP to finish); the trampoline replays the displaced instructions then `LDI:32 #next,R12 ; JMP @R12`. R12 and R13 are free at the entry of a function (ABI: R0-R3, R12, R13 disposable; R8-R11 preserved), R0 and R1 too when the original code writes them before reading them (reviewed in the code of the 11 diverted functions). In the emulator, the screen buffer pointed to by `0x83CE0230` is always `0x83BD6510`.
- **Shooting info screen**: its own style, `0x83CEE4BF`, computed by `FUN_0009b7ae` with the same formula (0 Classic, 1 Graphic, 2 Wallpaper; more than 2 → 0). Classic: everything is drawn by the processor (light cyan panel 0x6E, column 0x22, digits 0x71-0x74…), no JPEG. Graphic: JPEG background 640 × 480 from `0xDFBB2` (0x2602 bytes, 4:2:2, one DQT with two tables, standard DHT), copied to RAM by `FUN_000a6d70`, decoded by the codec `0x40030000` (`FUN_000690a4`, length `LDI:20` at `0xA6DE0`) and placed in the interface buffer by the engine `0x40020000`. Verified for the code (recherche/ecran-reel-composition.md). Step 6 of the Pip-Boy: style forced to 1 (`0x9B874`: `EC 02 C0 00` → `9F A0 C0 10`) and JPEG replaced by a black background with the same headers.
- Screens and menus: §5 bis.

## 10. A firmware: the exposure

The D40 has two processors. The B (this file) handles the image, the interface, the files, USB. **The A computes the exposure**: no table of shutter speeds in the B, and the list of the minimum shutter speeds of Auto ISO is in the A. Verified for Auto ISO, probable for the rest (metering, autofocus, shutter).

- `firmware/AD400111.bin`: 262,146 bytes, header `01 11 00 00 08 02 14 10` then "D40 Firmware A Copyright Nikon Corp.". FR processor too, with its own REALOS ("Softune REALOS/FR" in clear, 724 `INT #0x40` calls). Verified.
- **Loaded at `0xC0000`**: the 256 vectors are at the end of the file (`0xFFC00`, the FR default address), the last one (reset) is `0xC0042`. Verified. Ghidra: 1,133 functions, script `D40ASetup.java`, symbols in `desassemblage/symboles-A.tsv`.
- Also contains "CIPHERUNICORN-S COPYRIGHT (C) NEC CORPORATION 2006", a block cipher from NEC. Use unknown (authentication of an accessory?). Hypothesis.
- Final CRC16 identical to the B's (same computation). `patch.py` can now patch the A (`"firmware": "A"` in the JSON, offset = address − `0xC0000`).

**Update of the A and recovery** (verified in October 2026, [`recherche/etude-a/mise-a-jour-et-recuperation.md`](recherche/etude-a/mise-a-jour-et-recuperation.md)):
- B side: `maj_chercherFichiers` takes `BD40????.BIN`, otherwise `AD40????.BIN` (`majA_ouvrir` `0xABC6E`); size 0x40002 (CRC of the whole file checked) or 0x40000 (**no check**); command **0x0D**, then the A pulls the file in 128-byte blocks (**0x0F**, block number), report **0x0E** (0x42 success; error: switch-off without another try).
- A side: 0x0D received → `0xCEDF4` (accept or refuse) → `0xCEE4C` → task 2 (`0xF8136`) → `0xF8000` stops the tasks, copies the **flasher `0xF3000`–`0xF3AFF`** to RAM (`0x3D400`) and jumps to it; it erases and rewrites `0xC0000`–`0xEFFFF`, `0xF0000`–`0xF3FFF`, `0xF8000`–`0xFFFFF` (reset, kernel, vectors, itself) and keeps `0xF4000`–`0xF7FFF` (keys specific to the camera, read by `0xC1E92`) if byte 0x40 of the file is 1.
- **No protected loader**: a modified A that no longer starts cannot be reflashed through the card. And the B depends on the A: without commands 0x14 and 0x19 the interface does not start (task 15, wait without a timeout), the arrow buttons come from the A (0x11), the battery too (0x03, condition for the "Update?" screen). Verified in the emulator with a silent fake A.
- Space really free and rewritten by the update: `0xF2256`–`0xF2FFF`, `0xF3B00`–`0xF3FFF`, `0xFE0DC`–`0xFEAFF` (7.2 KB). `0xF4000`–`0xF7FFF` is never written.
- Nikon's v1.12 (`firmware/AD400112.bin`, header `01 12 01 00 09 01 16 13`): same format, flasher and copier identical byte for byte.

**Auto ISO and minimum shutter speed** (verified):
- Table `isoAuto_vitessesMini` at `0xFA876`: `336, 288, 240, 192, 144, 96, 48, 0`, in 1/48 EV with 0 = 1 s. These are the 8 choices of the menu in order (1/125, 1/60, 1/30, 1/15, 1/8, 1/4, 1/2, 1 s; labels D323 to D330 of the B, identifiers `0x0143` to `0x014A`).
- `expo_limiterVitesse` (`0xC441E`) bounds the shutter speed between a minimum and a maximum:
  - maximum `0x240` = 576 = 1/4000 s, or another limit in the flash modes;
  - minimum according to the exposure mode (`DAT_0003c3c0 & 0xF`): mode 8 → 1 s, mode 9 → 1/125 s, modes 10 to 15 → 1/60 s, otherwise 30 s; with Auto ISO active (`DAT_0003d0bc & 2`), the value of the table at the index set by the user (`DAT_0003d25b`).
  - The minimum per mode comes into play **only if the flash fires** (state `0x3C3C1 & 0x1F` = 3, 5 or 0xD; the maximum then becomes the sync speed, `expo_vitesseMaxFlash`): Night portrait 1 s, Close up 1/125 s, other scenes 1/60 s, P and A 1/60 s (30 s in slow sync), S and M 30 s. This is the table of the D40 manual. Without flash: 30 s, or the Auto ISO table if it is active (not in S or M). Verified.
- Just before the table: `36, 42, 48, 54, 60` (steps of 6, i.e. 1 EV in 1/6 EV): probably the maximum sensitivities of Auto ISO, ISO 200 to 3200. Hypothesis.

**Recipe for a Fuji-style Auto ISO** (not tested):
1. Replace the 8 values of the A with faster shutter speeds, for example 1/500 to 1/4: `432, 384, 336, 288, 240, 192, 144, 96`.
2. Rewrite the labels D323 to D330 of the B. They are contiguous (43 bytes in English): "1/500", "1/250"… fit in the space, by moving the pointers D324 to D330 in the D table of each language.

An "auto" minimum shutter speed tied to the focal length would require code in the A (the focal length is known there). The risk is specific to the A: if it no longer starts, metering and shutter are lost. It is not yet known whether the B can reflash it in that state.

**Modes, flash and programs** (A side):
- `molette_lire` (`0xC802C`): mode code `0x3C3C0` = `molette_versMode[position]` (`0xFAB38`: `00 01 02 03 08 09 0A 0B 0C 0D 0E 0F`). Bit 3 = scene mode. Codes: 0 P, 1 S, 2 A, 3 M, 8 Night portrait, 9 Close up, 10 Sports, 11 Child, 12 Landscape, 13 Portrait, 14 Auto without flash, 15 Auto: positions 0 to 11 follow the turn of the dial (P S A M, then the scenes from Night portrait to Auto). Verified for the table; identities by cross-checking (§7).
- **Flash**: setting chosen (`0x3C3C6`) → behavior, through `flash_modesPSAM` (`0xFAB44`, 4 × 5) and `flash_modesScene` (`0xFAB58`, 8 × 5); bits 1 rear curtain, 2 slow sync, 4 red-eye reduction, 8 flash off. In scenes, the rows Sports, Landscape, Auto without flash are all 8; Night portrait is in slow sync. Verified for the tables, meaning of the bits probable (it matches the 5 flash modes of the manual in P and A: normal, red-eye, red-eye + slow, slow, rear curtain + slow).
- **Exposure program**: `expo_programme` (`0xC3F84`) then one function per mode: P `0xC60E2`, S `0xC617E`, A `0xC61BC`, M `0xC61FA` (all bounded by `expo_limiterVitesse`); in scenes, two series of 8 functions: `0xC488E`…`0xC5616`, each calling its line `ligneScene_*` (`0xC48E0`…`0xC5674`, code and not a table: segments chosen according to Ev, with a slope), and `0xC58D6`…`0xC5F82` (`isoAutoScene_*`, the Auto ISO of the scenes; formerly named `progScene_*` by mistake). Choice through bit 0 of `0x3E1E0` (exact role unknown). Units verified: 1/48 EV, Tv 0 = 1 s, Av 96 = f/2, Ev = Tv + Av at the current ISO. `expo_ligneProgramme` (`0xC41C2`): in P without flash, two slopes of ½ around Ev 12, Tv0 = 1/125, 1/250 or 1/500 depending on the focal length (thresholds 57 and 138 mm). Portrait is capped at f/2.8 and Sports at f/2. Auto ISO: everything is computed in the A, the B sends only one byte (`0x83CE974F`, command 0x05); ceiling 1600 hard-coded. Details, custom lines, MTF, menus: [`recherche/programmes-expo-iso-auto.md`](recherche/programmes-expo-iso-auto.md).
- **Program lines of the project** (patch of the A, `outils/programmes_a.py`, developed in the emulator, not flashed; verified in the emulator): the P function calls its line through `LDI:20 #0xC41C2,R12 ; CALL @R12` at `0xC60F4` (constant diverted to `ligne_perso`, `0xF2400`); `expo_limiterVitesse` reads the minimum shutter speed of Auto ISO at `0xC452A`–`0xC453E` (`isoAuto_vitessesMini[0x3D25B & 0xF]`, R4 used from `0xC4546` on; detour to `vitesse_mini`, `0xF2480`). Aperture floor `0x3CCB9` (×8, read by `FUN_000c4680`, which bounds Av between this floor and Av max = `0x3D100` × 4), encoded focal length `0x3D0F0` (f = 5·2^(x/24) mm; 1/(f × 1.5) in Tv = 2x + 140). Of the 14 reads of `0x3D25B` (LDI:20), only `0xC452A` reads the low nibble; the others, bit 7 (Auto ISO active) or bits 4-6 (maximum ISO, tables `0xFA86C` and `0xFDE3E`). Read beyond its 8 slots, Nikon's table returns `0x000C` or `0x40xx` (nibbles 9 to 15). In 1.12: same code shifted by 0xF6 bytes, variables `0x3E1xx` shifted by 0x10, rest of the RAM and tables at the same addresses.
- **Autofocus**: the AF area is set in the B (`modeScene_appliquerDefauts`, §7) and sent to the A. The control of the AF module itself is not located.

## 10 bis. Link between the B and the A

Task 14 (`tsk14_prio04`, `0xA9280`), verified for the mechanics:
- **FR serial link 0 in synchronous mode** (`SMR0 = 0xB8`, `SCR0`, data in `SDIR0`), timer 2 as a timeout guard (`TMRLR2 = 32999`), handshake lines on ports `0x50000104` (bit 6, the A is ready) and `0x50000106`/`0x50000305`.
- **48 commands** (0x00 to 0x2F) described by `tblCommandesA` (`0xE482C`, 16 bytes): buffer in RAM, length, direction (1 = the B sends, 0 = the B receives, 2 = variable length), end function. Complete list with the callers: `outils/liaison_a.py --pseudo-c d40-tout.c`, result in `desassemblage/liaison-a.tsv`.
- **Exchange**: a task of the B calls `liaisonA_envoyerCommande(n)`; the command enters the queue `0x83CEE4FC` (flag `0x80`; `0x40` if it is already there, to send it again). Task 14 sends the command number, then the length and the data (copied to `0x83CEE85A`) with an addition checksum (probable); on reception, the bytes (`0x83CEE75A`) are copied into the command's buffer; then the end function is called. The A can itself request a command (`0x83CEE961`): the 28 "A → B" commands have no caller in the B.
- **Block 0x05 and its echo** (verified, October 2026, code and emulator): `liaisonA_preparer` (`0xA9516`) copies the block to be sent to `0x83CEE85A`; the checksum is made byte by byte on transmission (`0xAA9F4`–`0xAAA02`). The A answers with 0x06 (`0x83CE975B`, 14 bytes, copy of its block `0x3D259` made at `0x3D267`); the end of 0x06 (`0xA9BF4`) compares it with the B's block, and if they differ **copies the echo into the B's block** (the A is authoritative), then sends 5 again; `FUN_00132c3e` also sends again as long as the two differ (500 ticks). On reception of 0x08, `0xA9D88` copies `0x83CED100` bit 2 into bit 7 of `0x83CE974F` when the ISO changes and sends 5 again. **Startup** (`FUN_0004044c`, task 4, branch `0x50000105` bit 1 = 1): the B copies its backup `0x83CED254` (14 bytes, block 3 of the kept settings, written by `FUN_000403fa` from `0x83CE974D`) into `0x83CE974D`, then sends 1, 7 and 5; it is the B that is authoritative at startup. On the A side, command table around `0xFB528`, 12 bytes per command (variable, link buffer, lengths received and sent, timeout; order of the fields probable): 5 = `0x3D259` ← `0x3E53F`, 14 bytes received; 6 = `0x3D267` → `0x3E54D`, 14 bytes sent.
- Commands identified (probable):
  - **0x07**, B → A, 9 bytes at `0x83CE957B` (21 callers): the shooting settings (quality `957C`, white balance `957E`, Optimize image in the high nibble of `957F`); **0x08**, A → B, 9 bytes at `0x83CE9572`: no doubt the same block read back, the A keeping the settings (hypothesis: it is the one that has the EEPROM);
  - **0x05**, B → A, 14 bytes at `0x83CE974D` (30 callers): custom settings, including the mode (`974D`), AF assist (`974E` bit 6), the AF area (`9759`);
  - **0x0B**, B → A, 4 bytes at `0x83CE971D` (35 callers): the most sent command, role unknown;
  - **0x14**, A → B, 13 bytes at `0x83CE9823`: contains the mode code of the dial (high nibble of `9823`);
  - **0x24**, A → B, 196 bytes at `0x83CE9652`, and **0x1C**, 132 bytes at `0x83CE976F`: the largest blocks received (metering? lens information?), to be decoded.
- The exact format of the bytes on the wire (order, checksum) is in the interrupt handlers of the serial link, badly decompiled: to be read in assembly if one wants to listen to the link.

## 11. Not yet mapped

- The contents of commands 0x0B, 0x1C, 0x24 and of the other A → B blocks; the byte-by-byte format on the wire (§10 bis).
- The units of `expo_ligneProgramme` and the role of bit 0 of `0x3E1E0` (§10); the control of the autofocus module in the A.
- The two other fields of the parameter table (bits 6-10 and 11-15) and the computation of the Auto tone class.
- The role of the tasks without a clue.
- The regions `0x2D0000`–`0x2D2FFF` (no doubt text taken for code) and `0x394000` (code called by PTP).
