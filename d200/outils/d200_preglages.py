#!/usr/bin/env python3
"""Presets of the D200 (firmware B 2.01): four Optimize image entries each produce their own JPEG rendering.

Thomas's choice (October 2026): Normal (0) and Custom (5) keep Nikon's rendering; Softer (1) → Chrome,
Vivid (2) → Positive, More vivid (3) → FP4, Portrait (4) → HP5; Black-and-white (6) → Tri-X through the data
patch d200/patchs/d200-nb-trix.json (d200/outils/d200_nb.py), to be combined with this one.

Mechanism: that of the D40's V1 presets (d40/outils/preglages_v1.py), ported. Two hooks, each by simply
changing the constant of an existing `LDI:32 #…,R12 ; CALL @R12` (call without a delay slot, instruction
and what follows unchanged); code and data in the free space 0x1765EA-0x17FFFF of sector 0x170000, which each
Nikon update programs (24,444 bytes from Nikon), and no longer at 0x3FA000: the 8 KB sectors at the top never
have a byte from Nikon and may be write-protected (d200/recherche/d200-v1-relecture.md, finding 1).

1. preglage_reglages (0xCDFAE, FUN_000cd9a2: call of FUN_000cf86a, right after FUN_000ce4fa which translates the
   menu into variables). For the 4 entries, under the conditions below, sets sharpening _DAT_97be3dd4 = 4 (Medium high),
   saturation _DAT_97be3df8 = 1 (Normal), tone compensation _DAT_97be3e08 = 1 (Normal), like the second
   hook of the D40, then jumps into FUN_000cf86a (direct return into FUN_000cd9a2). All of Nikon's calculation
   follows from it: set 42 E + 7 F + 3 and curve 7 × group + 3 (Normal step, no more dependence on the scene),
   sharpening register 0x50010054, halfword 0x50010056, Normal column of the saturation table (0x5001EC00),
   and the record (+0x4C) that FUN_000d93a6 rewrites. The hue is already forced to 0 by FUN_000ce4fa.
2. preglage_puce (0x5DA28, isp_chargerPuce: last call, FUN_000dcff8 which returns the saturation table).
   Calls FUN_000dcff8, then, if the preset is active, rewrites in the chip already loaded by Nikon:
     - the camera matrix (0x50010022, 9 halfwords): no. = lighting family F and color space (sRGB / Adobe) derived
       from the set number that Nikon stored in the record (+0x422): set = 42 E + 7 F + (6 − K);
     - the YCbCr matrix (0x50010034): BT.601 (Cb = Cr = 0 on a gray);
     - the 4 × 16 sectors (0x5001E400-0x5001E47F, order t1, t2, t3, t4 of the D40);
     - the three curves (0x50018400, 0x5001A400, 0x5001C400): 4,096 bytes of the rendering copied by
       FUN_0005debe, the Nikon function that copies the B&W curve;
   and returns Nikon's saturation table, which isp_chargerPuce itself copies to 0x5001EC00.
   Nothing is written to the record by this hook: the record keeps Nikon's matrices and curve.
Conditions (both hooks): Optimize image mode = (record +0x4D & 0x1F) >> 1 in {1, 2, 3, 4}; Nikon's hard-coded
matrix path inactive (_DAT_97be3dcc = 0, like _DAT_83eb3d3c on the D40). Hook 2 in addition:
built-in curve (+0x424 < 23), set < 294 and of a known class (E = 0, 2, 5, 6). Otherwise: Nikon's rendering.

Data (d200/outils/d200_rendus.py, d40/outils/films_nb.py):
  - Chrome, Positive: recette(nom) (matrix ×512 fitted for the D200, YCbCr BT.601, 8-bit curve, neutral sectors:
    the D200's stage is not read like the D40's, trial of October 2026, see d200_rendus);
    matrix varied per family like recettes_v1.decliner: M_F = M · N_1⁻¹ · N_F, N = Nikon's camera matrices
    of the entry's group (E = 0 for Softer, 2 for Vivid), reference F = 1; in Adobe RGB (bit 7 of
    +0x4D, E = 5 or 6), M_F,adobe = N_F,adobe · N_F⁻¹ · M_F (the transition that Nikon itself makes). A coefficient
    beyond BORNE is brought back by moving the variation closer to the daylight matrix (factor t noted in the patch).
  - FP4, HP5: three equal rows = the film's weighting × 512 (films_nb.poids, camspec sensitivities of the D200),
    sum 512, the same for all the families (like Nikon's B&W and the Tri-X patch); neutral sectors;
    curve = films_nb.courbe (construction of d200_nb.table_film, without the factor k).

  d200_preglages.py construire            d200/patchs/d200-preglages.json (format of d40/patch.py, "firmware": "D200B")
  d200_preglages.py build [--sortie DIR]  combined JSON Tri-X + names + presets and B2000201.BIN through d40/patch.py,
                                          in DIR (default ~/Library/Caches/d40-emulateur/d200/firmwares/…)
  d200_preglages.py scenario              d200/emulateur/scenarios/preglages.txt (expected values written out)
  d200_preglages.py asm                   listing of the added code (labels, bytes, disassembly)
  d200_preglages.py --self-test
"""
import argparse
import json
import pathlib
import struct
import subprocess
import sys

sys.dont_write_bytecode = True  # no __pycache__ in the synchronized folder
ICI = pathlib.Path(__file__).resolve().parent
PROJET = ICI.parent.parent
sys.path.insert(0, str(ICI))
sys.path.insert(0, str(PROJET / 'd40'))
sys.path.insert(0, str(PROJET / 'd40' / 'outils'))
sys.path.insert(0, str(PROJET / 'd40' / 'outils'))

import numpy as np  # noqa: E402

import patch as patchpy  # noqa: E402
from preglages_v1 import AsmV1, signe_grandeur, decoder_signe_grandeur  # noqa: E402

BASE = 0x50000
PATCHS = PROJET / 'd200' / 'patchs'
SORTIE_JSON = PATCHS / 'd200-preglages.json'
AUTRES = [PATCHS / 'd200-nb-trix.json', PATCHS / 'd200-noms.json']    # to be combined (no overlap)
CACHE = pathlib.Path.home() / 'Library/Caches/d40-emulateur/d200'
SCENARIO = PROJET / 'd200' / 'emulateur' / 'scenarios' / 'preglages.txt'

# ---------------------------------------------------------------- addresses (processor; offset = address − 0x50000)
APPEL_CF86A = 0xCDFAE        # FUN_000cd9a2: LDI:32 #0xCF86A,R12 ; CALL @R12 (without a slot), after CALL FUN_000ce4fa
CF86A = 0xCF86A              # FUN_000cf86a: set, hue, sharpening, saturation, conversion to the record
APPEL_SATURATION = 0x5DA28   # isp_chargerPuce: LDI:32 #0xDCFF8,R12 ; CALL @R12 (without a slot), then copy to 0x5001EC00
DCFF8 = 0xDCFF8              # FUN_000dcff8: returns 0x97BE7F18 (saturation column chosen)
COPIE_OCTETS = 0x5DEBE       # FUN_0005debe(R4 = bytes, R5 = halfwords, R6 = n): copy of the B&W curve
FICHE_POINTEUR = 0x97BE3E4C       # pointer to the record, stored by FUN_000cd9a2
NETTETE = 0x97BE3DD4         # 0 Auto, 1 Normal, 2 Low, 3 Medium low, 4 Medium high, 5 High, 6 None
SATURATION = 0x97BE3DF8      # 0 Auto, 1 Normal, 2 Moderate, 3 Enhanced
TONS = 0x97BE3E08            # 0 Auto, 1 Normal, 2 Less contrast, 3 More contrast, ≥ 4 Custom
DCC = 0x97BE3DCC             # ≠ 0: Nikon's hard-coded matrices (bit 4 of 0x9798D753, no known writer)
JEU, COURBE = 0x97BE0A14, 0x97BE0A18
MATRICE_CAM, MATRICE_YCC, SECTEURS = 0x50010022, 0x50010034, 0x5001E400
REG_COURBES = (0x50018400, 0x5001A400, 0x5001C400)
FICHE_MODE, FICHE_JEU, FICHE_COURBE = 0x4D, 0x422, 0x424
TBL_JEUX = 0x384BF8          # 294 sets × 24 halfwords (camera 9, YCbCr 9, 6 others)
TBL_COURBES = 0x3884D8       # 21 curves × 256 thresholds
N_JEUX = 294

CODE = 0x177000              # free space 0x1765EA-0x17FFFF, sector 0x170000 programmed by Nikon (review, finding 1)
TABLES = 0x177200
EMPLACEMENTS = 0x177400
FIN_LIBRE = 0x180000         # end of sector 0x170000
# Ranges never to be touched (d200/recherche/d200-firmware-image.md §6), and ranges never written by the update
INTERDIT = [(0xEFBF0, 0xF0000), (0x9A680, 0x9B14C), (0x54552, 0x54600), (0x15D284, 0x15D484),
            (0x15C72C, 0x15CA64), (0x15387C, 0x153910), (0x15E008, 0x15E108), (0x16C760, 0x16C764),
            (0x16CB18, 0x16CB1C), (0xF0000, 0x120000), (0x1D0000, 0x200000), (0x176600, 0x176700)]

# slot: 12 camera matrices (F 0-5 sRGB, F 0-5 Adobe), YCbCr, sectors, curve 4,096 bytes
OFF_MAT, OFF_YCC, OFF_SEC, OFF_COURBE = 0x000, 0x0D8, 0x0EA, 0x180
TAILLE = OFF_COURBE + 4096   # 0x1180
NETTETE_RENDUS, SATURATION_RENDUS, TONS_RENDUS = 4, 1, 1
BORNE = 1000                 # margin of the matrices (register: 1,023), like recettes_v1

# (rendering, Optimize image mode, Nikon's entry, sRGB E of the entry, Adobe E)
PREGLAGES = [('chrome', 1, 'Softer', 0, 5), ('positive', 2, 'Vivid', 2, 6),
             ('fp4', 3, 'More vivid', 2, 6), ('hp5', 4, 'Portrait', 0, 5)]
NOMS = {'chrome': 'Chrome', 'positive': 'Positive', 'fp4': 'FP4', 'hp5': 'HP5'}
YCC_601 = [77, 150, 29, -43, -85, 128, 128, -107, -21]
NEUTRE_SECTEURS = [256] * 16 + [0] * 16 + [0] * 16 + [256] * 16
# V2 (Thomas's choice in October 2026): "typed" color (d200_rendus.recette, variant 'type': matrix + stage fitted
# on the original pairs, (Cb, Cr) × 0.8 Chrome, × 1.2 Positive); B&W: print per film (d200_nb.TIRAGE).
# V1 (flashed in October 2026, d200/patchs/d200-v1.json): VARIANTE = 'v1', VERSION_NB = 1.
VARIANTE, VERSION_NB = 'type', 2


def lire(b, a, n):
    return bytes(b[a - BASE:a - BASE + n])


def remplace(b, adresse, avant, apres, texte):
    assert lire(b, adresse, len(avant)) == avant, (hex(adresse), lire(b, adresse, len(avant)).hex(), avant.hex())
    return {'offset': hex(adresse - BASE), 'avant': {'hex': avant.hex()}, 'apres': {'hex': apres.hex()}, 'texte': texte}


def bloc(b, a, neuf, texte):
    avant = lire(b, a, len(neuf))
    assert avant == b'\xff' * len(neuf), f'place {a:#x} occupied'
    return {'offset': hex(a - BASE), 'avant': {'hex': avant.hex()}, 'apres': {'hex': neuf.hex()}, 'texte': texte}


def plage(p):
    o = int(p['offset'], 16) + BASE
    return o, o + len(bytes.fromhex(p['avant']['hex']) if isinstance(p['avant'], dict) else p['avant'])


# ---------------------------------------------------------------- data of the renderings

def jeu_camera(b, jeu):
    return np.array(struct.unpack('>9h', lire(b, TBL_JEUX + 48 * jeu, 18))).reshape(3, 3) / 512


def matrice_nikon(b, E, F):
    """Nikon's camera matrix (/512) for class E and family F (identical for the 7 steps)."""
    return jeu_camera(b, 42 * E + 7 * F + 3)


def entiers(m):
    """3×3 (rows = 1) → integers ×512, rows brought to 512 (middle column), like d200_rendus.entiers."""
    e = np.round(np.asarray(m) * 512).astype(int)
    e[:, 1] += 512 - e.sum(1)
    return e


def decliner(M, b, E0, Ea):
    """12 matrices (F 0-5 sRGB, F 0-5 Adobe); t < 1 when the variation had to be reduced (|coef| > BORNE)."""
    m = np.asarray(M) / 512
    ref = np.linalg.inv(matrice_nikon(b, E0, 1))
    srgb, adobe, reductions = [], [], {}
    for F in range(6):
        R = ref @ matrice_nikon(b, E0, F)
        t, mf = 1.0, None
        for _ in range(40):
            mf = m @ ((1 - t) * np.eye(3) + t * R)
            if np.abs(entiers(mf)).max() <= BORNE:
                break
            t -= 0.025
        assert np.abs(entiers(mf)).max() <= BORNE, f'famille {F}: matrix out of bounds even without a variation'
        if t < 1:
            reductions[F] = round(t, 3)
        A = matrice_nikon(b, Ea, F) @ np.linalg.inv(matrice_nikon(b, E0, F))
        srgb.append(entiers(mf).ravel().tolist())
        adobe.append(entiers(A @ mf).ravel().tolist())
    return srgb + adobe, reductions


def courbe_film(film, b, version=2):
    """d200_nb.table_film without the factor k: 4,096 8-bit outputs, input = linear gray (sensor white = 1)."""
    import d200_nb
    c, info = d200_nb.courbe_film(film, b, version)
    lut = np.maximum.accumulate(np.round(np.asarray(c) * 255 / 4095).astype(int).clip(0, 255))
    return lut.astype(int).tolist(), info


def rendus(b=None):
    """The 4 slots, in the order of PREGLAGES: matrices (12 × 9), ycc, sectors (64), curve (4,096)."""
    import d200_rendus as dr
    import d200_simulateur as sim
    import films_nb
    import matrices_spectrales as ms
    b = sim.firmware() if b is None else b
    passage = dr.passage_d40_d200()
    cs = ms.lire_camspec(dr.CAMSPEC, 'Nikon D200')
    out = []
    for nom, mode, entree, E0, Ea in PREGLAGES:
        if nom in dr.COULEURS:
            r = dr.recette(nom, passage, b, VARIANTE)
            mats, red = decliner(r['matrice'], b, E0, Ea)
            d = {'matrices': mats, 'ycc': [int(v) for v in np.asarray(r['ycc']).ravel()],
                 'secteurs': [int(v) for v in r['secteurs']], 'courbe': [int(v) for v in r['lut']],
                 'jour': np.asarray(r['matrice']).ravel().tolist(), 'reductions': red,
                 'source': f'd200_rendus.recette({nom!r}, variante {VARIANTE!r}) : '
                           + ('matrix fitted for the D200 (d200/recettes/matrices.json), neutral sectors'
                              if VARIANTE == 'v1' else 'matrix and 16 sectors fitted on the original pairs '
                              f'(d200/recettes/etage-v2.json){", (Cb, Cr) × " + str(dr.TYPE[nom]) if VARIANTE == "type" else ""}')
                           + f', curve d40/recettes/mesures/{dr.COULEURS[nom]} ; '
                           f'varied according to Nikon\'s matrices of E = {E0} (sRGB) and {Ea} (Adobe)'
                           + (f'; reduced variation (t): {red}' if red else '')}
        else:
            w, err = films_nb.poids(nom, cs)
            W = np.round(w * 512).astype(int)
            W[1] += 512 - W.sum()
            lut, info = courbe_film(nom, b, VERSION_NB)
            d = {'matrices': [W.tolist() * 3] * 12, 'ycc': list(YCC_601), 'secteurs': list(NEUTRE_SECTEURS),
                 'courbe': lut, 'jour': W.tolist() * 3, 'reductions': {}, 'poids': W.tolist(),
                 'source': f'films_nb.poids({nom!r}, camspec D200) = {(w / w.sum()).round(3).tolist()} (median difference '
                           f'{err:.3f}) → {W.tolist()} ×3; curve films_nb.courbe {info}'}
        verifier_rendu(nom, d)
        out.append(d)
    return out


def verifier_rendu(nom, d):
    assert len(d['matrices']) == 12 and all(len(m) == 9 for m in d['matrices']), nom
    for m in d['matrices']:
        assert all(abs(v) <= BORNE for v in m), (nom, m)
        assert all(sum(m[3 * i:3 * i + 3]) == 512 for i in range(3)), (nom, m)
    assert len(d['ycc']) == 9 and sum(d['ycc'][:3]) == 256 and sum(d['ycc'][3:6]) == 0 == sum(d['ycc'][6:]), nom
    assert len(d['secteurs']) == 64 and all(abs(v) <= 511 for v in d['secteurs']), nom
    c = d['courbe']
    assert len(c) == 4096 and all(0 <= v <= 255 for v in c) and all(x <= y for x, y in zip(c, c[1:])), nom


def emplacement_octets(d):
    out = bytearray()
    for m in d['matrices']:
        out += struct.pack('>9H', *(signe_grandeur(v, 0x400) for v in m))
    assert len(out) == OFF_YCC
    out += struct.pack('>9H', *(signe_grandeur(v, 0x200) for v in d['ycc']))
    assert len(out) == OFF_SEC
    out += struct.pack('>64H', *(signe_grandeur(v, 0x200) for v in d['secteurs']))
    out += b'\x00' * (OFF_COURBE - len(out))
    out += bytes(d['courbe'])
    assert len(out) == TAILLE
    return bytes(out)


# ---------------------------------------------------------------- code

def indice_jeu(jeu):
    """Matrix number of the slot for a Nikon set: F (sRGB, E = 0 or 2), 6 + F (Adobe, E = 5 or 6)."""
    E, F = jeu // 42, (jeu % 42) // 7
    return F if E in (0, 2) else 6 + F if E in (5, 6) else 0xFF


def code_crochets():
    s = AsmV1(CODE)
    # preglage_reglages: in place of FUN_000cf86a in FUN_000cd9a2 (RP = return into FUN_000cd9a2).
    # R0, R1, R2, R12, R13 only (free, Fujitsu convention); no stack.
    s.label('preglage_reglages')
    s.ldi32(FICHE_POINTEUR, 1)
    s.ld(1, 1)                           # R1 = shooting record
    s.ldi8(FICHE_MODE, 13)
    s.ldub13(1, 0)
    s.ldi8(0x1F, 2)
    s.and_(2, 0)
    s.lsr(1, 0)                          # R0 = Optimize image mode 0..15
    s.ldi32('tbl_emplacement', 2)
    s.add(0, 2)
    s.ldub(2, 0)                         # R0 = slot 0..3, 0xFF = Nikon's rendering
    s.cmpi(4, 0)
    s.b('ge', 'fin_reglages')
    s.ldi32(DCC, 2)                      # Nikon's hard-coded matrices: left alone
    s.ld(2, 2)
    s.cmpi(0, 2)
    s.b('ne', 'fin_reglages')
    s.lsl(2, 0)                          # tbl_reglages: 4 bytes per slot (sharpening, saturation, tone, 0)
    s.ldi32('tbl_reglages', 2)
    s.add(0, 2)
    s.ldub(2, 0)
    s.ldi32(NETTETE, 1)
    s.st(0, 1)
    s.addi(1, 2)
    s.ldub(2, 0)
    s.ldi32(SATURATION, 1)
    s.st(0, 1)
    s.addi(1, 2)
    s.ldub(2, 0)
    s.ldi32(TONS, 1)
    s.st(0, 1)
    s.label('fin_reglages')
    s.ldi32(CF86A, 12)                   # FUN_000cf86a, which returns directly to FUN_000cd9a2
    s.jmp_r(12)

    # preglage_puce: in place of FUN_000dcff8 at the end of isp_chargerPuce (RP = 0x5DA30). R8 saved and restored
    # (isp_chargerPuce uses it afterwards: R8 = 0x50010000), R9-R11 and R14 not touched, R4 = saturation table.
    s.label('preglage_puce')
    s.push_rp()
    s.push(8)
    s.appel(DCFF8)                       # R4 = Nikon's saturation table (0x97BE7F18)
    s.push(4)
    s._w(0x2061)                         # LD @(R14,0x18),R1: the record, stored by the prologue of isp_chargerPuce
    s.ldi8(FICHE_MODE, 13)
    s.ldub13(1, 0)
    s.ldi8(0x1F, 2)
    s.and_(2, 0)
    s.lsr(1, 0)
    s.ldi32('tbl_emplacement', 2)
    s.add(0, 2)
    s.ldub(2, 0)                         # R0 = emplacement
    s.cmpi(4, 0)
    s.b('ge', 'fin_puce')
    s.ldi20(FICHE_COURBE, 13)            # built-in curve only (< 23): otherwise Nikon's rendering
    s.ldub13(1, 2)
    s.ldi8(0x17, 3)
    s.cmp(3, 2)
    s.b('ge', 'fin_puce')
    s.ldi32(DCC, 2)
    s.ld(2, 2)
    s.cmpi(0, 2)
    s.b('ne', 'fin_puce')
    s.ldi20(FICHE_JEU, 13)               # Nikon's set for THIS photo, stored in its record by FUN_000d93a6
    s.lduh13(1, 2)
    s.ldi20(N_JEUX, 3)
    s.cmp(3, 2)
    s.b('nc', 'fin_puce')                # ≥ 294 (B&W: 500): Nikon's rendering
    s.ldi32('tbl_jeu', 3)
    s.add(2, 3)
    s.ldub(3, 2)                         # R2 = matrix no. 0..11, 0xFF
    s.ldi8(12, 3)
    s.cmp(3, 2)
    s.b('nc', 'fin_puce')
    s.lsl(2, 0)
    s.ldi32('tbl_base', 3)
    s.add(0, 3)
    s.ld(3, 8)                           # R8 = start of the slot
    s.mov(2, 3)                          # matrix: R8 + 18 n
    s.lsl(4, 3)
    s.lsl(1, 2)
    s.add(2, 3)
    s.add(8, 3)
    s.ldi32(MATRICE_CAM, 5)
    s.copie16(9, 3, 5, 6, 0, 'copie_matrice')
    s.ldi20(OFF_YCC, 3)
    s.add(8, 3)
    s.ldi32(MATRICE_YCC, 5)
    s.copie16(9, 3, 5, 6, 0, 'copie_ycc')
    s.ldi20(OFF_SEC, 3)
    s.add(8, 3)
    s.ldi32(SECTEURS, 5)
    s.copie16(64, 3, 5, 6, 0, 'copie_secteurs')
    for reg in REG_COURBES:              # FUN_0005debe(curve, register, 0x1000): bytes → halfwords
        s.ldi20(OFF_COURBE, 4)
        s.add(8, 4)
        s.ldi32(reg, 5)
        s.ldi20(0x1000, 6)
        s.appel(COPIE_OCTETS)
    s.label('fin_puce')
    s.pop(4)                             # Nikon's saturation table: isp_chargerPuce copies it to 0x5001EC00
    s.pop(8)
    s.pop_rp()
    s.ret()
    return s


def adresses_tables():
    return {'tbl_emplacement': TABLES + 0x10, 'tbl_reglages': TABLES + 0x20, 'tbl_base': TABLES + 0x30,
            'tbl_jeu': TABLES + 0x40}


def tables_octets():
    emp = bytearray([0xFF] * 16)
    for k, (_, mode, _, _, _) in enumerate(PREGLAGES):
        emp[mode] = k
    t = b'PREGLAGES-D200\0\0' + bytes(emp)
    t += bytes([NETTETE_RENDUS, SATURATION_RENDUS, TONS_RENDUS, 0]) * len(PREGLAGES)
    t += b''.join(struct.pack('>I', EMPLACEMENTS + k * TAILLE) for k in range(len(PREGLAGES)))
    t += bytes(indice_jeu(j) for j in range(N_JEUX))
    return t


def assembler():
    s = code_crochets()
    s.labels.update(adresses_tables())
    return s, s.octets()


def instructions(code):
    """Addresses of the instructions of the added code (LDI:32 = 6 bytes, LDI:20 = 4, the others 2: the only forms emitted)."""
    i, out = 0, []
    while i < len(code):
        m = struct.unpack('>H', code[i:i + 2])[0]
        out.append((CODE + i, m))
        i += 6 if (m & 0xFFF0) == 0x9F80 else 4 if (m & 0xFF00) == 0x9B00 else 2
    assert i == len(code)
    return out


def formes_retardees(code):
    """Instructions with a delay slot (JMP:D, CALL:D, RET:D, Bcc:D): there must be none."""
    return [(hex(a), hex(m)) for a, m in instructions(code)
            if (m & 0xFFF0) in (0x9F00, 0x9F10) or m == 0x9F20 or (m & 0xF000) == 0xF000 or (m & 0xF800) == 0xD800]


# ---------------------------------------------------------------- patchs

def construire_patchs(b, donnees=None):
    s, code = assembler()
    assert CODE + len(code) <= TABLES, f'code of {len(code)} bytes'
    tab = tables_octets()
    assert TABLES + len(tab) <= EMPLACEMENTS
    assert EMPLACEMENTS + len(PREGLAGES) * TAILLE <= FIN_LIBRE
    donnees = rendus(b) if donnees is None else donnees
    patchs = [
        remplace(b, APPEL_CF86A, bytes.fromhex('9f8c000cf86a'), bytes.fromhex('9f8c') + struct.pack('>I', s.labels['preglage_reglages']),
                 f'FUN_000cd9a2 : LDI:32 #0xCF86A (FUN_000cf86a) → #{s.labels["preglage_reglages"]:#x} (preglage_reglages : '
                 'sharpening Medium high, saturation Normal, tone Normal for the 4 renderings), CALL @R12 without a slot, unchanged'),
        remplace(b, APPEL_SATURATION, bytes.fromhex('9f8c000dcff8'), bytes.fromhex('9f8c') + struct.pack('>I', s.labels['preglage_puce']),
                 f'isp_chargerPuce : LDI:32 #0xDCFF8 (FUN_000dcff8) → #{s.labels["preglage_puce"]:#x} (preglage_puce : '
                 'matrix, YCbCr, sectors and curves of the rendering), CALL @R12 without a slot, unchanged'),
        bloc(b, CODE, code, f'preglage_reglages and preglage_puce ({len(code)} octets)'),
        bloc(b, TABLES, tab, 'tables: signature, Optimize image mode → slot, sharpening/saturation/tone, addresses of the '
                             '4 slots, Nikon set (0-293) → matrix no. (F, F + 6 in Adobe)'),
    ]
    for k, ((nom, mode, entree, E0, Ea), d) in enumerate(zip(PREGLAGES, donnees)):
        patchs.append(bloc(b, EMPLACEMENTS + k * TAILLE, emplacement_octets(d),
                           f'emplacement {k} « {NOMS[nom]}" (Optimize image = {mode}, ex-{entree}) : 12 matrices '
                           f'(F 0-5 sRGB, F 0-5 Adobe), YCbCr, sectors, curve 4,096 bytes; source {d["source"]}'))
    for p in patchs:
        a0, a1 = plage(p)
        assert not any(a0 < z1 and z0 < a1 for z0, z1 in INTERDIT), f'patch in a forbidden area: {a0:#x}'
    return patchs, donnees


def charger_patchs(chemin):
    return json.loads(pathlib.Path(chemin).read_text(encoding='utf-8'))['patchs']


def sans_chevauchement(listes):
    plages = sorted((plage(p) + (n,)) for n, l in listes.items() for p in l)
    for (a0, a1, n0), (b0, b1, n1) in zip(plages, plages[1:]):
        assert a1 <= b0, f'chevauchement {n0} {a0:#x}-{a1:#x} et {n1} {b0:#x}-{b1:#x}'


def construire(ecrire=True):
    orig = bytes(patchpy.charger_original('D200B'))
    patchs, donnees = construire_patchs(orig)
    autres = {p.stem: charger_patchs(p) for p in AUTRES}
    sans_chevauchement({'d200-preglages': patchs, **autres})
    patchpy.appliquer(bytearray(orig), patchs + sum(autres.values(), []))   # original bytes verified
    doc = {'firmware': 'D200B',
           'description': 'D200 B 2.01, presets (d200/outils/d200_preglages.py): Softer → Chrome, Vivid → Positive, '
                          'More vivid → FP4, Portrait → HP5; hooks 0xCDFAE and 0x5DA28, code and data at '
                          f'{CODE:#x}-{EMPLACEMENTS + len(PREGLAGES) * TAILLE:#x}. Sharpening Medium high, saturation and tone '
                          f'Normale. Couleur {VARIANTE}, N&B V{VERSION_NB}. To be combined with d200-nb-trix.json (and d200-noms.json).',
           'patchs': patchs}
    if ecrire:
        SORTIE_JSON.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        n = sum(len(bytes.fromhex(p['apres']['hex'])) for p in patchs)
        print(f'{SORTIE_JSON.relative_to(PROJET)} : {len(patchs)} patchs, {n} bytes')
        for (nom, mode, entree, _, _), d in zip(PREGLAGES, donnees):
            print(f'  {mode} {entree:<12} → {NOMS[nom]:<9} {d["source"]}')
    return doc, donnees


def build(sortie=None):
    doc, _ = construire()
    sortie = pathlib.Path(sortie).expanduser() if sortie else CACHE / 'firmwares' / 'd200-preglages-combine'
    assert not str(sortie.resolve()).startswith(str((PROJET / 'd200' / 'build').resolve())), 'never in d200/build/'
    sortie.mkdir(parents=True, exist_ok=True)
    tout = {'firmware': 'D200B',
            'description': 'D200 B 2.01 combined: Tri-X (d200-nb-trix.json) + names (d200-noms.json) + presets '
                           '(d200-preglages.json). Never flashed.',
            'patchs': sum((charger_patchs(p) for p in AUTRES), []) + doc['patchs']}
    j = sortie / 'd200-combine.json'
    j.write_text(json.dumps(tout, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    r = subprocess.run([sys.executable, str(PROJET / 'd40/patch.py'), str(j), '--sortie', str(sortie)], capture_output=True, text=True)
    print(r.stdout + r.stderr, end='')
    if r.returncode:
        return r.returncode
    d = (sortie / 'B2000201.BIN').read_bytes()
    assert len(d) == 0x3C0000 and patchpy.crc16_xmodem(d) == 0, 'wrong size or CRC'
    print('check: size 0x3C0000, CRC of the whole file = 0 (as the update verifies it)')
    return 0


# ---------------------------------------------------------------- scenario for the emulator

FICHES = 0x97D00000          # one record per case, + 0x1000 × n (RAM without a use in the pseudo-C)
REF = 0x97F90000             # reference registers (0x50010000: 0x58 bytes; 0x50018400-0x5001F3FF at +0x100)
COURBES_ATTENDUES = 0x97F80000   # expected curve of each rendering, 4,096 bytes, + 0x1000 × slot
SAUVE = 0x97F7FF00           # constants of the two LDI:32 of the firmware being played
WB = {'ensoleille': (3, 1), 'incandescent': (1, 0), 'ombre': (6, 2), 'fluo': (2, 4), 'auto': (0, 1)}


def h16(v):
    return f'0x{v & 0xFFFF:04X}'


def scenario(donnees, b):
    L = ['# Presets of the D200 (d200/outils/d200_preglages.py scenario, do not edit by hand): registers of the chip for',
         '# Optimize image = 0 to 6, on the combined firmware (Tri-X + names + presets). Expected values written here from',
         '# the data of the renderings (d200_rendus.recette, films_nb), converted to sign and magnitude; the references',
         '# "Custom set by hand" and "without hooks" are played in the same scenario (original constants',
         '# put back for the duration of the pass, then those of the firmware being played). Played on the original firmware,',
         '# this scenario must fail (code 1): counter-test of "verifier".', '',
         'macro temoins',
         'remplir 0x97BE09CC 0x48 0xEE',
         'remplir 0x50010000 0x58 0xEE',
         'remplir 0x50018400 0x7000 0xEE           # curves, sectors, ISO tables, saturation (up to 0x5001F3FF)',
         'fin',
         'macro sans_crochets                      # Nikon\'s constants (on the original firmware: nothing changes)',
         f'copier {APPEL_CF86A + 2:#x} {SAUVE:#x} 4',
         f'copier {APPEL_SATURATION + 2:#x} {SAUVE + 4:#x} 4',
         f'poke32 {APPEL_CF86A + 2:#x} {CF86A:#010x}',
         f'poke32 {APPEL_SATURATION + 2:#x} {DCFF8:#010x}',
         'fin',
         'macro avec_crochets                      # constants of the firmware being played',
         f'copier {SAUVE:#x} {APPEL_CF86A + 2:#x} 4',
         f'copier {SAUVE + 4:#x} {APPEL_SATURATION + 2:#x} 4',
         'fin',
         'macro garder                             # registers of the reference',
         f'copier 0x50010000 {REF:#x} 0x58',
         f'copier 0x50018400 {REF + 0x100:#x} 0x7000',
         'fin', '']
    L.append('titre expected curves of the 4 renderings, placed in free RAM')
    for k, d in enumerate(donnees):
        a = COURBES_ATTENDUES + 0x1000 * k
        for i in range(0, 4096, 64):
            L.append(f'poke8 {a + i:#x} ' + ' '.join(str(v) for v in d['courbe'][i:i + 64]))
    n = [0]

    def fiche():
        f = FICHES + 0x1000 * n[0]
        n[0] += 1
        return f

    def poser(f, mode, wb, adobe, octet4c=None, couleur=0):
        L.append(f'remplir {f:#x} 0x800 0')
        if octet4c is not None:
            L.append(f'poke8 {f + 0x4C:#x} {octet4c:#04x}')
        L.append(f'poke8 {f + 0x4D:#x} {(mode << 1) | couleur | (0x80 if adobe else 0):#04x}')
        L.append(f'poke8 {f + 0x56:#x} {wb}')

    def attendre_rendu(k, d, slot):
        m = d['matrices'][slot]
        L.append(f'expect16 {MATRICE_CAM:#x} ' + ' '.join(h16(signe_grandeur(v, 0x400)) for v in m) + f'   # {m}')
        L.append(f'expect16 {MATRICE_YCC:#x} ' + ' '.join(h16(signe_grandeur(v, 0x200)) for v in d['ycc']))
        for blk in range(4):
            L.append(f'expect16 {SECTEURS + 0x20 * blk:#x} ' + ' '.join(h16(signe_grandeur(v, 0x200)) for v in d['secteurs'][16 * blk:16 * blk + 16]))
        for reg in REG_COURBES:
            L.append(f'expectdemi {reg:#x} {COURBES_ATTENDUES + 0x1000 * k:#x} 4096')

    def identite(titre, mode, wb, adobe, octet4c=None, couleur=0):
        """The hooks let through: registers and record identical to those of the same record without hooks."""
        L.extend(['', f'titre {titre}', 'jouer sans_crochets', 'jouer temoins'])
        fr = fiche()
        poser(fr, mode, wb, adobe, octet4c, couleur)
        L.extend([f'appel 0x5D616 {fr:#x} 1', f'appel 0x5D716 {fr:#x}', 'jouer garder', 'jouer avec_crochets', 'jouer temoins'])
        f = fiche()
        poser(f, mode, wb, adobe, octet4c, couleur)
        L.extend([f'appel 0x5D616 {f:#x} 1', f'appel 0x5D716 {f:#x}',
                  f'expectegal 0x50010000 {REF:#x} 0x58',
                  f'expectegal 0x50018400 {REF + 0x100:#x} 0x7000      # curves, sectors, ISO tables, saturation',
                  f'expectegal {f + 0x300:#x} {fr + 0x300:#x} 0x160     # record: matrices, sectors, set, curve, settings'])

    def preglage(k, wbnom, adobe, autre=''):
        nom, mode, entree, E0, Ea = PREGLAGES[k]
        d = donnees[k]
        wb, F = WB[wbnom]
        E = Ea if adobe else E0
        jeu, courbe = 42 * E + 7 * F + 3, 7 * (0 if E0 == 0 else 2) + 3
        slot = F + (6 if adobe else 0)
        couleur = 0x40 if E0 == 2 else 0
        L.extend(['', f'titre Optimiser = {mode} ({entree}) → {NOMS[nom]}, balance {wbnom} (F = {F}), '
                      f'{"Adobe RGB" if adobe else "sRGB"}: set {jeu}, curve {courbe}, matrix no. {slot}{autre}',
                  '# reference: Custom set by hand (sharpening Medium high, tone Normal, saturation Normal, '
                  f'mode couleur {"III" if E0 == 2 else "I"}), without hooks',
                  'jouer sans_crochets', 'jouer temoins'])
        fr = fiche()
        poser(fr, 5, wb, adobe, 0x85, couleur)
        L.extend([f'appel 0x5D616 {fr:#x} 1', f'expect32 {JEU:#x} {jeu} {courbe}', f'appel 0x5D716 {fr:#x}',
                  'jouer garder', 'jouer avec_crochets', 'jouer temoins'])
        f = fiche()
        poser(f, mode, wb, adobe)
        L.extend([f'appel 0x5D616 {f:#x} 1',
                  f'expect32 {NETTETE:#x} {NETTETE_RENDUS}                # sharpening Medium high',
                  f'expect32 {SATURATION:#x} {SATURATION_RENDUS}                # saturation Normale',
                  f'expect32 {TONS:#x} {TONS_RENDUS}                # tons Normale',
                  f'expect32 {JEU:#x} {jeu} {courbe}',
                  f'expect8 {f + 0x4C:#x} 0x85               # record (+0x4C): sharpening 4, tone 1, saturation 1',
                  f'expectconv {f + 0x33C:#x} {TBL_JEUX + 48 * jeu:#x} 9 2 0x400   # the record keeps Nikon\'s matrix',
                  f'appel 0x5D716 {f:#x}'])
        attendre_rendu(k, d, slot)
        L.extend([f'expectegal 0x50010000 {REF:#x} 0x22                 # before the camera matrix: like the reference',
                  f'expectegal 0x50010046 {REF + 0x46:#x} 0x12          # including sharpening (0x50010054) and 0x50010056',
                  f'expectegal 0x5001E600 {REF + 0x100 + 0x6200:#x} 0xE00      # ISO and saturation tables (0x5001EC00)'])
        return f

    # 1. the 4 renderings, two families, sRGB
    for k in range(4):
        for wbnom in ('ensoleille', 'incandescent'):
            preglage(k, wbnom, False)
    # 2. autres familles, Adobe RGB, balance auto
    preglage(0, 'ombre', False)
    preglage(1, 'fluo', False, ' (reduced variation)' if 4 in donnees[1]['reductions'] else '')
    preglage(2, 'ombre', False)
    preglage(0, 'ensoleille', True)
    preglage(1, 'incandescent', True)
    preglage(3, 'ensoleille', True)
    preglage(0, 'auto', False, ', record at zero')
    # 3. Normal, Custom, B&W: the hooks let everything through
    for wbnom in ('ensoleille', 'incandescent'):
        wb, F = WB[wbnom]
        identite(f'Normal (Optimiser = 0), balance {wbnom}: identical without hooks', 0, wb, False)
        identite(f'Custom (Optimize image = 5), settings of the record, white balance {wbnom}: identical without hooks', 5, wb,
                 False, 0x66, 0x40)
        identite(f'Black-and-white (Optimize image = 6, Tri-X), white balance {wbnom}: identical without hooks', 6, wb, False)
    identite('Normal (Optimize image = 0), Adobe RGB: identical without hooks', 0, 3, True)
    identite('Custom (Optimize image = 5), Normal, mode I, Adobe RGB: identical without hooks', 5, 3, True, 0x85, 0)
    # 4. two photos, two families: each record carries its set
    k, d = 0, donnees[0]
    L.extend(['', 'titre two photos, two white balances: records computed one after the other, chips loaded afterwards',
              'jouer avec_crochets'])
    fa, fb = fiche(), fiche()
    poser(fa, 1, 3, False)
    poser(fb, 1, 1, False)
    L.extend([f'appel 0x5D616 {fa:#x} 1', f'appel 0x5D616 {fb:#x} 1', f'expect16 {fa + FICHE_JEU:#x} 10', f'expect16 {fb + FICHE_JEU:#x} 3',
              'jouer temoins', f'appel 0x5D716 {fa:#x}'])
    attendre_rendu(k, d, 1)
    L.extend(['jouer temoins', f'appel 0x5D716 {fb:#x}'])
    attendre_rendu(k, d, 0)
    # 5. guards of the hook: set outside the table, mode II, hard-coded matrices
    L.extend(['', 'titre set outside the table (500) then set of mode II (52) in the record: Nikon\'s rendering as the record states it'])
    f = fiche()
    poser(f, 1, 3, False)
    L.extend([f'appel 0x5D616 {f:#x} 1'])
    for jeu in (500, 52):
        L.extend(['jouer temoins', f'poke16 {f + FICHE_JEU:#x} {jeu}', f'appel 0x5D716 {f:#x}',
                  f'expectegal {MATRICE_CAM:#x} {f + 0x33C:#x} 36            # camera and YCbCr: the record',
                  f'expectegal 0x5001E400 {f + 0x39A:#x} 0x80              # sectors: the record',
                  f'expectcourbe 0x50018400 {TBL_COURBES + 0x200 * 3:#x}         # Nikon\'s built-in curve 3'])
    identite('Softer, hard-coded matrix path (bit 4 of 0x9798D753): identical without hooks', 1, 3, False)
    i = len(L) - 1
    while not L[i].startswith('jouer sans_crochets'):
        i -= 1
    L.insert(i, 'poke8 0x9798D753 0x10')
    L.extend(['expect32 0x97BE3DCC 1', 'poke8 0x9798D753 0'])
    L.append('')
    return '\n'.join(L)


def ecrire_scenario():
    import d200_simulateur as sim
    b = sim.firmware()
    texte = scenario(rendus(b), b)
    SCENARIO.write_text(texte, encoding='utf-8')
    print(f'{SCENARIO.relative_to(PROJET)} : {texte.count(chr(10)) + 1} lignes')


# ---------------------------------------------------------------- self-test

def self_test():
    for bit in (0x200, 0x400):
        assert all(decoder_signe_grandeur(signe_grandeur(v, bit), bit) == v for v in range(-bit + 1, bit))
    orig = bytes(patchpy.charger_original('D200B'))
    # the two original calls: LDI:32 then CALL @R12 (without a slot), and the instruction that follows
    assert lire(orig, APPEL_CF86A - 2, 12).hex() == 'd2a69f8c000cf86a971c9f90'      # CALL ce4fa ; LDI:32 ; CALL @R12 ; LEAVE
    assert lire(orig, APPEL_SATURATION, 10).hex() == '9f8c000dcff8971c9b05'        # LDI:32 ; CALL @R12 ; LDI:20 #0xEC00
    assert lire(orig, DCFF8, 8).hex() == '9f8497be7f189720'                        # LDI:32 #0x97BE7F18,R4 ; RET
    assert lire(orig, 0x5D724, 2).hex() == '206a'                                  # LD @(R14,0x18),R10: the record
    s, code = assembler()
    assert not formes_retardees(code), formes_retardees(code)
    assert b'\x20\x61' in code                                                    # LD @(R14,0x18),R1, comme Nikon
    # tables: mode → slot, set → matrix
    t = tables_octets()
    assert [t[0x10 + m] for _, m, _, _, _ in PREGLAGES] == [0, 1, 2, 3] and t[0x10] == t[0x15] == t[0x16] == 0xFF
    assert [indice_jeu(j) for j in (3, 10, 11, 13, 87, 94, 52, 126, 213, 220, 255, 262, 293)] == \
           [0, 1, 1, 1, 0, 1, 0xFF, 0xFF, 6, 7, 6, 7, 11]
    import d200_simulateur as sim
    b = sim.firmware()
    donnees = rendus(b)
    import d200_rendus as dr
    for (nom, *_), d in zip(PREGLAGES, donnees):
        if nom in dr.COULEURS:   # daylight, sRGB: exactly the matrix of the recipe
            assert d['matrices'][1] == d['jour'] == d['matrices'][5], nom
            assert d['secteurs'] == [int(v) for v in dr.recette(nom, None, b, VARIANTE)['secteurs']]
        else:                    # B&W: three equal rows, sum 512, YCbCr BT.601 → Cb = Cr = 0
            assert all(m == d['poids'] * 3 for m in d['matrices']) and sum(d['poids']) == 512
            assert d['secteurs'] == NEUTRE_SECTEURS
    patchs, _ = construire_patchs(orig, donnees)
    autres = {p.stem: charger_patchs(p) for p in AUTRES}
    sans_chevauchement({'d200-preglages': patchs, **autres})
    bp = bytes(patchpy.appliquer(bytearray(orig), patchs + sum(autres.values(), [])))
    assert struct.unpack('>I', lire(bp, APPEL_CF86A + 2, 4))[0] == s.labels['preglage_reglages']
    assert struct.unpack('>I', lire(bp, APPEL_SATURATION + 2, 4))[0] == s.labels['preglage_puce']
    for k, d in enumerate(donnees):
        e = EMPLACEMENTS + k * TAILLE
        assert list(lire(bp, e + OFF_COURBE, 4096)) == d['courbe']
        m = [decoder_signe_grandeur(v, 0x400) for v in struct.unpack('>9H', lire(bp, e + 18 * 7, 18))]
        assert m == d['matrices'][7]
    # nothing other than the hooks and the free space: Nikon's tables (sets, curves, sectors, saturation) intact
    for a0, a1 in ((TBL_JEUX, TBL_JEUX + 48 * N_JEUX), (TBL_COURBES, TBL_COURBES + 0x200 * 21), (0x38B6C0, 0x396E80),
                   (0x3A62DD, 0x3B22DD)):
        assert lire(bp, a0, a1 - a0) == lire(orig, a0, a1 - a0)
    fin = EMPLACEMENTS + len(PREGLAGES) * TAILLE
    red = {NOMS[n]: d['reductions'] for (n, *_), d in zip(PREGLAGES, donnees) if d['reductions']}
    print(f'self-test OK: hooks 0xCDFAE and 0x5DA28, code {len(code)} bytes at {CODE:#x}, tables at {TABLES:#x}, '
          f'4 slots of {TAILLE:#x} bytes ({EMPLACEMENTS:#x}-{fin:#x}); combined with Tri-X and names without an '
          f'overlap; reduced variations: {red or "aucune"}')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('action', nargs='?', choices=['construire', 'build', 'scenario', 'asm'])
    ap.add_argument('--sortie', help='build: folder of the combined JSON and of the firmware (outside d200/build/)')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if a.action == 'construire':
        construire()
    elif a.action == 'build':
        return build(a.sortie)
    elif a.action == 'scenario':
        ecrire_scenario()
    elif a.action == 'asm':
        s, code = assembler()
        for k, v in sorted(s.labels.items(), key=lambda t: t[1]):
            print(f'{v:#08x} {k}')
        print(code.hex())
        fw = CACHE / 'firmwares' / 'd200-preglages-combine' / 'B2000201.BIN'
        if fw.exists():
            print(f'\ndisassembly by the emulator ({fw}) :', flush=True)
            subprocess.run([sys.executable, str(PROJET / 'd200' / 'emulateur' / 'd200emu.py'), '--firmware', str(fw),
                            'desassembler', hex(CODE), str(len(instructions(code)))])
        else:
            print('(disassembly: first run "d200_preglages.py build")')
    else:
        ap.print_help()


if __name__ == '__main__':
    sys.exit(main())
