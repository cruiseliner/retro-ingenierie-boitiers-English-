# Updating the D40's A processor: can one go back?

October 2026. [V] verified in the code (B addresses = offset + 0x40000, A = offset + 0xC0000) or in the emulator of the B, [S] external source, [H] hypothesis.

## Verdict

**No rescue route independent of the A.** The code that receives and writes the new firmware is that of the A in place: its link, its task 2, and a flasher stored in its flash, erased then rewritten at each update. There is neither a protected loader nor a preserved boot area [V]. The B needs a living A to start its interface, for the arrow buttons, for the battery, and even to flash the B [V]. **An A that does not start is a camera lost as far as the card is concerned**; only hardware reprogramming would remain [H].

## 1. Update path

**B side** (read, then played in the emulator, §3):
1. `maj_chercherFichiers` (0xAB5CC) takes `BD40????.BIN` if it exists, otherwise `AD40????.BIN`, opened by `majA_ouvrir` (0xABC6E). Size **0x40000 or 0x40002**; 6 header bytes read for the display (0x83CEE984). Neither a signature nor a version comparison [V].
2. Screen 106 opens only if the battery byte **0x83CE950C** has its bits 6-7 at 3 (or at 1 with low bits < 2). Otherwise, message 0x6020 or 0x6021. **This byte comes from the A** (command 0x03) [V].
3. Yes: `0x1416DC` starts `maj_executer` (0xAB88E). The file is loaded at 0x81000000. **CRC16 of the whole file = 0, only if the size is 0x40002**; at 0x40000, no check [V].
4. `0xABA80` puts 0x40 in 0x83CE950B, sends **command 0x0D**, then waits for **0x0E** (0x83CE9508), **without a timeout**:
   - bit 3: refusal, back to the menu;
   - bit 1: success, settings saved, 5 s, switch-off (`0x40064(0xFFEF)`);
   - bit 2: error, **switch-off without a new try** [V].
5. During the transfer, the end of 0x0E (0xAA1EC) puts task 14 in transfer mode. The A requests each block with **command 0x0F**: n = 2 and number N (states 0xE–0x10, 0xAAC62–0xAAD02). The B sends back **128 bytes from 0x81000000 + N×128**, without a bounds check, then a checksum [V].

**A side** (v1.11):
1. 0x0D arrives at 0x3D295. `0xCEDF4` answers in 0x3D296: bit 6 agreement, bit 3 refusal (0x3D0A9 bit 7). Then `0xCEE4C` → `0xF8114` starts **task 2** (0xF8136) [V].
2. `0xF8000` stops tasks 1 and 4–11, sets ILM to 0x10, **copies 0xF3000–0xF3AFF into RAM at 0x3D400** and jumps there [V].
3. The flasher requests block 0 and reads **byte 0x40 of the new file**:
   - at 1 (v1.11 and v1.12): it writes 0xC0000–0xEFFFF, 0xF0000–0xF3FFF and 0xF8000–0xFFFFF, and **keeps 0xF4000–0xF7FFF**;
   - otherwise: it writes everything, this area included [V].
4. It first erases all these areas (AA/55/80/AA/55/30 at 0xD5557/0xCAAAB, registers 0x7000/0x7004, at most 10 tries), then programs block by block while watching DQ7 [V].
5. It reports with 0x0E: 0x42 if all is well, otherwise 0x14 (erasing), 0x24 (programming) or 0x04 (link). Then it **loops without restarting**, writing 0x11 at 0x57D, probably the watchdog [V].

Written: offsets 0x00000–0x33FFF and 0x38000–0x3FFFF (1,920 blocks), reset and kernel included; the CRC does not go to the A [V].

**Area 0xF4000–0xF7FFF.** 0xFF in the files, data specific to the camera in the device: `0xC1E92` reads two keys there (0xF4000, 0xF4028) for the NEC CIPHERUNICORN encryption (0xF1B74) [V]. Their use is unknown [H].

## 2. The v1.12

Downloaded: `F-D40-V112W.exe` (RAR archive, opened with `unar`) → `AD400112.bin`, 262,146 bytes [S][Nikon](https://downloadcenter.nikonimglib.com/en/download/fw/6.html). Compared with 1.11 [V]:
- header `01 12 01 00 09 01 16 13` (against `01 11 00 00 08 02 14 10`);
- byte 0x40 at 1, CRC16 of the whole file = 0, 0xF4000–0xF7FFF at 0xFF, reset at 0xC0042;
- **flasher and copier identical to the byte**;
- the rest is recompiled.

Raw image of the 256 KB followed by the CRC; flasher frozen. The version displayed comes from bytes 0–2 of the A (`0xD1AD2`) [V]. Nikon asks for a B at 1.11 and warns that an interruption can damage the camera [S][guide](https://nikonimglib.com/europe/kdb/en/2009/27321/En/d40d40xa_win_en_ABF.html).

## 3. The B needs the A: trials in the emulator

Original B firmware, copy of the emulator, configurable fake A [V]:

| Fake A | Interface | Screen 105 | Screen 106 |
|---|---|---|---|
| normal | yes | yes | refused if 950C = 0; opened at 0xC0 |
| mute | **no** (nothing is drawn, 12 tasks out of 17) | no | no |
| link active, nothing sent | no | no | no |
| without 0x14 or 0x19 | no | no | no |
| without 0x03 | yes | yes | **refused (battery)** |
| update played | — | — | blocks identical to the file; 0x42 → success, 0x24 → error |

- Task 15 waits for 0x14 and 0x19 **without a timeout** (`wai_flg` at 0x4D96C) [V].
- **The arrow buttons come from the A** (command 0x11); only MENU and OK are buttons of the B [V].
- **The update of the B also requires the A's agreement**: `0xAB9F8` gives up after 500 ticks [V].
- 0x14 and 0x19 alone are not enough (moment of sending, probably) [H].

## 4. Verdict according to the failure

| Failure of the modified A | Return through the card | Confidence |
|---|---|---|
| **Does not start** (before the link or the sending of 0x14/0x19) | **Impossible**, neither for the A nor for the B. What remains is the serial programming mode of the FRs with Fujitsu flash (MD and reset pins) [S][Fujitsu](https://www.mikrocontroller.net/attachment/529777/FLASHMCUProgrammerforFR.pdf), if the chip is one of them and if the pins are accessible [H], or the main board | high |
| **Crashes later** | Possible if the crash happens **after** the menu has been opened (with the A's arrow buttons) and the update started, link, task 2, copier and flasher being intact. The flasher runs with interrupts masked [V]. If the crash comes from a periodic job (metering, interrupt 0xC0444), we are back to the previous case [H] | medium |
| **Answers wrongly** | Wrong battery: update refused. Broken arrow buttons: menu inaccessible. 0x0D accepted then silence: the B waits endlessly; it can be switched off without damage if the erasing has not started [V] | medium |
| Interruption or error during writing | Camera lost, as with Nikon's update [V] | high |

Precedents [S]:
- No known patch of the A for the D40, D40x, D60, D80, D3000 or D5000. The "block 0" patches of Nikon Patch (A of the D3100, D3200, D5100: batteries, LCD) target another chip (`nft/Nikon-Patch/LocalUI/D3100.cs`, `D5100.cs`).
- Simeon Pilgrim lost their D5100 with a test patch: "doesn't boot anymore", JTAG considered, main board at 50% of the price of a new one ([blog](https://simeonpilgrim.com/blog/2013/05/23/bricked-my-camera/)). No documented recovery.
- The Nikon Hacker wiki no longer exists except on archive.org ([announcement](https://simeonpilgrim.com/blog/2023/11/20/nikonhacker.com%20update/)). **The Wayback Machine cannot be reached from here** (connection cut): not read again.

## 5. Conditions for keeping the way back

1. **Never touch**:
   - the reset (0xC0042);
   - the kernel and the vectors (0xFEB00–0xFFFFF);
   - the link on the A side (table around 0xFB52C, 0xCEDF4, 0xCEE4C) and commands 0x02, 0x03, 0x11, 0x14, 0x19;
   - task 2 and the copier (0xF8000–0xF8964);
   - the **flasher 0xF3000–0xF3AFF**;
   - interrupt 0xC0444.
2. **Byte 0x40 at 0x01 and area 0xF4000–0xF7FFF never used**: it is never written. The "18 KB free" of `programmes-expo-iso-auto.md` contain 16 that are unusable. What remains free and without a reference [V]: 0xF2256–0xF2FFF, 0xF3B00–0xF3FFF and 0xFE0DC–0xFEAFF, i.e. 7.2 KB.
3. File of **0x40002 bytes with CRC**, never 0x40000 (accepted without a check). Verify that only the intended bytes differ from the original.
4. No modified code at startup or in the link: put it behind a **switch sent by the B, not memorized, off by default**. This way, a crashed A restarts on the original code. A setting memorized and sent again at startup (0x05, 0x07) would turn a crash into a crash at startup [H, based on V].
5. On the B side, keep intact screens 104–106, 0xAB5CC–0xABC6E, task 14 and tables 0xE482C and 0xE4B3C.
6. Go up in stages, battery full and without `BD40*.BIN` on the card:
   1. flash the original A again;
   2. flash an A that changes only data, with a marker version (header, byte 1) visible on screen 105;
   3. return to the original;
   4. only then, move on to code.

## 6. Unknowns and least risky means

| Unknown | Means |
|---|---|
| Chip of the A, serial programming, accessible pins | Markings on the photos of the main board (iFixit, repair manual) |
| The A's flasher facing a modified file | Play 0xCEDF4 → 0xF8000 → 0xF3000 in the emulator of the A (other investigation), with a fake B and a simulated flash |
| The real B facing a mute A; loop 0xA93B4 (A line high: task 14 blinks) | Emulator: delayed sendings, 0x50000104 forced in `D40Io` |
| Keys at 0xF4000; refusal condition (0x3D0A9 bit 7); watchdog 0x57D | Reading of the A's code |

Files: `scripts/`, `emu/` (fake A, scenarios), `sorties/*/journal.txt`, `telechargement/extrait/D40Update/AD400112.bin`, next to this report. Repository not modified.
