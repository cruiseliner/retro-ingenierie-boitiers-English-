# Critical pass on V1 (October 2026)

Thomas, in October 2026: "Do a critical pass on your own work. The highlights thing was obvious (why lose information?) and you should have been proactive."

This document lists what I missed, why, and what is corrected in the V1 delivered. It also lists what remains uncertain before the first trial on the camera. The review of the risks specific to the firmware (memory areas, hooks, rescue route) is in [`revue-critique-v1-firmware.md`](revue-critique-v1-firmware.md).

## What I should have seen earlier

| # | Missed | Why I missed it | State in V1 |
|---|---|---|---|
| 1 | **Highlights thrown away.** Nikon's curve reaches 98% of white already at −0.28 EV below the saturation of the sensor (input 3368 out of 4095). The JPEG burns out 2 to 4 times more area than the sensor. | The curves were read in October (`recettes/mesures/courbes-d40.svg`). I tried to copy the rendering of other cameras, without asking myself what the D40 was throwing away. The curves measured on the X2D, the GR or the X-T4 reproduce their own handling of white, not the headroom of the D40's sensor. | Corrected: film shoulder on the 5 renderings, white is reached only at full scale. Measured afterwards: 80 to 100% of the white that remains comes from an already saturated sensor. The real lever is therefore the exposure, with the −2/3 EV compensation that Thomas sets personally. |
| 2 | **Hardware constraints verified too late.** The matrices of Chrome and Positive exceeded the range of the chip's register (10 bits + sign, ±1023 at scale 512). | The fit of the renderings and the firmware code were carried out in parallel, without the bound of the register entering the fit. The build check stopped it, and that is good, but too late. | Corrected: constrained fit, bound added to the format check of the recipes, simulator clipped at the same bound. |
| 3 | **The recycled Nikon preset leaked.** Sharpness, saturation (a table of 1,024 values outside the YCbCr matrix), a halfword of unknown role set by the tone compensation, the hue. | The choice to "recycle" 5 Nikon slots was good for the menu, but I did not make the inventory of everything a slot sets in the chip. | Corrected with a second hook: medium high sharpness, normal saturation, neutral tone and hue settings. Reference without the hook: fails. |
| 4 | **The approved mock-up was not respected.** The tabs had remained as icons in Nikon's vertical column. | The README noted it as a "separate work item", but I did not tell Thomas clearly when showing the rendering. | Corrected: the tabs are words in a banner at the top (step 5, `patchs/pipboy-5-onglets.json`), and the rows are full width. Not done: the summary line at the bottom of the screen of the mock-up, for lack of room under the 7 rows. |
| 5 | **Non-clickable links** in my answers. | Paths written from the folder of the shell, not from the root. | Automatic check (`.claude/hooks/liens-cliquables.cjs`), which blocks the answer as long as a link is broken. |
| 6 | **The emulator's screen presented as the camera's screen** (seen at the first flash, in October 2026, video `doc-youtube/2026-10_131700.mp4`). On the camera: navy blue background and light column instead of black, sub-screens with rows filled with green (unreadable text), info screen on a light background. | I knew that the emulator draws only the drawing layer and not the background of the info screen (`emulateur/README.md`). I never compared a capture of the emulator with a photo of the real screen, and the tutorial announced "black background, green text". The probes flashed before changed only data, never the interface: no ground truth existed. | In progress: how the camera composes the screen (background, transparency), then the emulator aligned on the video before any correction. |

## Independent review of the firmware, and what was done with it
An agent that had not worked on the code reviewed the build, byte by byte and in the disassembly. Its complete report is [`revue-critique-v1-firmware.md`](revue-critique-v1-firmware.md). It notes no blocking point. It classifies 4 points as "risk" and 5 as "low risk". The 4 risks are dealt with before the final build, the first one in part (see the last sentence of this section):

| Risk noted | What is done | Proof |
|---|---|---|
| The hook read the balance in a global variable. In a burst, a photo could take the balance of the previous one. | The balance is read in the record of the photo (+0x4FE), where Nikon already stores it. | The scenario `preglages-v1` crosses two records with different balances. A reference built with the old reading fails. |
| The rescue route (Firmware version then update) had never been tested. | New scenario `secours`, from each of the 4 memorized tabs, up to the question "Update?". | Code 0 on V1, on the fallback and on the old menu. |
| The tab banner diverted two functions called by the update screens. | An airlock hands back to the original Nikon code on screens 104 to 106. | `secours` passes; a reference without the airlock fails. |
| Several outdated firmwares were in circulation. | A single final build, with the sha256 noted in the README, with all the scenarios replayed on this exact file, plus a fallback without the banner. | See README, "V1 to flash". |

**Low risks, and what is done about them:**
- "Réinitialiser" (Reset) did not put Programme or Si trop sombre back to zero: corrected (see below).
- The matrices go up to 995, against 969 at most at Nikon. The bound of the register is 1023.
- A retouch (D-Lighting) could apply the preset a second time. It is a hypothesis; an optional trial is planned in the tutorial.
- The recycled labels are translated only in French.
- Startup on a camera set to Simple or My menu menus (test 8.4 of the review): played. Simple is the starting state of the emulator, from which the scenario `secours` starts. My menu has its scenario, `mon-menu`: the four tabs are displayed, PRISE DE VUE keeps Nikon's filtered list (without Programme or ISO auto, as the code provides), and CONFIG › Menus › Complet (Full) brings back the complete menu. Code 0 on V1 and on the fallback. The tutorial still asks to switch to Full before the flash, the case played most.
- The "?" help of the new entries is in French, displayed in the emulator (scenario `pipboy`: Préréglage, Programme, ISO auto). Only a camera set to another language is not played: these entries and their help exist only in French (test 8.3).
- The retouches (test 8.6) and extreme matrix values (test 8.7) were not played in the emulator. The retouches are left to the D-Lighting trial of the tutorial. The recipes do not exceed 995, below the bound of 1023.
- Nikon's black and white gives way to HP5.

Also corrected: "Réinitialiser" now puts Programme and Si trop sombre back to their starting value (scenario `reinitialiser`). One global remains in the hook, the flag of the path of the hard-coded matrices. Nikon stores it nowhere in the record. It is a problem only if it changes between the computation of a photo and the loading of the chip.

## What remains different from Nikon's behavior (intended or accepted)
- **Adaptive contrast.** Nikon lowers the contrast by one step in the brightest scenes, and tightens it at the highest ISOs (`CARTE.md`, "scene class", "ISO class"). The 5 renderings have a single curve, whatever the scene and the ISO. The film shoulder compensates in part for bright scenes. To be looked at on the test photos of scene D (ISO 1600).
- **Metadata.** The NEF and the JPEG carry the settings really applied (sharpness, saturation), but the image optimization name remains that of the recycled Nikon slot. Lightroom takes no account of it by default.
- **Programme, Si trop sombre, ISO auto**: adjustable and memorized, without effect on the exposure as long as the A processor is not modified. The tutorial says so plainly.

## What nobody has verified yet (the first trial will tell)
- The real image: the emulator does not render an image. The simulator reproduces the camera's JPEG to about 1.3 ΔE in Ia, but the V1 renderings have never been produced by the chip.
- Writing to flash when switching off and reading back at startup (persistence of Programme).
- The behavior during a real shot: the functions of the hook were called by hand in the emulator, in the order read in the code.
- The reading, by the real camera, of the areas added at the end of the firmware.

## Weaknesses of the renderings
- Chrome rests on 13 RAW + JPEG pairs from a single session with the X-T4.
- HP5 has no measured target: it comes from the Ilford datasheets, and the reading of the spectrogram is uncertain.
- Tri-X is measured against the Tri-X preset on Thomas's exports (ΔE 1.03), blocked-up blacks included: this is the character of the profile.
- Only 2 NEFs from the D40 are marked as kept in Lightroom; the sheets also use the validation set of the simulator.

## Open questions (no effect expected on the first trial)
- **The role of the halfword `0x40010056`**: Nikon sets it from the tone compensation. The second hook writes it with the value of the Normal setting, that of an original D40. It is still not known what it controls.
- **The flag `0x83EB3D3C`** (path of the hard-coded matrices): it is the only global that the hook still reads. `modesScene_reglages` draws it, at each photo, from bit 2 of `0x83CE974C`, a setting of the camera and not of the photo. Nikon does not copy it into the record: `FUN_0004793a` copies this block starting from `0x83CE974D`. It can therefore be wrong only if this setting changes in the menus between the shot and the development of the same photo. The risk is negligible, and a correction would touch the code that loads the chip: it is left as is.
- **`FUN_001437ea`**: another reset of Nikon's, whose trigger is not established. It does not put Programme and Si trop sombre back to zero. If one day they go back to zero without Réinitialiser having been chosen, look there.
- **The summary line at the bottom of the screen**, planned by the mock-up, is not done.
