# Emulating the D40's A processor: feasibility (October 2026)

[V] = read in the code or observed in the emulator; [H] = hypothesis. Copy: `emul/emulateur/`, with 4 classes added (`AEmu`, `AIo`, `ABoot`, `FakeB`, 940 lines), scenarios `a-*.txt` and a trial patch `emul/patchs-a/`. Classes of the B untouched (`verifier` of the B: 4 OK). Repository not modified.

**Verdict.**
- The A's exposure chain is **testable right now** by direct call, patches included, under the guards [V].
- The link works on the A side with a fake B, in both directions [V].
- The complete startup stumbles on the mechanics and the sensors; it is what connecting A + B depends on.

## 1. Startup

Loaded at 0xC0000; PC = vector 0xFFFFC (0xC0042), TBR 0xFFC00, stack 0x3F26C; RAM 0x3C000–0x3FFFF (16 KB); registers 0x0000–0x10FF and 0x7000 [V].

Successive blockages, and what removes them [V]:

| Stop without a model | Cause | Treatment |
|---|---|---|
| loop 0xC00B4, instruction 36 | clock stabilization (0x482 bit 7) | forced to 1 |
| jump into RAM 0x3EB80, "0xFFFF" guard at 0x3EC48 (21,000) | the REALOS dispatcher (0xFF344) uses the bit search module (0x3F4 → 0x3FC) | emulated |
| idle 0xFF01C from 22,000 | no interrupt: "1 ms" time base (0x146/0x14A = 999, IRQ 0x2C, 0xC0444) | emulated, at 16 instructions per count [H] |
| 0xCD65E | end of A/D conversion (0x154 bit 6) | immediate end, value 0x200 |
| task 5 in `slp_tsk` (0xD488E), task 1 in `wai_flg` (0xC1208) | serial EEPROM (0xB8–0xBF + DMA): 1 KB of settings and calibration to 0x3C000, checksum at 0x3C37F | simulated at function level (0xD4894/0xD461E), fabricated image |
| task 10 at 0xE56DC | end of DMA (IRQ 0x2A) | DMA by blocks, 40 instructions per element [H] |

Result (`a-boot-valide`, 40 M instructions in 3 s) [V]:
- 12 static tasks (table 0xFEB0C), of which 1 and 5 are started automatically; first task switch around 20,600 instructions.
- `sta_tsk` 4/0xFFFF8082 at 36,000, 5/1 at 721,000 (the French original says "mai", read here as 5/1), 6/1 at 961,000; 2,500 1 ms IRQs handled.
- Kernel calls: `set_flg` 11, `wai_flg` 8, `clr_flg` 7, `sta_tsk` 3. No kernel delay (0 `tslp_tsk` / `dly_tsk`): all the timing goes through the 1 ms IRQ.

Three blockages remain [V]:
- **Task 10** (sensors): calibration loop 0xE4D50 (gains on PDR4/5, 4 A/D channels, counter 0xD4). It does not exit with a constant value. `retour 0xE4D50 0` skips it (`a-boot-hle`).
- **Task 6** (mechanics): waits for a one-shot PPG (0x1B0–0x1CB, IRQ 0x30–0x33), not emulated.
- **Task 1** waits for the end of 6 (flag 4 bit 0x2000).

Tasks 2, 3, 7, 9, 11 and 12 never start; task 4 (commands of the B, `molette_lire` → `expo_programme`) only once.

Accesses in 40 M instructions [V]:

| Block | Accesses |
|---|---|
| ports | 2.8 M reads, 2.8 M writes |
| A/D converter | 2.1 M reads, 2.5 M writes |
| counter 0xD4 | 352,000 reads |
| 1 ms base | 2,500 reads, 2,508 writes |
| ICR, DMA, PPG, link, serial 0xC0 (lens? flash?), clock | at initialization only |

Watchdog (0x480/0x485) never written [V].

## 2. Link with the B

**A side** [V]:
- Table of the 48 commands at 0xFB528 (12 bytes: length A→B, length B→A, 2 bytes ?, variable, buffer). Examples:
  - 0x05: 14 bytes B→A, buffer 0x3E53F, variable 0x3D259;
  - 0x14: 13 bytes A→B (0x3D2B7);
  - 0x24: 196 bytes A→B;
  - 0x1C: 132 bytes A→B.
- Serial 0 (0x60–0x63), SMR0 = 0xB2 (0xDA868): synchronous, clock emitted, so A is the master (consistent with 0xB8 in the B [H]).
- Task 8 (0xD9F90), started by external interrupt 4. Each "B ready" falling edge makes the A emit one byte (0xDA4C8), if PDR0 bit 4 = 0.
- Lines: PDR9 bit 1 = B on (the link is armed only then); PDR E bit 3 = request from the A.
- Bitmaps: 0x3D210 for the pending sendings, 0x3D218 for the receptions, handled by task 4 (0xD1C22: 0x3E53F → 0x3D259).
- The A **complements each byte received** (0xDA556), not those it emits.

**Fake B** [V in the emulator]:
- **B→A 0x05**, 19 bytes exchanged:

  ```
  B : 05 0E <14 bytes> 83 00 00
  A : 00 × 18, then FF
  ```

  Checksum accepted (0x3E51A = 0xFF). After `appel 0xD1C22`, **0x3D25B receives the B's Auto ISO byte**: the correspondence 974D ↔ d259, "probable", is verified.
- **A→B 0x14**:

  ```
  A : 14 0D 30 5A … 54
  ```

  The B must return 0xFF at the last byte, otherwise the A tries again 4 times.
- The fake B emits ~byte. Inverter on the line, or B that complements: [H], to be settled with the real B. The delays (200 and 300 instructions) are arbitrary [H].

## 3. Testing a line without emulating everything

These functions touch only the RAM [V]: the startup is not needed.

| | Variables |
|---|---|
| Inputs | mode `3C3C0`, flash `3C3C1`, shift `3C3C4`, `3E1E0`, ISO `3E1EE`, compensation `3D0B2`, metering `3CF68` (or Ev `3CCC2`), focal length `3D0F0`, apertures `3D100`/`3D0F3`, with chip `3D0E6`, floor `3CCB9`, Auto ISO `3D0BC`/`3D25B` |
| Outputs | Tv `3CCC0`, Av `3CCBE` (1/48 EV); final `3CCB2`/`3CCB4` (halves); ISO `3CCBC` |

**P function (0xC60E2)**, 50 mm f/1.8 (`a-ligne-p`, 14 checks OK) [V]:
- matches the factory line: Ev 4 → 1/5 f/1.8; Ev 8 → 1/32 f/2.8; Ev 12 → 1/128 f/5.6; Ev 16 → 1/512 f/11;
- Tv0 1/256 at 80 mm, 1/512 at 202 mm;
- limit at 1/4000 f/16 for Ev 22.

Cost: 280 instructions and 44 bytes of stack.

**Complete chain (0xC3F84)** (`a-expo-programme`, `a-balayage`) [V]:
- Ev 12: 1/125 f/5.6, ISO 200.
- Near full aperture, 0xC46BE removes 1/6 EV: Ev 6 gives Tv 188 and Av 92. `lignes.py` ignores it.
- Auto ISO (maximum 800, minimum shutter speed 1/125): Ev 6 → ISO 800, 1/72 f/1.8.

Cost: 500 to 1,000 instructions, 60 bytes of stack.

**Patches** (`a-patch-ligne`) [V]:
- **Route 1**: the immediate at 0xC430C goes from 0x150 to 0x1B0. Ev 12 then gives 1/512 f/2.8.
- **Route 2**: 10 instructions at 0xF3910, called by 0xC60F4 ("Sujet rapide" (fast subject), Tv = Ev − 4·d100). Ev 12 → 1/1290 f/1.8; Ev 16 → 1/4000 f/4.
- The same patch in JSON (`"firmware": "A"`) goes through the real `patch.py`. The `AD400111.BIN` produced, played with `--firmware-a`, gives the same values.

## 4. Guards

| Guard | For the A |
|---|---|
| Undefined instruction / 0xFFFF | as is [V] (it revealed the missing bit search) |
| Forbidden delay slot | as is [V]: `a-garde-delai` stops at 0xF391A, code 2 |
| Outside code | map redone: flash 0xC0000–0xFFBFF, RAM 0x3C000–0x3FFFF [V]. Area "never written by the update": unknown for the A (other investigation) [H] |
| **Stack per task** (new) | top = word 5 of 0xFEB0C + 0x50 [V]; contiguous stacks [H]; 176 to 384 bytes; measured t1 96/384, t4 68/288, t6 104/288, t10 80/368 [V]. The RAM is full up to 0x3FFFC: this is the risk specific to the A |
| **Code writing to flash** (new) | added |

## 5. Effort

| Stage | State | Remaining |
|---|---|---|
| Callable chain | **reached**: `appel`, `balayage`, `--firmware-a`, `a-verifier` | 1 to 2 h: one expected table per custom line |
| A that starts | kernel, 5 tasks, EEPROM, link | one-shot PPG, mechanics (task 6 simulated or skipped), skipping the calibration, fake lens (serial 0xC0). **300 to 500 lines, 2 to 3 days [H]** |
| A + B connected | not started | bridge and common launcher, 250 to 350 lines (B wire 0x50000106.4 → INT4 of the A; SODR of the A → SIDR and IRQ 0x1B of the B; ~SODR of the B → A; PDR E.3 → INT1 of the B [H]). **3 to 6 days [H]**, after the previous stage: the blocks the B waits for at startup (0x11, 0x14, 0x19) come from task 4 |

## 6. Recommendation

1. **Develop route 2 right away on the callable chain**: generic line and AUTO 1/f as JSON of the A, an Ev × focal length × Auto ISO grid with `--firmware-a`, `a-verifier` under the guards.
2. **Complete the startup up to task 4 only**, to measure the real stack of `molette_lire` → `expo_programme`, the main remaining risk.
3. **Connect A + B last**, for the B's "Programme" screen. The transport 0x05 → `3D25B` is already proven on the A side.

**Continuation, October 2026 (night)**: point 1 is done (`outils/programmes_a.py`, scenarios `a-programmes` and `a-programmes-112`, `a-verifier` 12 out of 12; README, "Real Programme, developed in the emulator"). Point 3 is replaced with two faithful half-bridges rather than a real connection: on the B side, a fake A that echoes the frame received on the wire and keeps a block from before switching off (`etata`), and the real startup of the B (`entree 0x50000105 0x02`); on the A side, the real A facing a fake B. Point 2 remains open.

## 7. Replaying

From the root of the repository (compilation in `~/Library/Caches/d40-emulateur`, or `--travail <folder>`):

```
python3 emulateur/d40emu.py a-verifier                # 12 trials of the A, code 0
python3 emulateur/d40emu.py a-scenario a-ligne-p      # then a-balayage, a-expo-programme, a-patch-ligne
python3 emulateur/d40emu.py a-scenario a-garde-delai  # code 2 expected
python3 emulateur/d40emu.py a-scenario a-boot-valide  # or a-boot-ff, a-boot-hle
python3 emulateur/d40emu.py a-scenario a-liaison-05   # then a-liaison-14
python3 emulateur/d40emu.py --verbeux a-demarrer 2M   # log of the I/O
python3 outils/programmes_a.py --self-test            # then construire, scenario
python3 emulateur/d40emu.py verifier                  # the B
```
