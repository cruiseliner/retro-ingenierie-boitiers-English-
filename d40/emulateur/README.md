# Emulator of the D40's B processor

Made in October 2026. It executes the real code of `firmware/BD400111.bin` (or of a patched firmware): startup, REALOS kernel, 24 tasks, info screen, menus, buttons. You see on screen what the camera would draw, and a code hook can be tried before flashing.

## Stages reached

| Stage | State | Proof |
|---|---|---|
| 1. Startup up to the kernel and the tasks | **reached** | 16 tasks started (`sta_tsk`) between 1.16 and 1.8 M instructions, including the interface (16); more than 1,500 kernel calls in 60 M instructions, without an exception |
| 2. The interface draws itself, PNG capture | **reached** | shooting info screen drawn by task 16 around 63 M instructions; menus captured (`scenarios/menu.txt`) |
| 3. Simulated buttons, navigation | **reached** | MENU, up, down, left, right, OK: you enter "Optimize image", choose "Softer", OK: byte `0x83CE957F` goes to `0x10` and the menu comes back with "SO"; then back to "Normal" |
| 4. A code hook executes without crashing | **reached in the emulator** | `tests/crochet-menu.json` (`ldi:32 #0x3E7000, r12 ; jmp @r12` in `ecran014_entree`) runs 3 times, the menu continues; `tests/crochet-delai-interdit.json` (the Nikon Hacker case, `ldi:32` in a delay slot) is refused |

```
$ python3 emulateur/d40emu.py verifier
…
===== summary
OK    startup, original firmware (code 0, expected 0)
OK    menus and buttons, original firmware (code 0, expected 0)
OK    valid hook (tests/crochet-menu.json) (code 0, expected 0)
OK    faulty hook, ldi:32 in a delay slot (must be refused) (code 2, expected 2)
```
Exit code 0 if the four results are the expected ones. 21 s for all four on the Mac Studio (37 to 45 million FR instructions per second).

## Running it

Prerequisites: a JDK 17 or later (Homebrew's is found on its own), `git`, Python 3. The emulator writes its PNGs itself.

```
python3 emulateur/d40emu.py --cloner verifier            # 1st time: clones nikon-firmware-tools and compiles
python3 emulateur/d40emu.py scenario menu                # captures in ~/Library/Caches/d40-emulateur/sorties/menu/
python3 emulateur/d40emu.py scenario menu-fr --firmware build/BD400111.BIN
python3 emulateur/d40emu.py patch patchs/pipboy-palette.json menu-fr   # patch.py in the cache, then the scenario
python3 emulateur/d40emu.py desassembler 0x143B46 20
```

- `--style classique|graphique|fond|tous` (October 2026): simulated Setup › Info display format setting, written at `0x83CED0FF` at 1 M instructions (`0x01`, `0x51`, `0xA1`; bit 0 left at its starting value). Default `classique`, the setting of Thomas's camera. `tous` plays the scenario in Classic then in Graphic, captures in `<output>/<style>/`, exit code the worse of the two. `verifier` plays in the first style requested.
- Everything that is compiled, cloned or captured goes into `--travail` (default `~/Library/Caches/d40-emulateur`, outside the repository); `--sortie` chooses the folder of the PNGs. `--verbeux` displays each exchange with the fake A and each command of the 2D engine.
- The compilation takes from nikon-firmware-tools only the classes needed (`javac -sourcepath`), Ant is not useful. It is redone when a `.java` in `java/` changes.
- `patch` goes through `patch.py` (original bytes verified, CRC recomputed); the firmware produced stays in the cache, nothing is written into `build/`.
- The JVM is started and waited for by the script: no process is left behind.

### Scenarios (`scenarios/*.txt`)

One command per line, `#` for comments. Durations in instructions (`K`, `M`).

| Command | Effect |
|---|---|
| `run 70M` | execute |
| `press <button> [press] [wait]` | press (4M by default), release, wait (4M) |
| `down` / `up <button>` | press down / release |
| `png <file>` | capture of the interface buffer (YCbCr 4:2:0 640×480, pointer `0x83CE0230`) |
| `a <cmd> [bytes]` | the fake A sends a command, with its data |
| `peek`, `poke8`, `expect8`, `expect32min` | read, write, verify the RAM (a failed `expect` gives code 1) |
| `watch <addr>…` | log each passage of the PC (with RP and R4) |
| `watchw <addr> <length hex> [max]` | log the writes in a memory range (`java/Surveillance.java`) |
| `sys on` | trace the kernel calls |
| `poke32`, `expect16`, `remplir <addr> <n> <byte>` | write a word, verify a halfword, fill an area |
| `expectegal <a> <b> <n>` | verify that n bytes at a and at b are identical (registers of the chip against a table of the ROM) |
| `copier <src> <dst> <n>` | copy n bytes (decimal, or 0x…): keep what the chip received in a reference case, for an `expectegal` further on (October 2026) |
| `appel <addr> [r4 r5 r6 r7]` | execute a function of the firmware until it returns, like a CALL: interrupts masked, separate stack (`0x83FF0000`), registers, PS and PC restored; guard if the stack is not restored (V1, October 2026) |
| `jusqua8 <addr> <byte> <button> <max>` | press the button (4M, then 16M of waiting) as long as the byte does not have the value, at most `max` times; failure (code 1) if it is not reached. Used to go to a tab or to the top of a list whatever the starting point (October 2026) |
| `ybrut <file>` | raw Y plane of the interface buffer (640 × 480 bytes); with a probe palette (entry i in gray of known luminance), says which entry of `0xD87C3` paints each dot (October 2026) |
| `onglet <n>` | go to tab n (`0x83CE3FE8`: 0 VISU, 1 PRISE DE VUE, 2 PERSO, 3 CONFIG) from the row of tabs, with ▶ if the firmware has the banner navigation (entry `0x131F8A` diverted), ▼ otherwise: the same scenario serves for both navigations. To enter the list, `press ok` (both) (October 2026) |
| `retour <addr> <value>` | the function at `addr` immediately returns `value` in R4, at each call (e.g. `retour 0xAB5CC 1`: `maj_chercherFichiers` "finds" an update file without a card) |
| `expecta <cmd> <i> <byte>` | byte i of the last frame of the command received from the B by the fake A, on the wire (October 2026) |
| `raza`, `expectcomptea <cmd> <min> <max>` | reset to zero, then verify the number of times the B sent a command (attempts lost in a collision not counted) |
| `etata <cmd> <bytes…>` | block that the fake A has already received (kept from before switching off): it sends it back as an echo (0x06 for 0x05) as long as the B has not sent anything else |
| `entree <addr> <or> [<and>]` | input pins of a port: value read = (memory & and) \| or. `entree 0x50000105 0x02` makes the startup take the branch of `FUN_0004044c` in which the B reads its custom settings back from flash (`0x83CED254` → `0x83CE974D`) and sends them to the A (commands 1, 7 and 5); without it, the emulator takes the other branch and the B sends nothing to the A at startup. The camera's is probably the first (hypothesis) |

Buttons (`java/Touches.java`): `menu`, `ok`, `play`, `up`, `down`, `left`, `right` are verified on screen; `b08` = help "?" held down (verified, `scenarios/preglages-fr.txt`); `info`, `b01`, `a0_01` (leaves the menu for the info screen, shutter release half-pressed?), `a0_02`, `a0_04`, `a1_01`, `a1_02`, `a1_10`, `a2_80` remain to be named. A button has to be held for at least two scans of task 15 (one every 1.3 M instructions): hence the 4M.

Scenario of the V1 presets: `preglages-v1.txt` (README, "V1: code of the presets"): each preset chosen in the menu, then the shooting chain played with `appel` (`0x4793A`, `0x31A0F8`, `0x4B41C`) and the registers of the chip compared with the tables by `expectegal`; sharpness, saturation and tone of each rendering (variables, registers `0x40010054`–`57`, table `0x4001EC00`) compared with a Custom set by hand, kept by `copier`; hue ±9°: page `0x40010000` identical outside YCbCr; Programme and Si trop sombre read back. Two records with different balances (A then B computed, chip loaded for A then for B): each keeps its balance. To be played with `--firmware <build V1>/BD400111.BIN` (151 checks, code 0). Scenario `reinitialiser.txt`: PERSO › Réinitialiser › Oui (Custom › Reset › Yes) puts Programme and Si trop sombre back to 0 (the PERSO menu is set from the tab column, right after startup, so as not to depend on their order).

Scenarios of the Pip-Boy menu: `pipboy.txt` (all the screens and the help texts, 6 stored values verified by `expect8`: Programme, on, minimum ISO, maximum ISO, minimum shutter speed, Si trop sombre) and `pipboy-batterie.txt` (battery levels sent with `a 2d`, byte 19). To be played with `patch patchs/menu-pipboy.json`.

Scenario `ecran-infos.txt` (October 2026, step 8): digits of the info screen (green value, dark ghost), settings mode (`info` button) and choice list on a black background, chosen box green. Both firmwares.

Scenario `navigation.txt` (October 2026, step 7): in CONFIG, ▲ scrolls back up before leaving the list (visible row `+0xC` and scroll `+0xE` of the menu), only the real first row leads back to the banner; in the Programme sub-screen, ▲ at the top wraps to the bottom as at Nikon. Firmware with the banner only.

Scenario of the rescue route: `secours.txt` (October 2026): from each of the 4 memorized tabs, CONFIG › Firmware version (screen 105) then "Update?" (screen 106, cursor on No), without answering, and back. Menus set to Full first (the startup is in Simple, without Firmware version), `retour 0xAB5CC 1` (no card), battery set to `0xC0` at `0x83CE950C`. At each step: menu pointer `0x83CEE49C`, mode `0x83CED23A` = 5, and 3 or 4 dots of the screen (Nikon's column present, title, bar). Captures `secours-<tab>-105.png` and `-106.png`. Must return 0 on any firmware, with or without the banner; a banner without the airlock makes it fail. The scenario `pipboy.txt` also checks the banner of step 5 (6 `expect8` in the screen buffer, plus 3 on its pointer, which is `0x83BD6510` in the emulator).

Scenarios of the Programme sent to the A (October 2026, step 9; `--firmware build/V5/2-ensuite-processeur-B/BD400111.BIN`): `programme-a.txt` (22 checks: command 5 goes out when a Programme is chosen, the copy sent carries bit 7 and 8 + Programme, the B's Auto ISO byte is not touched, the echo 0x06 is put back, Standard sends the user's byte again, Reset too) and `programme-a-demarrage.txt` (real startup through `entree`, the fake A having kept a block with a Programme: the user's Auto ISO byte, read back from flash, comes out intact and the A receives the Programme; then the dial with `a 14`: in A, M and in scene mode the A receives the user's byte, in P the Programme; **must fail** on Nikon's B, and on a B that would send the Programme in all modes). A side: `a-programmes.txt` and `a-programmes-112.txt` (120 cases each, written by `outils/programmes_a.py scenario`), played by `a-verifier`.

Language: `poke8 0x83CED0FC 0x18` before 1.8 M instructions puts the interface in French (`menu-fr.txt`). Codes seen on screen: 0 German, 1 English (default), 2 Spanish, 3 French, 4 Italian.

## A processor (study of October 2026)

Report: [`recherche/etude-a/emulation.md`](../recherche/etude-a/emulation.md). Classes `AEmu.java` (memory of the A, loaded at `0xC0000`, guards), `AIo.java` (peripherals: clock wait, bit search `0x3F4`, 1 ms time base, A/D, serial EEPROM simulated at function level, DMA by blocks), `ABoot.java` (launcher and scenarios of the A), `FakeB.java` (fake B for the link).

```
python3 emulateur/d40emu.py a-verifier              # 12 trials of the A, code 0 if all have the expected result
python3 emulateur/d40emu.py a-scenario a-ligne-p    # the P function called directly, on 7 cases
python3 emulateur/d40emu.py a-demarrer 40M          # the A alone from its reset
python3 emulateur/d40emu.py a-desassembler 0xC60E2 30
```

What works: the exposure chain called directly (`appel`), matching the factory line (14 checks); a line patch made by `patch.py` then played as is; the link on the A side with the fake B (command 0x05 received, 0x14 sent); startup up to the kernel and 5 tasks. What is missing: the end of the startup (PPG timer, mechanics, fake lens), hence task 4 (commands of the B, call to `expo_programme`), which runs only once, and the connection of the real A to the real B. `tests/a-sujet-rapide.json` is a trial, **not a patch to flash**: it places code at `0xF3910`, in the area of the A's flasher (`0xF3000`–`0xF3AFF`), never to be touched (see `recherche/etude-a/mise-a-jour-et-recuperation.md`).

**Configurable fake A** (environment variables, default unchanged): `D40_FAUXA=muet|silencieux`, `D40_FAUXA_SANS=03,14,19`, `D40_FAUXA_SEUL=14,19`, `D40_FAUXA_MAJ=1` (the fake A plays the A side of the A's update: 0x0D, blocks of 128 bytes through 0x0F, report 0x0E; `D40_FAUXA_FICHIER`, `D40_FAUXA_STATUT`, `D40_FAUXA_BLOCS`). Scenarios `fauxa-*.txt`: `fauxa-maj-a` (update of the A played, blocks identical to the file, code 0), `fauxa-muet-105` (with `D40_FAUXA=muet`, **must fail**: without the A, the B does not reach the menus), `fauxa-batterie-106`, `fauxa-ligne-haute`. Scenario command `charger <file> <addr>`.

## How it is made

Choice: the Java FR core of nikon-firmware-tools (complete instruction set with delay slots, interrupts, tested by its authors) rather than a Python emulator, too slow for a startup of several tens of millions of instructions. From that repository only `FrEmulator`, `FrCPUState`, `DebuggableMemory`, `FrInterruptController` and the disassembler are taken; the D5100 platform (`EmulationFramework`, peripherals, Swing interface) is not used. The rest is written for the D40, in `java/` (package `com.nikonhacker.emu` to access the context of the emulator):

| File | Role |
|---|---|
| `D40Emu.java` | memory (firmware at `0x40000`, RAM allocated on demand), reset `0xC0F90` (the code itself sets TBR = `0xEFC00` and the stack), execution loop, tracing of the kernel calls (`INT #0x40`), **guards**, disassembler |
| `D40Io.java` | peripherals (below) |
| `FakeA.java` | fake A processor |
| `Touches.java`, `Ecran.java` | buttons; conversion of the buffer to PNG (BT.601) |
| `Boot.java` | launcher and scenario language |

### Peripherals: what is emulated, simulated, stubbed

| Block | Treatment | Confidence |
|---|---|---|
| RAM `0x68000000`, `0x81000000`, `0x83xxxxxx` | plain memory, set to zero | — |
| Reload timers `0x48`/`0x50`/`0x58` (TMRLR, TMR, TMCSR) | emulated (divider, reload, UF, interrupts 0x18-0x1A). Timer 0 is the kernel tick, 1 the button scan, 2 the guard of the A link | verified by the operation |
| DICR `0x44` (delayed interrupt 0x3F of the kernel) | emulated | verified |
| ICR `0x440`-`0x47F` | read in memory by the interrupt controller | verified |
| Serial link 0 (`0x60` SSR0, `0x61` data, `0x62` SCR0, `0x63` SMR0), handshake `0x50000106` bit 4, interrupt 0x1B | emulated byte by byte: each handshake produces, 400 instructions later, the byte of the fake A | verified (protocol read in `0xAA8CC`-`0xAAD8C`) |
| External interrupts `0x38` EIRR, `0x39` ENIR, `0x3A` ELVR (vectors 0x1E-0x25) | channel 0 = frame sync, raised every 1 M instructions; channel 1 = request line of the A | probable (role of channel 0 deduced from task 18) |
| Port `0x50000102` bit 3 | frame parity, toggled at each sync | probable |
| Port `0x5000010C` | buttons of the B, active at 0 | verified |
| 2D engine `0x40060000` (command `0x80`, step `0x8C`/`0x8E`, size `0x90`/`0x92`, source `0x94`, destination `0x98`, state `0x32`, interrupt 0x24) | fill `0x47xx` emulated; copy (bit `0x2000`) emulated by hypothesis; other commands (`0x46xx`, `0x6Fxx`): immediate end without effect | fill verified by the image |
| Resizing `0x40020000` (start bit 3 of `0x40020000`, state `0x40021FFE`, interrupt 0x28) | **stubbed**: immediate end, nothing is computed. It is used only to copy the interface to the LCD screen; the capture reads the interface buffer directly | verified for the mechanism |
| JPEG codec `0x40030000` | **stubbed**: `0x400` answers ready (`0xC000`); no decompression | — |
| Everything else (`0x40010000`, `0x40040000`, `0x40070000`, `0x400E0000`, `0x5C00xxxx`, `0x64000000`) | like RAM | — |

### The fake A

The B talks to the A through task 14 (CARTE §10 bis). The protocol, read in the reception handlers (`tblLiaisonA_etatsRx` `0xE4B3C`), is reproduced by reading the state of the B's automaton (`0x83CEE964`) when the byte arrives:
- the B sends its command number; the A answers **at the same time** with its own request (0 = nothing);
- command of the B (B→A direction): length, data, complement of the sum; the A answers n = 0 then a check byte such that the sum of everything it sent makes `0xFF`;
- command of the A (A→B): n (length from `tblCommandesA`), n bytes, check;
- the A signals a request with a rising edge on its line (channel 1 of `0x38`).

What the fake A sends (hypotheses made necessary by the code, unless mentioned):
- at startup, the state blocks 0x11, 0x08, 0x03, 0x02, 0x04, 0x06, 0x0A, 0x0C, 0x0E, 0x15, 0x16, 0x1A, 0x1C, 0x23-0x29, 0x14, 0x19, all at zero except `0x83CE9831` bit 3 (task 21 waits for it); **0x14 and 0x19 are essential**: their end functions set bits 0x80000 and 0x100 of flag 3 that task 15 (buttons) waits for;
- when both send a command at the same byte (collision), the A's goes through and the B sends its own again later: seen at the real startup (B 0x01 against the state blocks of the A, B 0x05 against 0x08). The fake A does not count the lost attempt and does not answer it; before October 2026, it answered 0x06 to each lost 0x05, hence an endless loop (3,339 sendings in 70 M instructions);
- the echo (0x06 for 0x05, 0x08 for 0x07, 0x0A for 0x09) takes the frame received on the wire, like the real A, and not the B's memory: the difference matters as soon as the B retouches the copy sent (step 9);
- 0x2D after 0x2C (the interface waits for it before drawing); 0x08 after 0x07, with the settings the B has just sent (the menu waits for flag 9 bit 0x400000 set by the end of 0x08: without this echo, the interface stays frozen after OK); 0x06 after 0x05 and 0x0A after 0x09 by symmetry, not verified;
- the buttons of the A go through command 0x11.

Visible consequence: settings at zero, hence the "888"s of the info screen (shutter speed, aperture, remaining shots unknown).

### Guards (the test that counts for the flash)

Before each instruction, `D40Emu.verifier()` stops the emulation (code 2) if:
- the instruction is not defined, or is `0xFFFF` (empty flash: it is a `BHI:D` onto itself, the camera would go round in circles);
- a jump, call, return, interrupt or multi-word instruction (`LDI:32`, `LDI:20`, …) is in a delay slot;
- the PC leaves the ROM `0x40000`-`0x40FFFF` and the RAM, or enters `0x0F0000`-`0x11FFFF` or `0x170000`-`0x1AFFFF` (never written by the update: their real contents are unknown).

The original firmware passes all the guards on the scenarios supplied.

## What a successful test proves, and what it does not prove

- It proves that the added code chains together correctly (encoding, return, registers restored, delay slots) and that the interface goes on living afterwards, **in the paths the scenario goes through**.
- It proves nothing for the hardware: image engine, JPEG, card, flash, real timing (the frequency of the FR is not measured: "1 M instructions" is not a known duration). Shooting is not emulated: a hook in its path (`0x4B41C`) is reached only by calling the functions oneself with `appel` (scenario `preglages-v1`), and as the image engine is only memory, what is verified is what is written into its registers, not the image.
- **The colors are valid only for the simulated style** (October 2026): the menus have two color sets and the info screen two drawings, chosen by Setup › Info display format (`0x83CED0FF`). The emulator starts in Graphic (`0x51`); the first camera flashed was in Classic, and all the scenarios passed while the real screen was navy blue and green on green. Hence the option `--style` (default `classique`, the setting of Thomas's camera) and `--style tous`: a color `expect8` has value only when played in the styles the camera can have.
- **The emulated startup is not the camera's** (October 2026): pin `0x50000105` bit 1 is read as 0, and `FUN_0004044c` then takes the branch in which the B does not read its custom settings back from flash and sends neither 1, nor 7, nor 5 to the A. The camera very probably takes the other one (hypothesis: otherwise the A would never receive the settings kept by the B). `entree 0x50000105 0x02` forces it; not all the scenarios have been replayed this way, only `programme-a-demarrage`.
- **The A and the B never run together**: on the B side, a fake A; on the A side, the real A facing a fake B. An error common to the two fakes (order of the commands at startup, contents of the state blocks) would go unnoticed.
- The address of the counter of the test hook (`0x83D80000`) is never touched in the emulator, which does not prove that it is free in the camera. The two patches in `tests/` are not made to be flashed.

## Findings useful to the rest of the project

- `patchs/pipboy-palette.json` (palette `0x1B0000`) changes only **the icons** (tabs in green); the background, the text and the highlight of the menus do not depend on it. They no doubt come from the 3-byte palette `0xD87C3` (CARTE §9), to be tried.
- The firmware `build/BD400111.BIN` (Pip-Boy titles) starts and displays STAT, DATA, PIP-BOY 3000 in French (`scenario menu-fr --firmware build/BD400111.BIN`).
- Symbols added to `desassemblage/symboles.tsv` in October 2026: buttons, A link (handlers and state tables), 2D engine, resizing, `ui_demarrer`, `langue_appliquer`.

## Limits and next steps

1. **Background of the info screen**: in Graphic (and Wallpaper) only, it is a JPEG image (`0xDFBB2`) decoded by the codec `0x40030000`, not emulated, then placed in the interface buffer by the resizing engine `0x40020000`, not emulated either (so it is not used only for the LCD); the info screen keeps remains of the previous screen. In Classic, the info screen is entirely drawn by the processor and the emulator renders it faithfully. What would have to be emulated, register by register: `recherche/ecran-reel-composition.md` §4. Since step 6 of the Pip-Boy, this JPEG is a plain black background: the emulator therefore shows what the camera should display, unless the camera's decoder refuses the new file.
2. **More realistic data from the A** (commands 0x08, 0x14, 0x1C, 0x24) for a plausible info screen and to test the menus that depend on the mode (dial on a scene, etc.).
3. **Playback** (`play` button): requires a memory card (controller `0x5C00xxxx` or `0x6400xxxx`) and the JPEG.
4. **Timing**: measure the frequency of the FR (kernel tick: `TMRLR0 = 0x80E8` at φ/2) to convert the instructions into time.
5. A snapshot of the state after startup (70 M instructions, 2 s) would speed up the scenarios; not necessary for now.
