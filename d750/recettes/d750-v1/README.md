# D750: first delivery of the Picture Controls (C-1 to C-9)

October 2026 delivery, computed from the five calibration batches and the v1 test batch. Method, figures and limits: [`recherche/d750-analyse-seances.md`](../../recherche/d750-analyse-seances.md).

| C- | File | Name in the camera | Base | Saturation, hue / filter | WB to set | Predicted difference (scenes, median) |
|---|---|---|---|---|---|---|
| 1 | [`kodachrome-v2.json`](usb/kodachrome-v2.json) | KODACHROME | Standard | −1, −3 | **6,250 K** | 2.8; skin 0.6 (spektrafilm target +20%, §3.5 bis) |
| 2 | [`classic-chrome-v1.json`](usb/classic-chrome-v1.json) | CLASSIC CHROME | Standard | −1, −2 | 5,600 K | 1.4 |
| 3 | [`classic-neg-v1.json`](usb/classic-neg-v1.json) | CLASSIC NEG | Standard | 0, 0 | 5,600 K | 4.4 (outside the criterion) |
| 4 | [`positive-v1.json`](usb/positive-v1.json) | POSITIVE | Standard | +2, −2 | 5,600 K | 2.4 |
| 5 | [`portra-400-v2.json`](usb/portra-400-v2.json) | PORTRA 400 | Standard | +3, +2 | **5,600 K** (U2) | 2.8; skin 1.7 ("Portra spirit" target, §3.6) |
| 6 | [`hasselblad-v1.json`](usb/hasselblad-v1.json) | HASSELBLAD | Standard | +1, −3 | 5,600 K | 2.2 |
| 7 | [`tri-x-v1.json`](usb/tri-x-v1.json) | TRI-X | Monochrome | no filter | **10,000 K** (U1) | 0.4 |
| 8 | [`hp5-v1.json`](usb/hp5-v1.json) | HP5+ | Monochrome | no filter | 5,600 K | 2.2 (p90 8: blues) |
| 9 | [`fp4-v1.json`](usb/fp4-v1.json) | FP4+ | Monochrome | no filter | 5,600 K | 2.1 |

In the camera, the names carry no version (Thomas's choice); the version of each profile is in the file name and in `resume.json`: Kodachrome and Portra are on their second target (the v1 of each was photographed in the test batch, then corrected). The other seven keep the settings photographed in the test batch; their curves are recomputed after the corner correction at 28 mm (curve difference of at most 0.05 of full scale). The detailed differences (skin, chart, p90) are in [`resume.json`](resume.json).

All of them: contrast and brightness "handled by the curve", Active D-Lighting off, sRGB color space. The Picture Control does not store the WB: set it by hand for Kodachrome (6,250 K); Tri-X and Portra keep it in U1 and U2.

To reproduce (calculation results in `recherche/donnees-films/d750-seances/`): `python3 outils/d750_analyse.py recettes $D/bases.json,$D/bases-portra-esprit.json $D/nb.json $D/validation.json $D/balance-kodachrome-spektrafilm.json recettes/d750-v1` (spektrafilm targets and Portra preset outside the repository: `D750_SPEKTRAFILM`, `D750_LOOKS`).

## Loading into the camera

On the Mac connected to the D750 (camera on, not shooting; U1 and U2 must not be using the targeted slot, otherwise refusal 0x200F):

```
cd <repository>/d750
while read n nom; do
  python3 outils/picture_control.py bloc recettes/d750-v1/usb/$nom.json /tmp/d750-C$n.bin
  swift outils/d750_ecrire.swift ecrire /tmp/d750-C$n.bin C-$n            # simulation: nothing is written
done <<FIN
1 kodachrome-v2
2 classic-chrome-v1
3 classic-neg-v1
4 positive-v1
5 portra-400-v2
6 hasselblad-v1
7 tri-x-v1
8 hp5-v1
9 fp4-v1
FIN
```

If the nine simulations are clean, run the loop again with `--ecrire` (and `--remplacer` for a slot that is already occupied, the simulation reports it; the old contents are saved first). The tool reads each slot back after writing and compares it with what was sent. Detailed instructions: [`recherche/d750-picture-control-usb.md`](../../recherche/d750-picture-control-usb.md) §6.

Check on the camera: Photo Shooting menu, Set Picture Control: C-1 to C-9 carry the names above.

Measurements: the October 2026 test (`images/d750/2026-10-test-v1/`, analyzed in October by `outils/mesures_reelles.py`, [`recherche/resultats-mesures.md`](../../recherche/resultats-mesures.md)) photographed the v1 recipes from **before** this delivery. What is loaded is measured in control batch no. 2, with Tri-X v2 (real WB gains at 10,000 K): [`recettes/d750-v2/`](../d750-v2/README.md).

**Loaded in October 2026** by the local session: nine 0x2001 writes, read-back identical to what was sent (logs `sondes/d750/usb/ecriture-2026-10.10` to `-224032`). The old profiles of C-1 to C-6 (Kodachrome, TRI-X, Portra 400, TRI-X Forêt, TRI-X Paysage, HP5+) are saved in the `avant_20n_*.bin` files of the first pass. To be redone by Thomas in the menu: U1 on C-7 (10,000 K), U2 on C-5 (5,600 K).
