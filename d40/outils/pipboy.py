#!/usr/bin/env python3
"""Pip-Boy menu in the D40's B firmware: builds the patches, step by step.

The menu on the camera is in French; meaning of the main on-screen words: PRISE DE VUE (shooting), VISU (playback),
PERSO (custom settings), CONFIG (setup), Préréglage (preset), Programme (program), ISO auto (Auto ISO), Qualité
(quality), Balance des blancs (white balance), Taille (size), Réduction du bruit (noise reduction), Marche (on/off),
Vitesse mini (minimum shutter speed), Si trop sombre (if too dark), Complet (full).

Target: design/pipboy-planche.png (validated mockup). Each step gives a patch in the format of
patch.py (original bytes verified); menu-pipboy.json gathers them with menu-preglages.json.

  1 couleurs  3-byte palette 0xD87C3 (223 entries: background, text, bar, rules, tabs) and
              palette 0x1B0000 of the icons (pipboy-palette.json): black and phosphor green.
  2 textes    C+D table of the French language rebuilt in the free space (texts of free length):
              titles PRISE DE VUE, VISU, PERSO, CONFIG and labels of the new entries.
  3 onglets   the Retouche (Retouch) tab disappears: the up/down navigation jumps from CONFIG to VISU
              (2 constants of FUN_00131f8a) and the column draws only 4 tabs (FUN_00146c48).
  4 menus     PRISE DE VUE with 7 entries (Préréglage, Programme, ISO auto, Qualité, Balance des
              blancs, Taille, Réduction du bruit); screens Programme, ISO auto (Marche, ISO mini,
              ISO maxi, Vitesse mini, Si trop sombre, values on the right), Marche and Si trop sombre.
              Data in the place of the lists "Mon menu › Choisir les rubriques" (My menu › Choose items), whose
              option is removed; code in the free space (screen and entry functions). Written values
              (STD, RAP…, VIT, ISO, SOUS, L M S, BLOQ) in a completed copy of glyph sheet 4.

UX critique pass (design/critique-ux.md, table at the top): colors of VISU and of the info
screen, labels, help texts (B table rebuilt), readable ISO auto, ISO mini 200…1600, Menus
reduced to Complet, first row under the title.

  pipboy.py construire            writes patchs/pipboy-1-couleurs.json … pipboy-4-menus.json and menu-pipboy.json
  pipboy.py asm                   listing of the added code
  pipboy.py --self-test

Addresses: ROM = offset in the file + 0x40000; the data copied to RAM at startup
(0x1544C4–0x15D528) are there at ROM + 0x83B8BAEC (CARTE.md §2).
"""
import argparse
import json
import os
import pathlib
import struct
import sys

ICI = pathlib.Path(__file__).resolve().parent
PROJET = ICI.parent
sys.path.insert(0, str(ICI))
sys.path.insert(0, str(PROJET))

import patch as patchpy  # noqa: E402
from chaines import Firmware  # noqa: E402

BASE = 0x40000
RAM = 0x83B8BAEC
PATCHS = PROJET / 'patchs'

# ---------------------------------------------------------------- colors

def ycc(r, g, b):
    y = 16 + 0.257 * r + 0.504 * g + 0.098 * b
    cb = 128 - 0.148 * r - 0.291 * g + 0.439 * b
    cr = 128 + 0.439 * r - 0.368 * g - 0.071 * b
    return bytes(max(0, min(255, round(v))) for v in (y, cb, cr))


VERT = (26, 255, 128)        # phosphor green of the mockup
NOIR = (0, 0, 0)
FILET = (0, 110, 55)         # separators, borders
SOMBRE = (0, 38, 19)         # boxes of the tabs not chosen, secondary backgrounds
VERT_DOUX = (14, 170, 85)    # numbers of the custom settings, grayed text

PAL3 = 0xD87C3               # 223 entries Y Cb Cr
# role of each entry, noted with a probe in the emulator (luminance = entry number)
ROLES = {
    NOIR: [0xC8, 0xCF, 0xCE, 0xD8, 0xAD, 0x78],
    VERT: [0xD2, 0x01, 0xD0, 0x1D, 0x1E, 0x1F, 0x20, 0x65, 0x66, 0x36, 0x93, 0xD9] + [i for i in range(0x21, 0x42) if i != 0x22],
    FILET: [0x12, 0xD3, 0xD4, 0xD5, 0xD6, 0xD7, 0xC9, 0xDB, 0xDA, 0xA8, 0xDC],
    SOMBRE: [0xCC, 0xCD, 0xCA, 0xCB],
    VERT_DOUX: [0x24, 0xD1],
}
ROLES[VERT] += [0xB4, 0x8D]  # color imposed for the battery (FUN_000a1302, Graphic info screen)
# UX critique pass (design/critique-ux.md, C14 to C17), entries noted with the same probe
# (entry i at Y = 16 + i, gray; exact inverse of the truncated conversion of Ecran.java):
#  VISU tab: 0x1C blue rule under the title, 0x68 yellow-brown frame of the tab's icon;
#  info screen: 0x8B white (banner at the bottom AND values RAW, AUTO, S, brackets: a single entry,
#  so the banner becomes a green bar, like the selection of the menus), 0xBA gray of "◆Régler" (Set)
#  (→ black: black text on the bar), 0xBB fill of the large digits, 0xA5 beige disc of the
#  dial, 0x8E and 0xA6 graduations, 0x10 inner circle, 0xA4 grayed sector, 0x8A and 0x89
#  gray icons (P, ⊘N, note, flash), 0xBE exposure compensation, 0x8F L, MF, [ ], 0x91 and 0x92
#  frame counter, 0x07 yellow marker
ROLES[VERT] += [0x1C, 0x68, 0x8B, 0x8E, 0xA6, 0x10, 0x07]
# digits of the info screen (photo of the camera, October 2026; goes with step 8): ghosts of the large digits
# (0xBB) and of the counter (0x91) in very dark green, values in entry 0x94 (green), to which step 8 remaps black
ROLES[SOMBRE] += [0xBB, 0x91]
ROLES[VERT] += [0x94]
# Régler (Set) mode of the info screen (info button) and its choice lists, never recolored (photo and probe of
# October 2026); entries absent from the 35 menu screens probed. 0x17 (text of the chosen box, navy blue
# on the green box) stays Nikon's: the screens of the rescue route use it.
ROLES[NOIR] += [0x97, 0x98, 0xAC, 0xA1]   # light gray backgrounds (screen, darkened panel, column); text of the bottom bar
ROLES[VERT] += [0x9D, 0xA2, 0x86, 0x87, 0x88]   # values of the column, title (brown), chosen box (yellow gradient 0x86-0x88)
ROLES[VERT_DOUX] += [0x9E, 0x8C, 0xB0]    # grayed settings (L, MF, [ ]), column during a choice
ROLES[FILET] += [0x99, 0x9A, 0x9B, 0x9C, 0x9F, 0xA0]   # frames, grayed panel (digits, icons)
ROLES[NOIR] += [0xBA]
ROLES[SOMBRE] += [0xA5]
ROLES[VERT_DOUX] += [0x8A, 0x89, 0xBE, 0x8F, 0xA4, 0x92]
# 0x22 left to Nikon (October 2026): it is the background of the lists of the Classic color set (first flash:
# green on green); the menus forced to Graphic (step 6) do not use it (probe of the 35 screens).
# entries 0x21–0x3F: gradient of the selection bar (0x3F) and its edges; 0x24 = numbers
# of the custom settings, taken over in soft green above (the order of the dict decides: VERT_DOUX last)


def etape_couleurs(b):
    patchs = []
    avant = b[PAL3 - BASE:PAL3 - BASE + 3 * 223]
    apres = bytearray(avant)
    for couleur, entrees in ROLES.items():
        for i in entrees:
            apres[3 * i:3 * i + 3] = ycc(*couleur)
    patchs.append({'offset': hex(PAL3 - BASE), 'avant': {'hex': avant.hex()}, 'apres': {'hex': bytes(apres).hex()},
                   'texte': 'palette 0xD87C3: black background, text, titles, rules and selection bar in phosphor green'})
    ic = json.loads((PATCHS / 'pipboy-palette.json').read_text(encoding='utf-8'))['patchs']
    for p in ic:
        p = dict(p)
        p['texte'] = 'palette 0x1B0000 of the icons tinted green (pipboy-palette.json)'
        patchs.append(p)
    # battery (Thomas's request): icons of sheet 0x4C (64 × 28); each tile is
    # a layer of one color. Outline and bars in green (entry 0x13 of the tinted palette, the
    # closest to phosphor green), the white inner edging (0x67) in black (entry 0).
    for ic in BATTERIE:
        a = icone_adresse(b, ic)
        n = (icone_adresse(b, ic + 1) - a) // 4
        for k in range(n):
            t = a + 4 * k + 1
            c = b[t - BASE]
            neuf = 0x00 if c == 0x67 else 0x13
            patchs.append(remplace(b, t, bytes([c]), bytes([neuf]),
                                   f'battery {ic:#06x}, layer {k}: color {c:#04x} → {neuf:#04x}'))
    return patchs


TBL_ICONES = 0x157904
# battery levels: info screen (0x81EA-0x81EC, 0x81F7-0x81F9, 0x8194, 0x8197), charging (0x8196),
# empty (0x81F3-0x81F6), chosen by FUN_000a1302 (l. 74050 of d40-tout.c) from 0x83CEE4D4
BATTERIE = [0x8194, 0x8196, 0x8197, 0x81EA, 0x81EB, 0x81EC, 0x81ED, 0x81F3, 0x81F4, 0x81F5, 0x81F6, 0x81F7, 0x81F8, 0x81F9]


def icone_adresse(b, ic):
    return struct.unpack('>I', b[TBL_ICONES + 4 * (ic & 0x7FFF) - BASE:][:4])[0]


# ---------------------------------------------------------------- textes

LANGUE = 4                       # French in the language table 0x15C7A4
TABLE_LANGUES = 0x15C7A4
TEXTES = 0x3EA000                # rebuilt French C+D table (free space)
ACC = {'é': b'\x81\x21', 'É': b'\x81\x0f', 'è': b'\x81\x20', 'à': b'\x81\x19', 'ê': b'\x81\x22',
       'î': b'\x81\x26', 'ô': b'\x81\x2a', '×': b'\x81\x15'}


def code_texte(s):
    out = bytearray()
    for c in s:
        out += ACC.get(c) or c.encode('ascii')
    return bytes(out)


# reused text identifiers (D table): labels of the lists "Mon menu › Choisir les
# rubriques" (inaccessible once the option is removed), no literal use in the code
ID = {'programme': 0x19B, 'standard': 0x19D, 'rapide': 0x19E, 'portrait': 0x19F, 'street': 0x1A1,
      'profondeur': 0x1A3, 'pique': 0x1A5, 'sombre': 0x1A6, 's_vitesse': 0x1A7, 's_iso': 0x1A9,
      's_sous': 0x1AB, 'marche': 0x1AC}
NOUVEAUX_TEXTES = {
    # UX critique pass: C6, C7 (singular, agreement), C5 (Menus), C20 (CONFIG), C21 (PERSO 06),
    # point 16 of the critique (OFF / ON instead of Désactivée / Activée, like the value on the right)
    0x0022: 'Préréglage', 0x002D: 'Personnalisé', 0x00AA: 'Menus', 0x00AB: 'Date et heure',
    0x00AC: 'Luminosité écran', 0x00AE: 'Langue', 0x020C: 'Style écran infos', 0x0215: 'Infos auto',
    0x0071: 'Sans carte', 0x0083: 'Bloqué', 0x0084: 'Autorisé', 0x0089: 'OFF', 0x008A: 'ON',
    0x0048: 'OFF', 0x0049: 'ON',     # Réduction du bruit (noise reduction), same rule
    ID['marche']: 'Marche',
    0x0000: 'VISU', 0x0021: 'PRISE DE VUE', 0x006D: 'PERSO', 0x00A8: 'CONFIG',
    0x0024: 'Qualité', 0x0074: 'ISO auto', 0x013F: 'ISO maxi', 0x0140: 'Vitesse mini',
    0x01F8: 'ISO mini',
    ID['programme']: 'Programme', ID['standard']: 'Standard', ID['rapide']: 'Sujet rapide',
    ID['portrait']: 'Portrait', ID['street']: 'Street', ID['profondeur']: 'Profondeur',
    ID['pique']: 'Piqué max', ID['sombre']: 'Si trop sombre', ID['s_vitesse']: 'Baisser la vitesse',
    ID['s_iso']: 'Monter en ISO', ID['s_sous']: 'Sous-exposer',
}


# help texts (? button): B table of the French rebuilt too, B pointer of the language in the
# language table (copied to RAM and read by langue_choisir, like A and C). Format: 1st byte =
# number of lines, lines separated by "\n". Ids 0x4000 | number; 141 original help texts (0 to 0x8C).
TEXTES_B = 0x3ED000              # free space, after the C+D table
AIDE_NB_ORIG = 141
AIDE = {'preglage': 0x26, 'programme': 0x8D, 'isoauto': 0x8E, 'sombre': 0x8F, 'isomini': 0x90}
NOUVELLES_AIDES = {
    # one line per element; "Terme:" at the start of a line is displayed highlighted (like Nikon's help texts)
    # C9: help of the Préréglage row of PRISE DE VUE (it was Nikon's generic text)
    AIDE['preglage']: ["Rendu des JPEG, NEF intact.", "N: Nikon d'origine.", "HB: Hasselblad.",
                       "CC: Classic Chrome.", "PF: Positive Film.", "TX, H5: N&B Tri-X, HP5.",
                       "Personnalisé: réglages fins de Nikon."],
    # C10
    AIDE['programme']: ["Choix de vitesse et ouverture.", "Rapide: 1/500 et plus.",
                        "Portrait: pleine ouverture, 1/125 et plus.", "Street: f/5,6, 1/250 et plus.", "Profondeur: f/11.",
                        "Piqué: meilleure ouverture de l'objectif."],
    AIDE['isoauto']: ["Le boîtier monte en ISO quand la vitesse descend sous la vitesse mini, "
                      "sans dépasser l'ISO maxi."],
    AIDE['sombre']: ["Quand la vitesse mini et l'ISO maxi sont atteints:", "Vitesse: baisser la vitesse.",
                     "ISO: monter au-delà du maxi.", "Sous: sous-exposer."],
    AIDE['isomini']: ["Sensibilité de départ: le boîtier ne descend jamais en dessous."],
}


def aide_texte(paragraphes, largeur=30):
    lignes = []
    for s in paragraphes:
        cur = ''
        for m in s.split():
            if cur and len(cur) + 1 + len(m) > largeur:
                lignes.append(cur)
                cur = m
            else:
                cur = f'{cur} {m}' if cur else m
        lignes.append(cur)
    return bytes([len(lignes)]) + b'\n'.join(code_texte(l) for l in lignes)


def table_aides(b_preglages):
    """Patches of the rebuilt French B table (original help texts + NOUVELLES_AIDES)."""
    fw = Firmware.__new__(Firmware)
    fw.b = bytes(b_preglages)
    ch = fw.chaines(LANGUE)
    n = max(NOUVELLES_AIDES) + 1
    morceaux = []
    for i in range(n):
        if i in NOUVELLES_AIDES:
            morceaux.append(aide_texte(NOUVELLES_AIDES[i]))
        else:
            assert i < AIDE_NB_ORIG
            morceaux.append(ch[('B', i)][1])
    ptr, data, a = bytearray(), bytearray(), TEXTES_B + 4 * (n + 1)
    for m in morceaux:
        ptr += struct.pack('>I', a)
        data += m
        a += len(m)
    ptr += struct.pack('>I', a)
    neuf = bytes(ptr + data)
    off = TEXTES_B - BASE
    avant = b_preglages[off:off + len(neuf)]
    assert avant == b'\xff' * len(neuf), 'free space of the help texts occupied'
    assert TEXTES_B + len(neuf) <= GLYPHES, 'help texts too long'
    pb = TABLE_LANGUES + 4 * (3 * LANGUE + 1)
    return [
        {'offset': hex(off), 'avant': {'hex': avant.hex()}, 'apres': {'hex': neuf.hex()},
         'texte': f'rebuilt French B table (help texts) ({n} help texts, of which {len(NOUVELLES_AIDES)} new, {len(neuf)} bytes)'},
        {'offset': hex(pb - BASE), 'avant': {'hex': b_preglages[pb - BASE:pb - BASE + 4].hex()},
         'apres': {'hex': struct.pack('>I', TEXTES_B).hex()},
         'texte': 'B pointer (help texts) of language 4 (French) to the rebuilt table'},
    ]


def etape_textes(b_preglages):
    """b_preglages: firmware with menu-preglages.json applied (its labels are taken over)."""
    fw = Firmware.__new__(Firmware)
    fw.b = bytes(b_preglages)
    t = fw.tables(LANGUE)
    ch = fw.chaines(LANGUE)
    nc, nd = len(t['C']), len(t['D'])
    morceaux = []
    for i in range(nc):
        morceaux.append(ch[('C', i)][1])
    pre = {0x22, 0x28, 0x29, 0x2A, 0x2B, 0x2C, 0x13C}  # labels of menu-preglages, padded with spaces
    for i in range(nd):
        o = ch[('D', i)][1]
        if i in NOUVEAUX_TEXTES:
            o = code_texte(NOUVEAUX_TEXTES[i])
        elif i in pre:
            o = o.rstrip(b' ')
        morceaux.append(o)
    n = len(morceaux)
    pointeurs = TEXTES
    blob = TEXTES + 4 * (n + 1)
    ptr, data, a = bytearray(), bytearray(), blob
    for m in morceaux:
        ptr += struct.pack('>I', a)
        data += m
        a += len(m)
    ptr += struct.pack('>I', a)  # sentinel: length of the last string
    neuf = bytes(ptr + data)
    off = TEXTES - BASE
    avant = b_preglages[off:off + len(neuf)]
    assert avant == b'\xff' * len(neuf), 'free space of the texts occupied'
    pc = TABLE_LANGUES + 4 * (3 * LANGUE + 2)
    patchs = [
        {'offset': hex(off), 'avant': {'hex': avant.hex()}, 'apres': {'hex': neuf.hex()},
         'texte': f'rebuilt French C+D table ({nc} + {nd} strings, {len(neuf)} bytes)'},
        {'offset': hex(pc - BASE), 'avant': {'hex': b_preglages[pc - BASE:pc - BASE + 4].hex()},
         'apres': {'hex': struct.pack('>I', pointeurs).hex()},
         'texte': 'C pointer of language 4 (French) to the rebuilt table'},
        # the D table is not deduced from C: langue_choisir (0x9B14E) takes it from a constant
        # per language (LDI:32 #0x2B124C,R11 at 0x9B174 for French)
        remplace(b_preglages, 0x9B176, struct.pack('>I', 0x2B124C), struct.pack('>I', TEXTES + 4 * nc),
                 'langue_choisir: D pointer of the French (constant of the code) to the rebuilt table'),
    ]
    return patchs + table_aides(b_preglages)


# ---------------------------------------------------------------- onglets

def mot(b, a, n=4):
    return b[a - BASE:a - BASE + n]


def remplace(b, adresse, avant, apres, texte):
    assert mot(b, adresse, len(avant)) == avant, (hex(adresse), mot(b, adresse, len(avant)).hex(), avant.hex())
    return {'offset': hex(adresse - BASE), 'avant': {'hex': avant.hex()}, 'apres': {'hex': apres.hex()}, 'texte': texte}


VISU, PDV, PERSO, CONFIG, RETOUCHE = (a + RAM for a in (0x1592D0, 0x1598E0, 0x15A380, 0x15AEC0, 0x15BDC0))


def etape_onglets(b):
    P = struct.pack
    return [
        remplace(b, 0x13208E, P('>I', RETOUCHE), P('>I', CONFIG),
                 'FUN_00131f8a, up button on VISU: CONFIG instead of RETOUCHE'),
        remplace(b, 0x13218A, P('>I', RETOUCHE), P('>I', VISU),
                 'FUN_00131f8a, down button on CONFIG: VISU instead of RETOUCHE'),
        remplace(b, 0x146DE0, bytes.fromhex('a858'), bytes.fromhex('a848'),
                 'FUN_00146c48: CMP #5 → #4, the column draws only 4 tabs'),
        remplace(b, 0x146CC6, bytes.fromhex('a858'), bytes.fromhex('a848'),
                 'FUN_00146c48 (mode 6) : CMP #5 → #4'),
    ]


# ---------------------------------------------------------------- FR assembler (subset)

COND = {'ra': 0, 'no': 1, 'eq': 2, 'ne': 3, 'c': 4, 'nc': 5, 'n': 6, 'p': 7, 'v': 8, 'nv': 9,
        'lt': 0xA, 'ge': 0xB, 'le': 0xC, 'gt': 0xD, 'ls': 0xE, 'hi': 0xF}


class Asm:
    """Two-pass assembler for the Fujitsu FR (encodings verified against the disassembler of
    nikon-firmware-tools: see self-test and `pipboy.py asm`)."""

    def __init__(self, org):
        self.org = org
        self.items = []      # (address, bytes | (kind, label, ...))
        self.labels = {}
        self.pc = org

    def _w(self, *mots):
        for m in mots:
            self.items.append((self.pc, struct.pack('>H', m & 0xFFFF)))
            self.pc += 2

    def label(self, nom):
        assert nom not in self.labels, nom
        self.labels[nom] = self.pc

    def align(self, n=4):
        while self.pc % n:
            self.nop()

    def data16(self, v):
        self._w(v)

    def data32(self, v):
        self._w(v >> 16, v)

    def ldi32(self, v, ri):
        if isinstance(v, str):
            self.items.append((self.pc, ('ldi32', v, ri)))
            self.pc += 6
        else:
            self._w(0x9F80 | ri, (v >> 16) & 0xFFFF, v & 0xFFFF)

    def ldi8(self, v, ri):
        assert 0 <= v <= 0xFF
        self._w(0xC000 | v << 4 | ri)

    def ld(self, rj, ri):      self._w(0x0400 | rj << 4 | ri)   # LD @Rj,Ri
    def lduh(self, rj, ri):    self._w(0x0500 | rj << 4 | ri)
    def ldub(self, rj, ri):    self._w(0x0600 | rj << 4 | ri)
    def ld13(self, rj, ri):    self._w(0x0000 | rj << 4 | ri)   # LD @(R13,Rj),Ri
    def lduh13(self, rj, ri):  self._w(0x0100 | rj << 4 | ri)
    def ldub13(self, rj, ri):  self._w(0x0200 | rj << 4 | ri)
    def st(self, ri, rj):      self._w(0x1400 | rj << 4 | ri)   # ST Ri,@Rj
    def sth(self, ri, rj):     self._w(0x1500 | rj << 4 | ri)
    def stb(self, ri, rj):     self._w(0x1600 | rj << 4 | ri)
    def st13(self, ri, rj):    self._w(0x1000 | rj << 4 | ri)   # ST Ri,@(R13,Rj)
    def sth13(self, ri, rj):   self._w(0x1100 | rj << 4 | ri)
    def stb13(self, ri, rj):   self._w(0x1200 | rj << 4 | ri)
    def add(self, rj, ri):     self._w(0xA600 | rj << 4 | ri)
    def addi(self, i, ri):     assert 0 <= i <= 15; self._w(0xA400 | i << 4 | ri)
    def cmp(self, rj, ri):     self._w(0xAA00 | rj << 4 | ri)
    def cmpi(self, i, ri):     assert 0 <= i <= 15; self._w(0xA800 | i << 4 | ri)
    def mov(self, rj, ri):     self._w(0x8B00 | rj << 4 | ri)
    def lsl(self, u, ri):      assert 0 <= u <= 15; self._w(0xB400 | u << 4 | ri)
    def lsr(self, u, ri):      assert 0 <= u <= 15; self._w(0xB000 | u << 4 | ri)
    def and_(self, rj, ri):    self._w(0x8200 | rj << 4 | ri)   # AND Rj,Ri
    def or_(self, rj, ri):     self._w(0x9200 | rj << 4 | ri)   # OR Rj,Ri: Ri ← Ri | Rj
    def extsh(self, ri):       self._w(0x97A0 | ri)
    def extub(self, ri):       self._w(0x9790 | ri)
    def call_r(self, ri):      self._w(0x9710 | ri)
    def jmp_r(self, ri):       self._w(0x9700 | ri)
    def ret(self):             self._w(0x9720)
    def push_rp(self):         self._w(0x1781)
    def pop_rp(self):          self._w(0x0781)
    def push(self, ri):        self._w(0x1700 | ri)
    def pop(self, ri):         self._w(0x0700 | ri)
    def nop(self):             self._w(0x9FA0)
    def bandl(self, u, ri):    self._w(0x8000 | u << 4 | ri)
    def bandh(self, u, ri):    self._w(0x8100 | u << 4 | ri)
    def borl(self, u, ri):     self._w(0x9000 | u << 4 | ri)
    def borh(self, u, ri):     self._w(0x9100 | u << 4 | ri)
    def sub(self, rj, ri):     self._w(0xAC00 | rj << 4 | ri)   # SUB Rj,Ri: Ri ← Ri − Rj
    def add2(self, i, ri):     assert -16 <= i <= -1; self._w(0xA500 | (i & 0xF) << 4 | ri)
    def extuh(self, ri):       self._w(0x97B0 | ri)

    def addsp(self, s):
        assert s % 4 == 0 and -512 <= s <= 508
        self._w(0xA300 | (s // 4) & 0xFF)

    def ldi20(self, v, ri):
        assert 0 <= v <= 0xFFFFF
        self._w(0x9B00 | (v >> 16) << 4 | ri, v & 0xFFFF)

    def ldi(self, v, ri):
        """Numeric constant: LDI:8, LDI:20 or LDI:32 according to its size."""
        if 0 <= v <= 0xFF:
            self.ldi8(v, ri)
        elif 0 <= v <= 0xFFFFF:
            self.ldi20(v, ri)
        else:
            self.ldi32(v & 0xFFFFFFFF, ri)

    def brut(self, octets):
        """Raw data (even length)."""
        octets = bytes(octets)
        if len(octets) % 2:
            octets += b'\x00'
        for i in range(0, len(octets), 2):
            self._w(octets[i] << 8 | octets[i + 1])

    def b(self, cond, label):
        self.items.append((self.pc, ('b', label, COND[cond])))
        self.pc += 2

    def appel(self, cible):
        """Absolute CALL through R12 (R12 overwritten)."""
        self.ldi32(cible, 12)
        self.call_r(12)

    def octets(self):
        out = bytearray()
        for a, x in self.items:
            if isinstance(x, bytes):
                out += x
            elif x[0] == 'b':
                cible = self.labels[x[1]]
                d = (cible - (a + 2)) // 2
                assert -128 <= d <= 127, f'branch too far to {x[1]}'
                out += struct.pack('>H', 0xE000 | x[2] << 8 | (d & 0xFF))
            elif x[0] == 'ldi32':
                v = self.labels[x[1]]
                out += struct.pack('>HI', 0x9F80 | x[2], v)
        return bytes(out)


# ---------------------------------------------------------------- menus

CODE = 0x3E8000                  # added code (free space, never used by Nikon)
ZONE = (0x15B920, 0x15BAF0)      # lists "Mon menu › Choisir les rubriques" Retouche + Config
ZONE2 = (0x15BAF0, 0x15BC40)     # list "Choisir les rubriques" of the Custom settings (same fate)
TBL_ECRANS = 0x156644
TBL_N = 0x154CAC                 # records per entry number (12 bytes), RAM 0x83CE0798
MENU_COURANT = 0x83CEE49C
PDV_HDR = 0x1598E0
PDV_ENTREES_ORIG = 0x159900
ENTREE_SOUS_MENU = 0x143EE4      # record function: go into the submenu of the entry
SURBRILLANCE = 0x132D0C          # FUN_00132d0c(index): places the highlight (with scrolling)
ENVOI_CMD5 = 0x138546            # sends block 0x83CE974D (14 bytes) to the A processor
ISO_OCTET = 0x83CE974F           # Auto ISO: bit 7 on/off, bits 4-6 maximum ISO, bits 0-3 minimum shutter speed
ISO_SENS_OCTET = 0x83CE957D      # sensitivity: 0x48 = 200, +12 per EV (0x78 = HI 1), read by 0x146316
POS_7 = 0x15C580 + RAM           # positions of the 7-row list (Setup menu)
POS_HAUT = 0x15C528 + RAM        # 7 rows under the title (x 88, y 43…211): those of Préréglage (C13)
POS_SOUS = 0x15C560 + RAM        # 5 rows under the subtitle (y 71…183): screens with a breadcrumb trail (C11, C13)
ISO_SENS = 0x159960              # ISO sensitivity menu (becomes ISO mini)
ISO_SENS_ENTREE = 0x146316
ISO_MAXI = 0x15AA10
ISO_VITESSE = 0x15A970
ECRAN_PROG, ECRAN_ISO, ECRAN_SOMBRE, ECRAN_MARCHE = 70, 71, 72, 73   # recycled "Mon menu" screens
ECRAN_ISO_SENS, ECRAN_CSM = 32, 68
CSM_CONFIG = 0x15B850            # menu "Menu CSM/Config.": Simple, Complet, Mon menu
ATTR_VALEURS = 0x0002            # header attribute: sub-screen, value (icon) on the right
ATTR_CHOIX = 0x0010              # sub-screen, choice list (that of the Nikon screens)
# Programme and Si trop sombre, kept at power-off (V1, October 2026): two free bytes of settings
# block no. 10 (0x83CED248, 12 bytes) of table 0xD5364, which task 4 writes to flash (0x180000 /
# 0x190000, log) at power-off and which FUN_0006b44c reads back at startup, like the color mode
# (block 2) or the language (block 1). No reference to 0x83CED24E or 0x83CED24F in the code (Ghidra's C
# and constants of the binary); the value read back is bounded before use (an old firmware may have written there).
PROG_OCTET = 0x83CED24E          # 0 Standard … 5 Piqué max (maximum sharpness)
SOMBRE_OCTET = 0x83CED24F        # 0 lower the shutter speed, 1 raise the ISO, 2 underexpose
PROG_MAX, SOMBRE_MAX = 5, 2

# recycled entry numbers ("Mon menu" lists, 0x144–0x17C)
N = {'programme': 0x144, 'isoauto': 0x145, 'prog0': 0x146, 'iso_non': 0x14C, 'iso_oui': 0x14D,
     'iso_mini': 0x14E, 'iso_maxi': 0x14F, 'iso_vitesse': 0x150, 'sombre': 0x151, 'sombre0': 0x152,
     'marche': 0x155}


def disposition():
    lieu = {}
    a = ZONE[0]
    # sizes unchanged since v1 (iso keeps 0x80 for 5 entries); the "values" slot is no longer
    # read since V1 (choices stored in the saved settings block, see PROG_OCTET)
    for nom, taille in (('pdv', 7 * 16), ('prog', 0x20 + 6 * 16), ('iso', 0x20 + 6 * 16),
                        ('sombre', 0x20 + 3 * 16), ('valeurs', 16)):
        lieu[nom] = a
        a += taille
    assert a <= ZONE[1], hex(a)
    # no header at the original address 0x15BAF0: Nikon recognizes there the list "Choisir les
    # rubriques" of the Custom settings and draws the pencil of the tab next to the title
    a = ZONE2[0] + 0x10
    for nom, taille in (('marche', 0x20 + 2 * 16),):
        lieu[nom] = a
        a += taille
    assert a <= ZONE2[1], hex(a)
    return lieu


def entree(icone, libelle, aide, f6, numero, sous_menu):
    return struct.pack('>HHHHHHI', icone, libelle, aide, f6, 1, numero, sous_menu)


def entete(titre, sous_titre, attr, nb, ecran, parent, positions, entrees):
    return struct.pack('>HHHHHHHHHHIII', titre, sous_titre, attr, 1, nb, nb, 0, 0, 0, ecran,
                       parent, positions, entrees)


# value icons (ISO auto, C4): Nikon lists, in the order of the settings
ICONES_ISO = [0x8036, 0x803C, 0x8040, 0x8035, 0x8044]                 # 200 400 800 1600 HI 1
ICONES_MAXI = [0x803C, 0x803C, 0x8040, 0x8035] + [0x8035] * 4          # bits 4-6: 1 = 400 … 3 = 1600
ICONES_VIT = [0x80BE, 0x80C6, 0x80C3, 0x80BF, 0x80C7, 0x80C4, 0x80C1, 0x80CE] + [0x80C3] * 8   # 1/125 … 1 s


def code_menus(lieu):
    """Added functions. Registers: R0-R7, R12, R13 free (convention of the Fujitsu compiler)."""
    L = {k: v + RAM for k, v in lieu.items()}
    s = Asm(CODE)

    def borner(ri, maxi, tmp, nom):
        """Ri = 0 if Ri > maxi (value read back from flash, perhaps written by another firmware)."""
        s.ldi8(maxi, tmp)
        s.cmp(tmp, ri)
        s.b('le', nom)
        s.ldi8(0, ri)
        s.label(nom)

    # --- screen 14 (PRISE DE VUE): original entry, then the 7-entry list
    s.label('pdv_entree')
    s.push_rp()
    s.appel(0x143B46)                    # original ecran014_entree (values in the old list)
    s.ldi32(PDV_HDR + RAM, 4)
    s.ldi8(0x1C, 13)
    s.ld13(4, 0)
    s.ldi32(0x83CE06B8, 1)               # "Mon menu" active: list filtered by Nikon, left alone
    s.cmp(1, 0)
    s.b('eq', 'pdv_fin')
    s.ldi32(L['pdv'], 6)
    s.st13(6, 4)                         # +1C: new list
    s.ldi8(7, 1)
    s.ldi8(0x08, 13)
    s.sth13(1, 4)                        # +8: 7 selectable (FUN_0014385c, patched, says 7 too)
    s.ldi8(0x0A, 13)
    s.sth13(1, 4)                        # +A: 7 entries
    s.ldi32(PDV_ENTREES_ORIG + RAM, 5)
    for k, m in ((0, 0), (1, 3), (2, 5), (3, 4), (5, 6)):   # values: old rank → new
        s.ldi8(16 * k, 13)
        s.lduh13(5, 1)
        s.ldi8(16 * m, 13)
        s.sth13(1, 6)
    s.ldi32(ISO_OCTET, 0)                # ISO auto: icon OFF (0x80AB) or ON (0x80AC)
    s.ldub(0, 1)
    s.ldi8(0x80, 2)
    s.extub(1)
    s.ldi32(0x80AB, 3)
    s.cmp(2, 1)
    s.b('lt', 'pdv_off')
    s.addi(1, 3)
    s.label('pdv_off')
    s.ldi8(0x20, 13)
    s.sth13(3, 6)
    s.ldi32(PROG_OCTET, 0)               # Programme: icon of the chosen program
    s.ldub(0, 1)
    borner(1, PROG_MAX, 2, 'pdv_prog_ok')
    s.lsl(1, 1)
    s.ldi32('icones_prog', 0)
    s.add(0, 1)
    s.lduh(1, 1)
    s.ldi8(0x10, 13)
    s.sth13(1, 6)
    s.label('pdv_fin')
    s.pop_rp()
    s.ret()

    # --- entry of the Programme and Si trop sombre screens: highlight = stored value
    for nom, octet, maxi in (('prog', PROG_OCTET, PROG_MAX), ('sombre', SOMBRE_OCTET, SOMBRE_MAX)):
        s.label(f'{nom}_entree')
        s.ldi32(octet, 0)
        s.ldub(0, 4)
        borner(4, maxi, 1, f'{nom}_borne')
        s.ldi32(SURBRILLANCE, 12)
        s.jmp_r(12)                      # FUN_00132d0c(R4), direct return to the caller
        # --- action of an entry: store the chosen index, return to the parent menu
        s.label(f'{nom}_choix')
        s.ldi32(MENU_COURANT, 4)
        s.ld(4, 0)
        s.ldi8(0x0E, 13)
        s.lduh13(0, 1)
        s.ldi8(0x0C, 13)
        s.lduh13(0, 2)
        s.add(2, 1)
        s.ldi32(octet, 3)
        s.stb(1, 3)
        s.ldi8(0x14, 13)
        s.ld13(0, 0)
        s.st(0, 4)
        s.ret()

    # --- ISO auto (C4): each row receives the icon of its value; the highlight stays where
    # it is (return from a sub-screen). R1 = index in the table, set at +0 of the entry.
    def poser(table, k):
        s.lsl(1, 1)
        s.ldi32(table, 0)
        s.add(0, 1)
        s.lduh(1, 1)
        s.ldi8(16 * k, 13)
        s.sth13(1, 6)

    s.label('iso_entree')
    s.ldi32(L['iso'] + 0x20, 6)
    s.ldi32(ISO_OCTET, 0)                # row 0: on/off (bit 7)
    s.ldub(0, 1)
    s.lsr(7, 1)
    poser('icones_marche', 0)
    s.ldi32(ISO_SENS_OCTET, 0)           # row 1: ISO mini = sensitivity set
    s.ldub(0, 2)
    s.ldi8(0, 1)
    for k, seuil in enumerate((0x54, 0x60, 0x6C, 0x78)):
        s.ldi8(seuil, 3)
        s.cmp(3, 2)
        s.b('lt', 'iso_sens_ok')
        s.addi(1, 1)
    s.label('iso_sens_ok')
    poser('icones_iso', 1)
    s.ldi32(ISO_OCTET, 0)                # row 2: ISO maxi (bits 4-6)
    s.ldub(0, 1)
    s.lsr(4, 1)
    s.ldi8(7, 2)
    s.and_(2, 1)
    poser('icones_maxi', 2)
    s.ldi32(ISO_OCTET, 0)                # row 3: minimum shutter speed (bits 0-3)
    s.ldub(0, 1)
    s.ldi8(0xF, 2)
    s.and_(2, 1)
    poser('icones_vit', 3)
    s.ldi32(SOMBRE_OCTET, 0)             # row 4: Si trop sombre
    s.ldub(0, 1)
    s.ldi8(3, 2)
    s.and_(2, 1)
    poser('icones_sombre', 4)
    s.ret()

    # --- ISO auto › Marche: highlight on OFF or ON
    s.label('marche_entree')
    s.ldi32(ISO_OCTET, 0)
    s.ldub(0, 4)
    s.lsr(7, 4)
    s.ldi32(SURBRILLANCE, 12)
    s.jmp_r(12)
    # --- OFF / ON (like the original action 0x136454: byte, flag, sending to the A), return to ISO auto
    s.label('iso_choix')
    s.push_rp()
    s.ldi32(MENU_COURANT, 4)
    s.ld(4, 0)
    s.ldi8(0x0C, 13)
    s.lduh13(0, 1)
    s.ldi32(ISO_OCTET, 5)
    s.ldi32(0x83CED100, 6)
    s.cmpi(0, 1)
    s.b('ne', 'iso_oui')
    s.bandh(0x7, 5)                      # bit 7 to 0
    s.bandl(0xB, 6)                      # 0x83CED100 bit 2 to 0
    s.b('ra', 'iso_envoi')
    s.label('iso_oui')
    s.borh(0x8, 5)
    s.borl(0x4, 6)
    s.label('iso_envoi')
    s.appel(ENVOI_CMD5)
    s.ldi32(MENU_COURANT, 4)
    s.ld(4, 0)
    s.ldi8(0x14, 13)
    s.ld13(0, 0)
    s.st(0, 4)
    s.pop_rp()
    s.ret()

    # --- ISO mini (C12): Nikon's ISO sensitivity screen, list reduced to 200…1600 (the list starts from
    # entry 200, 4 entries). The original function computes the highlight relative to the start of
    # the list (hence correct) but removes a selectable entry in P, S, A, M (to gray out
    # "Automatique"): it is given back, the index is bounded to 0…3 and the highlight is placed again.
    s.label('isomini_entree')
    s.push_rp()
    s.appel(ISO_SENS_ENTREE)
    s.ldi32(ISO_SENS + RAM, 5)
    s.ldi8(4, 1)
    s.ldi8(0x08, 13)
    s.sth13(1, 5)                        # +8: 4 selectable
    s.ldi32(MENU_COURANT, 0)
    s.ld(0, 0)
    s.ldi8(0x0C, 13)
    s.lduh13(0, 4)
    s.extsh(4)
    s.ldi8(3, 2)
    s.cmp(2, 4)
    s.b('le', 'isomini_pas_trop')
    s.mov(2, 4)
    s.label('isomini_pas_trop')
    s.cmpi(0, 4)
    s.b('ge', 'isomini_pose')
    s.ldi8(0, 4)
    s.label('isomini_pose')
    s.appel(SURBRILLANCE)
    s.pop_rp()
    s.ret()

    # --- Menus (C5): a single entry, Complet
    s.label('csm_entree')
    s.ldi8(0, 4)
    s.ldi32(SURBRILLANCE, 12)
    s.jmp_r(12)

    s.align(4)
    for nom, table in (('icones_prog', ICONES_PROG), ('icones_marche', [0x80AB, 0x80AC]),
                       ('icones_iso', ICONES_ISO), ('icones_maxi', ICONES_MAXI), ('icones_vit', ICONES_VIT),
                       ('icones_sombre', ICONES_SOMBRE + [ICONES_SOMBRE[0]])):
        s.label(nom)
        for ic in table:
            s.data16(ic)
    return s


# ---------------------------------------------------------------- value icons

# Written values (C8, C22, C21, and Si trop sombre for C4): 80 × 40 glyphs of sheet 4, the one with
# OFF, ON, AUTO, LOCK (32-point capitals, rows 4 to 35, centered). The sheet has no room:
# its 21 glyphs are copied into the free space (GLYPHES), followed by the new ones, and its descriptor
# (0x1B01A0 + 12 × 4) points to the copy. The original glyphs stay in place.
PLANCHES = 0x1B01A0
PLANCHE_VAL = 4
GLYPHES = 0x400000               # free space (after the help texts)
COULEUR_VALEUR = 0x4B            # color of the values (OFF, RAW…) in palette 0x1B0000
# recycled icons: the 6 of the Retouche tab (0x8173–0x8178, no longer drawn since step 3)
# for Programme; HI 0.3 / 0.5 / 0.7 (0x8041–0x8043: the D40 has only HI 1, no menu entry and no
# code refers to them) for Si trop sombre; image size (0x811B–0x811D, C22) and LOCK (0x8010, C21)
# redrawn in letters
ICONES_PROG = list(range(0x8173, 0x8179))
MOTS_PROG = ['STD', 'RAP', 'PORT', 'STR', 'PROF', 'PIQ']
ICONES_SOMBRE = [0x8041, 0x8042, 0x8043]
MOTS_SOMBRE = ['VIT', 'ISO', 'SOUS']
VALEURS_ECRITES = (list(zip(ICONES_PROG, MOTS_PROG)) + list(zip(ICONES_SOMBRE, MOTS_SOMBRE))
                   + [(0x811B, 'L'), (0x811C, 'M'), (0x811D, 'S'), (0x8010, 'BLOQ')])


def pictos_valeurs(b):
    import icones
    desc = PLANCHES + 12 * PLANCHE_VAL
    l, h, rl = b[desc - BASE], b[desc - BASE + 1], b[desc - BASE + 6] >> 3
    assert (l, h, rl) == (80, 40, 10)
    donnees = struct.unpack('>I', mot(b, desc + 8))[0]
    taille = h * rl
    n0 = (struct.unpack('>I', mot(b, PLANCHES + 12 * (PLANCHE_VAL - 1) + 8))[0] - donnees) // taille
    assert n0 == 21, n0              # data of sheet 3 right after those of sheet 4
    pl = {'l': l, 'h': h, 'octets_ligne': rl}
    neuf = bytearray(b[donnees - BASE:donnees - BASE + n0 * taille])
    patchs = []
    for k, (ic, motv) in enumerate(VALEURS_ECRITES):
        g = n0 + k
        neuf += icones.dessiner(motv, pl)
        a = icone_adresse(b, ic)
        nb = (icone_adresse(b, ic + 1) - a) // 4
        tuile = bytes([0x00, COULEUR_VALEUR, 0x80 | PLANCHE_VAL, g])
        patchs.append(remplace(b, a, mot(b, a, 4 * nb), tuile * nb, f'icon {ic:#06x} → value " {motv}" (sheet 4, glyph {g:#x})'))
    off = GLYPHES - BASE
    assert b[off:off + len(neuf)] == b'\xff' * len(neuf)
    patchs.insert(0, {'offset': hex(off), 'avant': {'hex': b[off:off + len(neuf)].hex()}, 'apres': {'hex': bytes(neuf).hex()},
                      'texte': f'sheet 4 (values 80 × 40) copied and completed: {n0} original glyphs + {len(VALEURS_ECRITES)} words'})
    patchs.insert(1, remplace(b, desc + 8, struct.pack('>I', donnees), struct.pack('>I', GLYPHES),
                              'descriptor of sheet 4: data to the completed copy'))
    return patchs


def etape_menus(b):
    lieu = disposition()
    s = code_menus(lieu)
    code = s.octets()
    lab = s.labels
    L = {k: v + RAM for k, v in lieu.items()}
    patchs = []
    off = CODE - BASE
    assert b[off:off + len(code)] == b'\xff' * len(code)
    assert CODE + len(code) <= TEXTES
    patchs.append({'offset': hex(off), 'avant': {'hex': b[off:off + len(code)].hex()}, 'apres': {'hex': code.hex()},
                   'texte': f'added code ({len(code)} bytes): entry of PRISE DE VUE, screens Programme, ISO auto, '
                            'Marche, Si trop sombre, ISO mini, Menus'})

    A = {k: 0x4000 | v for k, v in AIDE.items()}
    # data in the recycled area
    o = mot(b, PDV_ENTREES_ORIG, 96)
    ent = [o[16 * i:16 * i + 16] for i in range(6)]
    pdv = (ent[0]
           + entree(0xFFFF, ID['programme'], A['programme'], 4, N['programme'], L['prog'])
           + entree(0xFFFF, 0x0074, A['isoauto'], 4, N['isoauto'], L['iso'])
           + ent[1] + ent[3] + ent[2] + ent[5])
    prog = entete(ID['programme'], 0xFFFF, ATTR_CHOIX, 6, ECRAN_PROG, PDV_HDR + RAM, POS_HAUT, L['prog'] + 0x20)
    for i, k in enumerate(('standard', 'rapide', 'portrait', 'street', 'profondeur', 'pique')):
        prog += entree(0xFFFF, ID[k], A['programme'], 0, N['prog0'] + i, 0)
    # ISO auto (C4): on/off and settings, value on the right (f6 = 5: icon displayed)
    iso = entete(0x0074, 0xFFFF, ATTR_VALEURS, 5, ECRAN_ISO, PDV_HDR + RAM, POS_HAUT, L['iso'] + 0x20)
    iso += entree(0x80AB, 0x0074, A['isoauto'], 5, N['marche'], L['marche'])
    iso += entree(0x8036, 0x01F8, A['isomini'], 5, N['iso_mini'], ISO_SENS + RAM)
    iso += entree(0x803C, 0x013F, 0x4082, 5, N['iso_maxi'], ISO_MAXI + RAM)
    iso += entree(0x80BE, 0x0140, 0x4047, 5, N['iso_vitesse'], ISO_VITESSE + RAM)
    iso += entree(ICONES_SOMBRE[0], ID['sombre'], A['sombre'], 5, N['sombre'], L['sombre'])
    iso += bytes(16)
    # identical breadcrumb trail in the sub-screens of ISO auto (C11): title ISO auto, subtitle
    sombre = entete(0x0074, ID['sombre'], ATTR_CHOIX, 3, ECRAN_SOMBRE, L['iso'], POS_SOUS, L['sombre'] + 0x20)
    for i, k in enumerate(('s_vitesse', 's_iso', 's_sous')):
        sombre += entree(0xFFFF, ID[k], A['sombre'], 0, N['sombre0'] + i, 0)
    valeurs = bytes(16)                  # reserved slot (former stored values, no longer read since V1)
    zone = pdv + prog + iso + sombre + valeurs
    assert len(zone) == sum((7 * 16, 0x80, 0x80, 0x50, 16))
    za = ZONE[0]
    patchs.append({'offset': hex(za - BASE), 'avant': {'hex': mot(b, za, len(zone)).hex()}, 'apres': {'hex': zone.hex()},
                   'texte': 'new lists (PRISE DE VUE 7 entries, Programme, ISO auto, Si trop sombre) and stored values, '
                            'in place of the lists "Mon menu › Choisir les rubriques" Retouche and Configuration'})
    marche = entete(0x0074, ID['marche'], ATTR_CHOIX, 2, ECRAN_MARCHE, L['iso'], POS_SOUS, L['marche'] + 0x20)
    marche += entree(0xFFFF, 0x0089, A['isoauto'], 0, N['iso_non'], 0)
    marche += entree(0xFFFF, 0x008A, A['isoauto'], 0, N['iso_oui'], 0)
    za = lieu['marche']
    patchs.append({'offset': hex(za - BASE), 'avant': {'hex': mot(b, za, len(marche)).hex()}, 'apres': {'hex': marche.hex()},
                   'texte': 'screen ISO auto › Marche (OFF, ON), in place of the list "Mon menu › Choisir les rubriques" of the Custom settings'})

    # header of PRISE DE VUE: 7 visible rows (positions of the Setup menu); the list and the
    # counters are set by pdv_entree at each display
    patchs.append(remplace(b, PDV_HDR + 0x18, struct.pack('>I', 0x15C4A0 + RAM), struct.pack('>I', POS_7),
                           'PRISE DE VUE: positions for 7 rows'))
    patchs.append(remplace(b, PDV_HDR + 0x1C, struct.pack('>I', PDV_ENTREES_ORIG + RAM), struct.pack('>I', L['pdv']),
                           'PRISE DE VUE: new list of entries'))
    patchs.append(remplace(b, PDV_HDR + 0x08, struct.pack('>HH', 6, 6), struct.pack('>HH', 7, 7),
                           'PRISE DE VUE: 7 entries'))
    # FUN_0014385c recounts PRISE DE VUE at each pass (Complet or Simple menu: 6, constant) and
    # overwrote the 7 of pdv_entree: Réduction du bruit was displayed but inaccessible (seen in
    # the emulator during the critique pass). The loop that follows marks the entries of the list
    # (+0x1C, our 7-entry list from startup).
    for a in (0x143888, 0x143898):
        patchs.append(remplace(b, a, bytes.fromhex('c060'), bytes.fromhex('c070'),
                               f'FUN_0014385c ({a:#x}): LDI:8 #6 → #7, PRISE DE VUE counts 7 entries'))
    # parents: ISO mini, ISO maxi, Vitesse mini return to the new ISO auto
    for hdr, ancien, nom in ((ISO_SENS, PDV_HDR + RAM, 'ISO mini'), (ISO_MAXI, 0x15A910 + RAM, 'ISO maxi'),
                             (ISO_VITESSE, 0x15A910 + RAM, 'Vitesse mini')):
        patchs.append(remplace(b, hdr + 0x14, struct.pack('>I', ancien), struct.pack('>I', L['iso']),
                               f'{nom}: return to the new ISO auto screen'))
    # ISO maxi: 3 choices tight under the subtitle, without an empty row between them (C13); Vitesse mini
    # keeps its own (6 rows from y 71, scrolling list)
    patchs.append(remplace(b, ISO_MAXI + 0x18, struct.pack('>I', 0x15C510 + RAM), struct.pack('>I', POS_SOUS),
                           'ISO maxi: choices tight under the subtitle'))
    # Réduction du bruit: its 2 choices under the title, without an empty row (C13)
    patchs.append(remplace(b, 0x1598C0 + 0x18, struct.pack('>I', 0x15C578 + RAM), struct.pack('>I', POS_HAUT),
                           'Réduction du bruit: positions of Préréglage'))
    # ISO mini (C11, C12, C13): title ISO auto / subtitle ISO mini; list from 200, 4 entries
    patchs.append(remplace(b, ISO_SENS, struct.pack('>HH', 0x01F8, 0xFFFF), struct.pack('>HH', 0x0074, 0x01F8),
                           'ISO mini: title "ISO auto", subtitle "ISO mini"'))
    patchs.append(remplace(b, ISO_SENS + 8, struct.pack('>HH', 6, 6), struct.pack('>HH', 4, 4),
                           'ISO mini: 4 entries (neither Automatique nor HI 1)'))
    patchs.append(remplace(b, ISO_SENS + 0x18, struct.pack('>II', 0x15C520 + RAM, 0x159980 + RAM),
                           struct.pack('>II', POS_SOUS, 0x159990 + RAM),
                           'ISO mini: choices tight under the subtitle, list from entry 200'))

    # recycled screens (70 to 73: "Mon menu › Choisir les rubriques")
    for ecran, entree_f, action in ((ECRAN_PROG, lab['prog_entree'], 0x130EE4),
                                    (ECRAN_ISO, lab['iso_entree'], 0x130EE4),
                                    (ECRAN_SOMBRE, lab['sombre_entree'], 0x130EE4),
                                    (ECRAN_MARCHE, lab['marche_entree'], 0x130EE4)):
        a = TBL_ECRANS + 12 * ecran
        patchs.append(remplace(b, a, mot(b, a, 12), struct.pack('>HHII', 0x9808, 0, entree_f, action),
                               f'screen {ecran}: entry and action functions of the new menu'))
    # screen 14 (PRISE DE VUE): our entry, which calls the original one
    a = TBL_ECRANS + 12 * 14 + 4
    patchs.append(remplace(b, a, struct.pack('>I', 0x143B46), struct.pack('>I', lab['pdv_entree']),
                           'screen 14 (PRISE DE VUE): entry function wrapped'))
    a = TBL_ECRANS + 12 * ECRAN_ISO_SENS + 4
    patchs.append(remplace(b, a, struct.pack('>I', ISO_SENS_ENTREE), struct.pack('>I', lab['isomini_entree']),
                           'screen 32 (ISO mini): entry function wrapped (reduced list)'))
    a = TBL_ECRANS + 12 * ECRAN_CSM + 4
    patchs.append(remplace(b, a, struct.pack('>I', 0x13A254), struct.pack('>I', lab['csm_entree']),
                           'screen 68 (Menus): highlight on the only entry, Complet'))

    # records of the recycled entry numbers: +0 state, +2 message, +4 flags, +8 function
    def rec(n, etat, msg, f, texte):
        a = TBL_N + 12 * n
        return remplace(b, a, mot(b, a, 12), struct.pack('>HHHHI', etat, msg, 1, 0, f), texte)
    patchs.append(rec(N['programme'], 8, 0xFFFF, ENTREE_SOUS_MENU, 'Programme entry → submenu'))
    patchs.append(rec(N['isoauto'], 8, 0xFFFF, ENTREE_SOUS_MENU, 'ISO auto entry → submenu'))
    for i in range(6):
        patchs.append(rec(N['prog0'] + i, 0xA, 0x604A, lab['prog_choix'], f'Programme {i}: store the choice'))
    patchs.append(rec(N['iso_non'], 0xA, 0x604A, lab['iso_choix'], 'ISO auto OFF'))
    patchs.append(rec(N['iso_oui'], 0xA, 0x604A, lab['iso_choix'], 'ISO auto ON'))
    for k in ('marche', 'iso_mini', 'iso_maxi', 'iso_vitesse', 'sombre'):
        patchs.append(rec(N[k], 8, 0xFFFF, ENTREE_SOUS_MENU, f'{k} → submenu'))
    for i in range(3):
        patchs.append(rec(N['sombre0'] + i, 0xA, 0x604A, lab['sombre_choix'], f'Si trop sombre {i}: store the choice'))

    patchs += pictos_valeurs(b)

    # Menus (C5): "Mon menu" and "Simple" removed, the list starts at Complet (1 entry)
    patchs.append(remplace(b, CSM_CONFIG + 8, struct.pack('>HH', 3, 3), struct.pack('>HH', 1, 1),
                           'Menus: a single option, Complet (Simple and Mon menu removed)'))
    patchs.append(remplace(b, CSM_CONFIG + 0x18, struct.pack('>II', 0x15C570 + RAM, 0x15B870 + RAM),
                           struct.pack('>II', POS_HAUT, 0x15B880 + RAM),
                           'Menus: positions of Préréglage, list from Complet'))
    return patchs


# ---------------------------------------------------------------- tabs as a banner (step 5)

# Mockup: the tabs as words in a banner at the top, the rows at full width. Nikon
# draws the column of tabs on the left (x < 0x28 units; 1 unit = 2 points of the
# 640 × 480 screen) and the menu on the right. Step 5 diverts 6 drawing primitives: as long as a screen with
# tabs is displayed, what is drawn between x = 0x28 and 0xF0 units slides 0x20 units to the
# left; what is on the right (values, scroll bar) does not move, a box that overflows
# on the right widens accordingly. The background starts at x = 0, the vertical rule of the column disappears,
# the "?" help moves up to the top right. The title (FUN_00146f44), the column (onglets_dessiner) and
# the active tab (FUN_0014777c) are replaced with the banner: words drawn in advance in DIN
# Condensed Bold, open frame around the chosen tab, base rule; under the banner, the
# title of the sub-screen in capitals (small DIN font drawn letter by letter).
BANDEAU = 0x40C000               # code (free space, after the glyphs of the values, which end at 0x403520)
BANDEAU_DONNEES = 0x40D000       # data: words, frames, small font
FIN_LIBRE = 0x40FFFE             # CRC of the file right after
VARS = 0x83CE75CC                # "values" slot of step 4 (16 bytes at zero in RAM, no longer read since V1)
DIALOGUE, PROF, MUET, SECOURS = VARS + 2, VARS + 3, VARS + 4, VARS + 5
ECRANS_SECOURS = (104, 105, 106)  # CONFIG › Version du firmware (105) › Version/MAJ (106) › mise à jour (update) (104)
MODE_UI = 0x83CED23A             # u16: 5 = menus
ONGLET = 0x83CE3FE8              # byte: 0 VISU, 1 PRISE DE VUE, 2 PERSO, 3 CONFIG, 4 Retouche
ATTR_ECRANS = 0x83CE2130         # 12 bytes per screen: +0 attributes (0x8000 = with tabs, 0x1000 = cursor on the tabs)
NB_ECRANS = 170
STYLE = 0x4C1C2                  # FUN_0004c1c2: style index of the color tables
TRACER = 0x7BD56                 # osd_tracerBloc(x, y, data, bits per row; stack: height, Y, Cb, Cr)
TABLES_TEXTE = 0x83CE3FEC        # pointers of tables D, C, B, A (bits 13-15 of the identifier)
T_FOND, T_TEXTE, T_GRIS, T_TITRE = 0xD8724, 0xD8744, 0xD8748, 0xD8750   # colors per style (halfwords)
L_U, S_U, D_U = 0x28, 0xF0, 0x20  # shift: x from L to S (units) → x − D
AIDE_X, AIDE_Y = 0x122, 2        # box of the "?" help (0x1B × 0x1B units), originally at (6, 0xCF)
BANDEAU_DROITE = 0x120           # the banner stops before the help box
MOTS = [(1, 'PRISE DE VUE'), (0, 'VISU'), (2, 'PERSO'), (3, 'CONFIG')]   # (Nikon tab, word), order of the banner
MOT_X0, MOT_ECART, MOT_Y, MOT_H, MOT_CAP = 24, 32, 8, 28, 24   # points; capitals on rows 2 to 25
CADRE_Y, FILET_Y = 4, 40         # top of the frame, base rule (points)
SOUS_X, SOUS_Y, GL_H, GL_CAP, GL_HAUT = 24, 48, 28, 17, 5      # title of the sub-screen: capitals rows 5 to 21
GLYPHES_SOUS = (' ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789' + "%'()+,-./=?:!&" + 'ÀÂÇÉÈÊÎÔÙÑ×')
ACCENTS_SOUS = {0x07: 'À', 0x19: 'À', 0x1B: 'Â', 0x0D: 'Ç', 0x1F: 'Ç', 0x0F: 'É', 0x21: 'É', 0x20: 'È',
                0x22: 'Ê', 0x26: 'Î', 0x2A: 'Ô', 0x2D: 'Ù', 0x27: 'Ñ', 0x15: '×', 0x12: 'O', 0x0A: 'A'}
# diverted functions: address, entry bytes moved into the trampoline (no jump of the
# firmware targets the inside of these bytes, verified)
CROCHETS = {
    'rect': (0x7D72A, '8f30c02d01409b010280'),          # rectangle_remplir(rect units, color)
    'degrade': (0x7E0A0, '8ff017810f189f88000d87c3'),   # gradient (rect units, colors)
    'cde2': (0x7CDE2, '8e098ff017810f08'),              # text: stack 8 words, x in points at word 2
    'd00e': (0x7D00E, '8e0d8ff017810f08'),              # text: stack 6 words, x in points at word 1
    'icone': (0x7C904, '8e0f8ff017810f08'),             # icone_dessiner: x, y in points in R6, R7; stack 2 words
    'f5e4': (0x7F5E4, '8e038ff017810f07'),              # text of FUN_0013e58c: stack 5 words, x in units at word 1
    'titre': (0x146F44, '8e0c8ff017810f09'),            # title of the menu
    'onglets': (0x146C48, '8ff017810f069f8c83ce3fe806ca'),   # onglets_dessiner
    'onglet_actif': (0x14777C, '8fe017810f019f8c83ce3fe806c9'),   # active tab, R4 = 0 cursor on it, 1 in the list
    'message1': (0x149220, '170817810f018b48'),         # messages ("no card"…): drawn without a shift
    'message2': (0x14947C, '170817810f018b48'),
}


def rendu_ligne(texte, cap, haut, h, largeur=None):
    """Text in DIN Condensed Bold, capitals of `cap` points from row `haut`, 1 bit
    per point (high bit on the left), width rounded to the byte. Returns (advance, bits per row, bytes)."""
    from PIL import Image, ImageDraw, ImageFont
    import icones
    taille = 8
    while True:
        f = ImageFont.truetype(icones.POLICE, taille)
        x0, y0, x1, y1 = f.getbbox('H')
        if y1 - y0 >= cap:
            break
        taille += 1
    avance = f.getlength(texte)
    w = largeur or (int(avance) + 2 + 7) // 8 * 8
    m = 16
    grand = Image.new('L', (w + 2 * m, h + 2 * m), 0)
    ImageDraw.Draw(grand).text((m + 1, m + haut - y0), texte, font=f, fill=255)
    im = grand.crop((m, m, m + w, m + h))
    seuil = lambda v: 255 if v >= 128 else 0  # noqa: E731
    assert grand.point(seuil).histogram()[255] == im.point(seuil).histogram()[255], \
        f'"{texte}" overflows its box'
    px = im.load()
    data = bytearray()
    for y in range(h):
        v = 0
        for x in range(w):
            v = v << 1 | (px[x, y] >= 128)
        data += v.to_bytes(w // 8, 'big')
    return avance, w, bytes(data)


def pair(v):
    v = int(-(-v // 1))
    return v + (v & 1)


def donnees_bandeau():
    """Data at BANDEAU_DONNEES: words (16 bytes each: tab, x, bits per row, height,
    address of the drawing, address of the frame), frames (box of the cursor then 6 strokes, in units),
    tables of the small font (ASCII, accents 0x81 xx, advances), 16 × 28 glyphs, drawings of the words."""
    mots, x = [], MOT_X0
    for onglet, texte in MOTS:
        avance, w, data = rendu_ligne(texte, MOT_CAP, 2, MOT_H)
        la = pair(avance)
        mots.append({'onglet': onglet, 'texte': texte, 'x': x, 'la': la, 'w': w, 'data': data})
        x += la + MOT_ECART
    assert x - MOT_ECART + 12 < 2 * BANDEAU_DROITE, x
    u = lambda p: p // 2  # noqa: E731
    for m in mots:
        xa, la = m['x'], m['la']
        xl, xr = xa - 10, xa + la + 8
        m['cadre'] = [
            (u(xa - 6), u(CADRE_Y + 2), u(la + 12), u(FILET_Y - CADRE_Y - 4)),   # box of the cursor
            (u(xl), u(CADRE_Y), 1, u(FILET_Y + 2 - CADRE_Y)),                  # left stroke
            (u(xl), u(CADRE_Y), 3, 1),                                         # left stub
            (u(xr), u(CADRE_Y), 1, u(FILET_Y + 2 - CADRE_Y)),                  # right stroke
            (u(xr) - 2, u(CADRE_Y), 3, 1),                                     # right stub
            (4, u(FILET_Y), u(xl) - 4, 1),                                     # rule on the left
            (u(xr), u(FILET_Y), BANDEAU_DROITE - u(xr), 1),                    # rule on the right
        ]
    glyphes, avances = [], []
    for c in GLYPHES_SOUS:
        avance, w, data = rendu_ligne(c, GL_CAP, GL_HAUT, GL_H, largeur=16)
        glyphes.append(data)
        avances.append(round(avance) + (2 if c == ' ' else 0))
    asc = bytearray(b'\xff' * 128)
    for c in range(0x20, 0x7F):
        ch = {'`': "'"}.get(chr(c), chr(c).upper())
        if ch in GLYPHES_SOUS:
            asc[c] = GLYPHES_SOUS.index(ch)
    acc = bytearray(b'\xff' * 64)
    for code, ch in ACCENTS_SOUS.items():
        acc[code] = GLYPHES_SOUS.index(ch)

    a = {'tab_mots': BANDEAU_DONNEES}
    a['cadres'] = a['tab_mots'] + 16 * len(mots)
    a['asc'] = a['cadres'] + 7 * 8 * len(mots)
    a['acc'] = a['asc'] + 128
    a['avances'] = a['acc'] + 64
    a['glyphes'] = a['avances'] + (len(avances) + 3) // 4 * 4
    a['dessins'] = a['glyphes'] + GL_H * 2 * len(glyphes)
    blob = bytearray()
    p = a['dessins']
    dessins = bytearray()
    for k, m in enumerate(mots):
        m['adresse'] = p + len(dessins)
        dessins += m['data']
        dessins += b'\x00' * (-len(dessins) % 4)
    for k, m in enumerate(mots):
        blob += struct.pack('>BBHHHII', m['onglet'], 0, m['x'], m['w'], MOT_H, m['adresse'], a['cadres'] + 56 * k)
    for m in mots:
        for r in m['cadre']:
            assert all(0 <= v < 0x200 for v in r) and r[2] > 0 and r[3] > 0, r
            blob += struct.pack('>HHHH', *r)
    blob += asc + acc + bytes(avances) + b'\x00' * (-len(avances) % 4)
    blob += b''.join(glyphes) + dessins
    assert BANDEAU_DONNEES + len(blob) == a['dessins'] + len(dessins)
    return bytes(blob), a, mots


def code_bandeau(a):
    """Code added at BANDEAU: guard, wrappers of the primitives, banner, trampolines."""
    s = Asm(BANDEAU)

    # actif: R0 = 1 if a screen with tabs is displayed (shift), 2 if mute (Nikon column
    # redrawn for its effects only), 0 otherwise; R4-R7 intact
    s.label('actif')
    s.ldi32(VARS, 12)
    s.ldi8(MUET - VARS, 13); s.ldub13(12, 0); s.cmpi(0, 0); s.b('eq', 'ac_1')
    s.ldi8(2, 0); s.ret()
    s.label('ac_1')
    s.ldi8(PROF - VARS, 13); s.ldub13(12, 0); s.cmpi(0, 0); s.b('ne', 'ac_non')       # nested call
    s.ldi8(DIALOGUE - VARS, 13); s.ldub13(12, 0); s.cmpi(0, 0); s.b('ne', 'ac_non')   # message in progress
    s.ldi32(MODE_UI, 12); s.lduh(12, 0); s.cmpi(5, 0); s.b('ne', 'ac_non')
    s.ldi32(ONGLET, 12); s.ldub(12, 0); s.cmpi(3, 0); s.b('hi', 'ac_non')
    s.ldi32(MENU_COURANT, 12); s.ld(12, 1)
    s.ldi32(0x83CE0000, 0); s.mov(1, 2); s.sub(0, 2); s.ldi20(0x20000, 0); s.cmp(0, 2); s.b('nc', 'ac_non')
    s.ldi8(0x12, 13); s.lduh13(1, 0)
    s.ldi8(NB_ECRANS, 2); s.cmp(2, 0); s.b('nc', 'ac_non')
    s.mov(0, 2); s.lsl(1, 2); s.add(0, 2); s.lsl(2, 2)
    s.ldi32(ATTR_ECRANS, 13); s.lduh13(2, 0)
    s.ldi20(0x8000, 2); s.and_(2, 0); s.b('eq', 'ac_non')
    s.ldi8(1, 0); s.ret()
    s.label('ac_non')
    s.ldi8(0, 0); s.ret()

    # etat: R4 = 1 if the cursor is in the list, 0 if it is on the tabs (attribute 0x1000 of the screen)
    s.label('etat')
    s.ldi32(MENU_COURANT, 12); s.ld(12, 1); s.ldi8(0x12, 13); s.lduh13(1, 0)
    s.mov(0, 2); s.lsl(1, 2); s.add(0, 2); s.lsl(2, 2)
    s.ldi32(ATTR_ECRANS, 13); s.lduh13(2, 4)
    s.lsr(12, 4); s.ldi8(1, 0); s.and_(0, 4); s.ret()

    # encre: R0 = entry of palette 0xD87C3 → Y, Cb, Cr in words 1 to 3 of the caller's stack
    s.label('encre')
    s.mov(0, 1); s.lsl(1, 1); s.add(0, 1); s.ldi32(PAL3, 12); s.add(12, 1)
    for k, off in enumerate((4, 8, 12)):
        s.ldub(1, 2); s.ldi8(off, 13); s.st13(2, 15)
        if k < 2:
            s.addi(1, 1)
    s.ret()

    def role(table, ri=0):  # color of the role for the current style (R10 = style × 2)
        s.ldi32(table, 12); s.mov(10, 13); s.lduh13(12, ri)

    def rect_const(r, table):
        for off, v in zip((0, 2, 4, 6), r):
            s.ldi(v, 0); s.ldi8(16 + off, 13); s.sth13(0, 15)
        s.ldi8(16, 0); s.mov(15, 4); s.add(0, 4)
        role(table, 5)
        s.appel('tr_rect')

    # bandeau(R4 = 0 if the cursor is on the tabs, 1 if it is in the list; it is the attribute
    # 0x1000 of the screen, which FUN_00131f8a clears when changing tab). Stack: 0-15 arguments of osd_tracerBloc,
    # 16-23 rectangle, 24 state, 28 glyph or counter
    s.label('bandeau')
    s.push_rp(); s.push(8); s.push(9); s.push(10); s.push(11)
    s.addsp(-40)
    s.ldi8(24, 13); s.st13(4, 15)
    s.appel(STYLE); s.lsl(1, 4); s.mov(4, 10)
    s.ldi32(ONGLET, 12); s.ldub(12, 9)
    u_bas = (FILET_Y + 4) // 2                  # banner: y 0 to 43 points; title of the sub-screen: 44 to 75
    rect_const((0, 0, BANDEAU_DROITE, u_bas), T_FOND)
    s.ldi32(a['tab_mots'], 8)
    s.label('bm_mot')
    s.ldub(8, 0); s.cmp(9, 0); s.b('ne', 'bm_inactif')
    s.ldi8(24, 13); s.ld13(15, 0); s.cmpi(0, 0); s.b('ne', 'bm_normal')
    s.ldi8(12, 13); s.ld13(8, 4); role(T_TITRE, 5); s.appel('tr_rect')     # cursor on the tabs: solid box
    role(T_FOND); s.b('ra', 'bm_dessin')
    s.label('bm_normal')
    role(T_TEXTE); s.b('ra', 'bm_dessin')
    s.label('bm_inactif')
    role(T_GRIS)
    s.label('bm_dessin')
    s.appel('encre')
    s.ldi8(6, 13); s.lduh13(8, 0); s.st(0, 15)
    s.ldi8(2, 13); s.lduh13(8, 4)
    s.ldi8(MOT_Y, 5)
    s.ldi8(8, 13); s.ld13(8, 6)
    s.ldi8(4, 13); s.lduh13(8, 7)
    s.appel(TRACER)
    s.ldub(8, 0); s.cmp(9, 0); s.b('ne', 'bm_suivant')
    s.ldi8(12, 13); s.ld13(8, 11); s.addi(8, 11)                            # frame: 6 strokes
    s.ldi8(6, 0); s.ldi8(28, 13); s.st13(0, 15)
    s.label('bm_cadre')
    s.mov(11, 4); role(T_TITRE, 5); s.appel('tr_rect')
    s.addi(8, 11)
    s.ldi8(28, 13); s.ld13(15, 0); s.add2(-1, 0); s.st13(0, 15); s.b('ne', 'bm_cadre')
    s.label('bm_suivant')
    s.addi(15, 8); s.addi(1, 8)
    s.ldi32(a['tab_mots'] + 16 * len(MOTS), 0); s.cmp(0, 8); s.b('ne', 'bm_mot')
    # title of the sub-screen (menu whose parent, +0x14, is not zero)
    rect_const((0, u_bas, BANDEAU_DROITE, 38 - u_bas), T_FOND)     # up to 75: the 1st row starts at 76 (0x26 units)
    s.ldi32(MENU_COURANT, 12); s.ld(12, 0)
    s.ldi8(0x14, 13); s.ld13(0, 1); s.cmpi(0, 1); s.b('eq', 'bm_fin')
    s.lduh(0, 1); s.ldi20(0xFFFF, 2); s.cmp(2, 1); s.b('eq', 'bm_fin')
    s.mov(1, 2); s.lsr(13, 2); s.lsl(2, 2); s.ldi32(TABLES_TEXTE, 12); s.add(12, 2); s.ld(2, 2)
    s.ldi20(0x1FFF, 3); s.and_(3, 1); s.lsl(2, 1); s.add(1, 2)
    s.ld(2, 8); s.addi(4, 2); s.ld(2, 9)                                    # R8 start, R9 end of the string
    s.ldi8(SOUS_X, 11)
    s.label('bs_car')
    s.cmp(9, 8); s.b('nc', 'bm_fin')
    s.ldub(8, 0); s.addi(1, 8)
    s.cmpi(0xF, 0); s.b('ne', 'bs_1')
    s.addi(1, 8); s.b('ra', 'bs_car')                                      # 0x0F n: choice of font
    s.label('bs_1')
    s.cmpi(0xA, 0); s.b('ne', 'bs_2')
    s.ldi8(0x20, 0); s.b('ra', 'bs_ascii')                                 # line break: space
    s.label('bs_2')
    s.ldi8(0x81, 1); s.cmp(1, 0); s.b('ne', 'bs_3')
    s.ldub(8, 0); s.addi(1, 8); s.ldi8(0x3F, 1); s.and_(1, 0)               # accent 0x81 xx
    s.ldi32(a['acc'], 12); s.mov(0, 13); s.ldub13(12, 0); s.b('ra', 'bs_glyphe')
    s.label('bs_3')
    s.ldi8(0x80, 1); s.cmp(1, 0); s.b('c', 'bs_ascii')
    s.addi(1, 8); s.b('ra', 'bs_car')                                      # other sheet (2 bytes): skipped
    s.label('bs_ascii')
    s.ldi32(a['asc'], 12); s.mov(0, 13); s.ldub13(12, 0)
    s.label('bs_glyphe')
    s.ldi8(0xFF, 1); s.cmp(1, 0); s.b('eq', 'bs_car')
    s.ldi8(28, 13); s.st13(0, 15)
    role(T_GRIS); s.appel('encre')
    s.ldi8(GL_H, 0); s.st(0, 15)
    s.ldi8(28, 13); s.ld13(15, 0)
    s.mov(0, 6); s.lsl(6, 6); s.mov(0, 1); s.lsl(3, 1); s.sub(1, 6)          # 56 bytes per glyph
    s.ldi32(a['glyphes'], 12); s.add(12, 6)
    s.mov(11, 4); s.ldi8(SOUS_Y, 5); s.ldi8(16, 7)
    s.appel(TRACER)
    s.ldi8(28, 13); s.ld13(15, 0); s.ldi32(a['avances'], 12); s.mov(0, 13); s.ldub13(12, 0); s.add(0, 11)
    s.ldi20(2 * BANDEAU_DROITE - 16, 0); s.cmp(0, 11); s.b('lt', 'bs_car')
    s.label('bm_fin')
    s.addsp(40); s.pop(11); s.pop(10); s.pop(9); s.pop(8); s.pop_rp(); s.ret()

    def sas(nom):
        """Rescue route (firmware update, screens 104 to 106): the original function as
        it is, before everything else. Only R0, R1, R12, R13 and the flags are used (free at the entry
        of a function), nothing is written on the stack; only the SECOURS lock (a byte of ours) changes. The
        lock, set on these screens, holds until the return to the top-level screen of a tab (parent zero):
        everything drawn in the meantime also goes through as it is."""
        s.ldi32(MENU_COURANT, 12); s.ld(12, 1)
        s.ldi32(0x83CE0000, 0); s.mov(1, 13); s.sub(0, 13); s.ldi20(0x20000, 0); s.cmp(0, 13)
        s.ldi32(SECOURS, 12)
        s.b('nc', nom + '_hors')                                          # not a menu
        s.ldi8(0x12, 13); s.lduh13(1, 0)                                  # screen number
        s.ldi8(ECRANS_SECOURS[0], 13); s.cmp(13, 0); s.b('c', nom + '_menu')
        s.ldi8(ECRANS_SECOURS[-1], 13); s.cmp(13, 0); s.b('hi', nom + '_menu')
        s.ldi8(1, 13); s.stb(13, 12); s.b('ra', nom + '_direct')           # rescue screen: lock set
        s.label(nom + '_menu')
        s.ldub(12, 13); s.cmpi(0, 13); s.b('eq', nom + '_normal')
        s.ldi8(0x14, 13); s.ld13(1, 13); s.cmpi(0, 13); s.b('ne', nom + '_direct')   # lock, sub-screen
        s.ldi8(0, 13); s.stb(13, 12); s.b('ra', nom + '_normal')           # top-level screen: lock released
        s.label(nom + '_hors')
        s.ldub(12, 13); s.cmpi(0, 13); s.b('eq', nom + '_normal')
        s.label(nom + '_direct')
        s.ldi32('tr_' + nom, 12); s.jmp_r(12)
        s.label(nom + '_normal')

    # wrappers of the primitives: rescue route → trampoline; nothing to do → trampoline; mute → return;
    # otherwise copy of the stack arguments, shift, call of the trampoline (PROF = 1: nested calls
    # go through as they are)
    def enveloppe(nom, k, carte, extra=0):
        s.label('env_' + nom)
        sas(nom)
        s.push_rp()
        s.appel('actif')
        s.cmpi(1, 0); s.b('eq', nom + '_carte')
        s.cmpi(2, 0); s.b('eq', nom + '_muet')
        s.pop_rp(); s.ldi32('tr_' + nom, 12); s.jmp_r(12)
        s.label(nom + '_muet')
        s.pop_rp(); s.ret()
        s.label(nom + '_carte')
        F = 4 * k + extra
        if F:
            s.addsp(-F)
        for i in range(k):
            s.ldi8(F + 4 + 4 * i, 13); s.ld13(15, 0); s.ldi8(4 * i, 13); s.st13(0, 15)
        carte(nom)
        s.ldi32(PROF, 12); s.ldi8(1, 0); s.stb(0, 12)
        s.appel('tr_' + nom)
        s.ldi32(PROF, 12); s.ldi8(0, 0); s.stb(0, 12)
        s.label(nom + '_retour')
        if F:
            s.addsp(F)
        s.pop_rp(); s.ret()

    def decaler(r, fin, bas, haut, d):  # register r: x in [bas, haut) → x − d
        s.ldi(bas, 2); s.cmp(2, r); s.b('lt', fin)
        s.ldi(haut, 2); s.cmp(2, r); s.b('ge', fin)
        s.ldi(d, 2); s.sub(2, r)
        s.label(fin)

    def mot_pile(i, bas, haut, d):
        def carte(nom):
            s.ldi8(4 * i, 13); s.ld13(15, 1)
            decaler(1, nom + '_d', bas, haut, d)
            s.ldi8(4 * i, 13); s.st13(1, 15)
        return carte

    def carte_rect(special):
        def carte(nom):
            for off in (0, 2, 4, 6):                  # copy of the rectangle (the caller's stays intact)
                s.ldi8(off, 13); s.lduh13(4, 0); s.sth13(0, 15)
            s.mov(15, 4)
            s.ldi8(0, 13); s.lduh13(4, 0); s.extsh(0)
            s.ldi8(4, 13); s.lduh13(4, 1); s.extsh(1)
            if special:
                s.ldi8(0x26, 2); s.cmp(2, 0); s.b('ne', nom + '_s1')     # vertical rule (0x26, 0, 2, 0xF0)
                s.ldi8(6, 13); s.lduh13(4, 3); s.ldi8(0xF0, 2); s.cmp(2, 3); s.b('eq', nom + '_retour')
                s.label(nom + '_s1')
                s.cmpi(6, 0); s.b('ne', nom + '_s2')                     # help box (6, 0xCF)
                s.ldi8(2, 13); s.lduh13(4, 3); s.ldi8(0xCF, 2); s.cmp(2, 3); s.b('ne', nom + '_s2')
                s.ldi(AIDE_X, 0); s.ldi8(0, 13); s.sth13(0, 4)
                s.ldi(AIDE_Y, 0); s.ldi8(2, 13); s.sth13(0, 4)
                s.b('ra', nom + '_fini')
                s.label(nom + '_s2')
            s.ldi8(L_U, 2); s.cmp(2, 0); s.b('ne', nom + '_g1')          # x = 0x28: background, starts from 0
            s.add(2, 1); s.ldi8(0, 0); s.b('ra', nom + '_ecrit')
            s.label(nom + '_g1')
            s.b('lt', nom + '_fini')
            s.ldi8(S_U, 2); s.cmp(2, 0); s.b('ge', nom + '_fini')
            s.mov(0, 3); s.add(1, 3); s.ldi8(S_U, 2); s.cmp(2, 3); s.b('le', nom + '_g2')
            s.ldi8(D_U, 2); s.add(2, 1)                                  # overflows on the right: fixed right edge
            s.label(nom + '_g2')
            s.ldi8(D_U, 2); s.sub(2, 0)
            s.label(nom + '_ecrit')
            s.ldi8(0, 13); s.sth13(0, 4); s.ldi8(4, 13); s.sth13(1, 4)
            s.label(nom + '_fini')
        return carte

    def carte_icone(nom):
        s.cmpi(12, 6); s.b('ne', 'ic_g')                                   # "?" help (12, 414) points
        s.ldi(414, 2); s.cmp(2, 7); s.b('ne', 'ic_g')
        s.ldi(2 * AIDE_X, 6); s.ldi(2 * AIDE_Y, 7); s.b('ra', 'ic_fin')
        s.label('ic_g')
        decaler(6, 'ic_fin', 2 * L_U, 2 * S_U, 2 * D_U)

    enveloppe('rect', 0, carte_rect(True), extra=8)
    enveloppe('degrade', 0, carte_rect(False), extra=8)
    enveloppe('cde2', 8, mot_pile(2, 2 * L_U, 2 * S_U, 2 * D_U))
    enveloppe('d00e', 6, mot_pile(1, 2 * L_U, 2 * S_U, 2 * D_U))
    enveloppe('icone', 2, carte_icone)
    enveloppe('f5e4', 5, mot_pile(1, L_U, S_U, D_U))

    for nom, apres in (('titre', ['etat']), ('onglets', ['muet', 'etat']), ('onglet_actif', [])):
        s.label('env_' + nom)
        sas(nom)
        s.push_rp(); s.appel('actif'); s.cmpi(1, 0); s.b('eq', nom + '_b')
        s.pop_rp(); s.ldi32('tr_' + nom, 12); s.jmp_r(12)
        s.label(nom + '_b')
        if 'muet' in apres:  # Nikon column redrawn without tracing anything (its state computations remain)
            s.ldi32(MUET, 12); s.ldi8(1, 0); s.stb(0, 12)
            s.appel('tr_' + nom)
            s.ldi32(MUET, 12); s.ldi8(0, 0); s.stb(0, 12)
        if 'etat' in apres:
            s.appel('etat')
        s.appel('bandeau')
        s.pop_rp(); s.ret()

    for nom in ('message1', 'message2'):
        s.label('env_' + nom)
        sas(nom)
        s.push_rp()
        s.ldi32(DIALOGUE, 12); s.ldub(12, 0); s.push(0)
        s.ldi8(1, 0); s.stb(0, 12)
        s.appel('tr_' + nom)
        s.pop(1); s.ldi32(DIALOGUE, 12); s.stb(1, 12)
        s.pop_rp(); s.ret()

    for nom, (adr, dep) in CROCHETS.items():
        s.label('tr_' + nom)
        s.brut(bytes.fromhex(dep))
        s.ldi32(adr + len(dep) // 2, 12); s.jmp_r(12)
    return s


# ▲▼ navigation on the tabs in the order of the banner (PRISE DE VUE, VISU, PERSO, CONFIG):
# 5 constants of FUN_00131f8a (the 2 of step 3, 0x13208E and 0x13218A, remain)
NAV_BANDEAU = [
    (0x132084, VISU, PDV, '▲: test "on VISU" → "on PRISE DE VUE" (goes to CONFIG, constant of step 3)'),
    (0x13209E, PDV, VISU, '▲: test "on PRISE DE VUE" → "on VISU" (goes to PRISE DE VUE)'),
    (0x132132, VISU, CONFIG, '▼: test "on VISU" → "on CONFIG" (goes to PRISE DE VUE)'),
    (0x13214C, PDV, VISU, '▼: test "on PRISE DE VUE" → "on VISU" (goes to PERSO)'),
    (0x132180, CONFIG, PDV, '▼: test "on CONFIG" → "on PRISE DE VUE" (goes to VISU, constant of step 3)'),
]


def etape_bandeau(b):
    blob, a, mots = donnees_bandeau()
    s = code_bandeau(a)
    code = s.octets()
    assert BANDEAU + len(code) <= BANDEAU_DONNEES, hex(BANDEAU + len(code))
    assert BANDEAU_DONNEES + len(blob) <= FIN_LIBRE, hex(BANDEAU_DONNEES + len(blob))
    patchs = []
    for adr, octets, texte in ((BANDEAU, code, 'code of the banner: guard, wrappers of the primitives, banner, trampolines'),
                               (BANDEAU_DONNEES, blob, 'data of the banner: words PRISE DE VUE, VISU, PERSO, CONFIG '
                                                       '(DIN Condensed Bold), frames, small font of the sub-screen titles')):
        o = adr - BASE
        assert b[o:o + len(octets)] == b'\xff' * len(octets), hex(adr)
        patchs.append({'offset': hex(o), 'avant': {'hex': b[o:o + len(octets)].hex()}, 'apres': {'hex': octets.hex()},
                       'texte': texte})
    for nom, (adr, dep) in CROCHETS.items():
        n = len(dep) // 2
        saut = struct.pack('>HIH', 0x9F8C, s.labels['env_' + nom], 0x970C) + b'\x9f\xa0' * ((n - 8) // 2)
        patchs.append(remplace(b, adr, bytes.fromhex(dep), saut, f'entry of {adr:#x} ({nom}) → wrapper of the banner'))
    for adr, avant, apres, texte in NAV_BANDEAU:
        patchs.append(remplace(b, adr, struct.pack('>I', avant), struct.pack('>I', apres), 'FUN_00131f8a, ' + texte))
    return patchs


# ---------------------------------------------------------------- Graphic style forced (step 6)

# First flash (October 2026): the camera was set to Info display format Classic, which chooses color
# set 0 of the menus and the Classic info screen; the Pip-Boy had recolored only set 1 (Graphic),
# that of the emulator. Investigation: recherche/ecran-reel-composition.md. Both are forced to Graphic.
STYLE_COURANT = 0x4C1CE      # slot of the BEQ:D of style_courant (0x4C1C2): LDI:8 #0,R4
INFOS_STYLE = 0x9B874        # FUN_0009b7ae: BLE (style ≤ 2 kept) then LDI:8 #0,R0; STB R0,@R9 (0x83CEE4BF)
FOND_JPEG = 0xDFBB2          # background of the Graphic info screen: 640 × 480 JPEG, 0x2602 bytes (FUN_000a6d70)
FOND_LONGUEUR = 0x2602


def jpeg_segments(j):
    """Header segments (marker included) up to the SOS, and the compressed data that follow."""
    i, segs = 2, []
    while True:
        m, n = j[i + 1], int.from_bytes(j[i + 2:i + 4], 'big')
        segs.append(j[i:i + 2 + n])
        if m == 0xDA:
            return segs, j[i + 2 + n:]
        i += 2 + n


def tables_huffman(segs):
    out = []
    for s in segs:
        if s[1] == 0xC4:
            k = 4
            while k < len(s):
                n = sum(s[k + 1:k + 17])
                out.append(s[k:k + 17 + n])
                k += 17 + n
    return out


def fond_noir(orig):
    """Black JPEG (Y 16, Cb Cr 128: the black of the palette) with the headers of the original, byte for byte:
    same DQT, SOF0 (4:2:2), DHT, SOS; only the compressed data change. Padded with zeros
    after EOI up to 0x2602 bytes, the length the code passes to the decoder (unchanged)."""
    import io
    from PIL import Image
    j = mot(orig, FOND_JPEG, FOND_LONGUEUR)
    segs, _ = jpeg_segments(j)
    q = Image.open(io.BytesIO(j)).quantization
    bio = io.BytesIO()
    Image.new('YCbCr', (640, 480), tuple(ycc(*NOIR))).save(bio, 'JPEG', qtables=q, subsampling=1,
                                                          optimize=False, progressive=False)
    segs_p, scan = jpeg_segments(bio.getvalue())
    sof = [s for s in segs if s[1] == 0xC0]
    assert sof == [s for s in segs_p if s[1] == 0xC0] and segs[-1] == segs_p[-1], 'SOF or SOS different'
    assert tables_huffman(segs) == tables_huffman(segs_p), 'Huffman tables different'
    neuf = j[:2] + b''.join(segs) + scan   # SOI + original headers + data
    assert neuf.endswith(b'\xff\xd9') and len(neuf) <= FOND_LONGUEUR
    return neuf + bytes(FOND_LONGUEUR - len(neuf)), len(neuf)


def etape_style(orig):
    neuf, n = fond_noir(orig)
    return [
        remplace(orig, STYLE_COURANT, bytes.fromhex('c004'), bytes.fromhex('c014'),
                 'style_courant (0x4C1C2) always returns 1: menus in the Graphic color set, that of the '
                 'Pip-Boy, whatever CONFIG › Style écran infos (Info display format) says (delay slot: LDI:8 #0 → #1, '
                 'still an LDI:8)'),
        remplace(orig, INFOS_STYLE, bytes.fromhex('ec02c000'), bytes.fromhex('9fa0c010'),
                 'info screen (FUN_0009b7ae): style 0x83CEE4BF always 1, Graphic (BLE → NOP, '
                 'LDI:8 #0 → #1; no delay slot)'),
        remplace(orig, FOND_JPEG, mot(orig, FOND_JPEG, FOND_LONGUEUR), neuf,
                 f'background of the Graphic info screen: light gray JPEG by Nikon → black ({n} bytes, headers '
                 f'identical to the original, zeros after EOI)'),
    ]


# ---------------------------------------------------------------- navigation of the banner (step 7)

# Feedback from Thomas after the flash (October 2026): with tabs laid out horizontally, ▲▼ to
# change tab and ◀ to go back to them cannot be guessed. The dispatcher of the top-level screens (menu_action_131636)
# calls FUN_00131f8a at the level of the tabs (CALL at 0x131F60) and FUN_00132286 at the level of the list
# (CALL at 0x131F76, return 0x131F78), according to bit 0x1000 of 0x83CE2130 + 12 × (menu + 0x12).
# Codes of the buttons noted in the emulator: ▼ 0x1000, ▲ 0x2000, ◀ 0x4000, ▶ 0x8000, OK 0x20000000.
# Current menu + 0xC: visible row (halfword), + 0xE: scrolling (seen in CONFIG: 5 and 3 after 8 ▼);
# the top-level menus are aligned on 4 bytes, the word + 0xC is zero only on the true first row.
NAV = 0x40F000                   # free space (originally 0xFF), after the data of the banner (end 0x40E447)
ONGLETS_TOUCHE = 0x131F8A        # tabs level; only caller: menu_action_131636
LISTE_TOUCHE = 0x132286          # list level (menu_ok); also called by the sub-screens
LISTE_RETOUR_TETE = 0x131F78     # return address when the call comes from a top-level list
NAV_CROCHETS = {                 # diverted entry: 8 original bytes moved (none relative to the PC)
    'onglets': (ONGLETS_TOUCHE, '8ff017810f028b5b'),   # STM1 ; ST RP,@-R15 ; ENTER #8 ; MOV R5,R11
    'liste': (LISTE_TOUCHE, '17058ff017810f02'),       # ST R5,@-R15 ; STM1 ; ST RP,@-R15 ; ENTER #8
}
# tabs level: ◀ ▶ change tab in the order of the banner, ▼ goes into the list, ▲ does nothing
NAV_ONGLETS = [(0x4000, 0x2000), (0x8000, 0x1000), (0x1000, 0x8000), (0x2000, 0x4000)]


def code_navigation():
    s = Asm(NAV)
    # tabs: R4 = button; R12, R13 free at the entry (ABI)
    s.label('env_onglets')
    for k, (avant, apres) in enumerate(NAV_ONGLETS):
        s.ldi(avant, 12)
        s.cmp(12, 4)
        s.b('eq', f'on_{k}')
    s.b('ra', 'tr_onglets')
    for k, (avant, apres) in enumerate(NAV_ONGLETS):
        s.label(f'on_{k}')
        s.ldi(apres, 4)
        s.b('ra', 'tr_onglets')
    s.label('tr_onglets')
    s.brut(bytes.fromhex(NAV_CROCHETS['onglets'][1]))
    s.ldi32(ONGLETS_TOUCHE + 8, 12)
    s.jmp_r(12)
    # top-level list: ▲ on the first row goes back up to the banner (like ◀) instead of going to the bottom
    s.align()
    s.label('env_liste')
    s.brut(b'\xb7\x1c')                      # MOV RP,R12
    s.ldi32(LISTE_RETOUR_TETE, 13)
    s.cmp(13, 12)
    s.b('ne', 'tr_liste')                    # sub-screen: nothing changes
    s.ldi(0x2000, 12)
    s.cmp(12, 4)
    s.b('ne', 'tr_liste')
    s.ldi32(MENU_COURANT, 12)
    s.ld(12, 12)                             # R12 = current menu
    s.ldi8(0x0C, 13)
    s.ld13(12, 12)                           # R12 = visible row (menu + 0xC) and scrolling (+0xE)
    s.cmpi(0, 12)                            # both at 0: true first row
    s.b('ne', 'tr_liste')
    s.ldi(0x4000, 4)                         # ◀: back to the tabs (Nikon's code)
    s.label('tr_liste')
    s.brut(bytes.fromhex(NAV_CROCHETS['liste'][1]))
    s.ldi32(LISTE_TOUCHE + 8, 12)
    s.jmp_r(12)
    return s


def etape_navigation(orig):
    s = code_navigation()
    code = s.octets()
    assert NAV + len(code) <= FIN_LIBRE
    assert all(c == 0xFF for c in mot(orig, NAV, len(code)))
    patchs = [remplace(orig, NAV, mot(orig, NAV, len(code)), code,
                       'navigation of the banner: buttons remapped at the level of the tabs, ▲ at the top of a top-level '
                       'list goes to the banner (code in the free space)')]
    for nom, (adr, dep) in NAV_CROCHETS.items():
        assert mot(orig, adr, 8).hex() == dep, nom
        patchs.append(remplace(orig, adr, bytes.fromhex(dep),
                               struct.pack('>HIH', 0x9F8C, s.labels['env_' + nom], 0x970C),
                               f'{adr:#x}: entry diverted to env_{nom} (LDI:32 #…,R12 ; JMP @R12)'))
    return patchs


# ---------------------------------------------------------------- digits of the info screen (step 8)

# Photo of the camera (October 2026): shutter speed, aperture and counter unreadable. Nikon draws each digit
# in two passes (FUN_0009f2d0, FUN_0009fd66, FUN_000a06f0…): the ghost "8" (fill 0xBB, or 0x91
# for the counter, outline through the structure passed as the last parameter), then the value, filled with 0
# (black) in P and in other modes (0x94 elsewhere), outlined in 0x01. Dark on Nikon's light gray JPEG
# background; on our black background, solid green 8s and black holes. Entry 0 is the black of the whole screen,
# 0x93 (outline of the ghosts) the background of the help texts: the remapping is done at the entry of the two
# digit drawing functions, called only by the info screen (0x9E910-0xA7294):
#   fill 0 → CHIFFRE_ALLUME (0x94, turned green in step 1);
#   fill 0xBB or 0x91 (ghost, turned very dark green in step 1) → without outline.
CHIFFRES = 0x40F100              # free space, after the code of step 7
CHAINE_CHIFFRES = 0x7B59E        # (R4-R7, stack: +0x10 color, +0x18 structure of the outline)
GLYPHE_INFOS = 0x7B9C8           # (R4-R7, stack: +0x0C color, +0x14 structure of the outline)
CHIFFRE_ALLUME = 0x94
FANTOMES = (0xBB, 0x91)
CHIFFRES_CROCHETS = {
    'chaine': (CHAINE_CHIFFRES, '8e0e8ff017810f0c', 0x10, 0x18),   # STM0 (R4-R6) ; STM1 ; ST RP ; ENTER #0x30
    'glyphe': (GLYPHE_INFOS, '8e0c8ff017810f0b', 0x0C, 0x14),      # STM0 (R4, R5) ; STM1 ; ST RP ; ENTER #0x2C
}


def code_chiffres():
    s = Asm(CHIFFRES)
    for nom, (adr, dep, couleur, contour) in CHIFFRES_CROCHETS.items():
        s.align()
        s.label('env_' + nom)                # R12, R13 free at the entry (ABI); R15 = 5th parameter
        s.ldi8(couleur, 13)
        s.ld13(15, 12)                       # R12 = fill color
        s.cmpi(0, 12)
        s.b('ne', f'{nom}_fantome')
        s.ldi(CHIFFRE_ALLUME, 12)            # Nikon's black → green of the values
        s.st13(12, 15)
        s.b('ra', 'tr_' + nom)
        s.label(f'{nom}_fantome')
        for k, f in enumerate(FANTOMES):
            s.ldi(f, 13)
            s.cmp(13, 12)
            s.b('eq', f'{nom}_sans_contour')
        s.b('ra', 'tr_' + nom)
        s.label(f'{nom}_sans_contour')
        s.ldi32('contour_nul', 12)
        s.ldi8(contour, 13)
        s.st13(12, 15)                       # structure of the outline: scale 0, no offset traced
        s.label('tr_' + nom)
        s.brut(bytes.fromhex(dep))
        s.ldi32(adr + 8, 12)
        s.jmp_r(12)
    s.align()
    s.label('contour_nul')                   # {type, ?, scale (halfword), color (halfword)}: all at 0
    s.brut(bytes(8))
    return s


def etape_chiffres(orig):
    s = code_chiffres()
    code = s.octets()
    assert NAV + len(code_navigation().octets()) <= CHIFFRES and CHIFFRES + len(code) <= FIN_LIBRE
    assert all(c == 0xFF for c in mot(orig, CHIFFRES, len(code)))
    patchs = [remplace(orig, CHIFFRES, mot(orig, CHIFFRES, len(code)), code,
                       'digits of the info screen: value filled with black → 0x94 (green), ghosts 0xBB / 0x91 '
                       'without outline (code in the free space)')]
    for nom, (adr, dep, _, _) in CHIFFRES_CROCHETS.items():
        assert mot(orig, adr, 8).hex() == dep, nom
        patchs.append(remplace(orig, adr, bytes.fromhex(dep),
                               struct.pack('>HIH', 0x9F8C, s.labels['env_' + nom], 0x970C),
                               f'{adr:#x}: entry diverted to env_{nom} (LDI:32 #…,R12 ; JMP @R12)'))
    return patchs


# ---------------------------------------------------------------- Programme sent to the A processor (step 9)

# The Programme (0x83CED24E, 0 Standard … 5 Piqué max) did not act on the exposure, which is computed by the A.
# With the patch of the A (outils/programmes_a.py, patchs/a-programmes.json), the A reads the Programme in the
# low nibble of the Auto ISO byte of block 0x05 (B 0x83CE974F, A 0x3D25B): values 9 to 13 = 8 + Programme,
# bit 7 = Auto ISO active. The Auto ISO setting of the menu is never touched: only the COPY sent changes.
#   - liaisonA_preparer (0xA9516) copies the block to be sent to 0x83CEE85A; the checksum is computed
#     byte by byte on emission (0xAA9F4-0xAAA02): the copy is retouched right after, for command 5;
#   - the A sends the block back as an echo (command 0x06, 0x83CE975B), which the B compares with its own (end 0xA9BF4,
#     and FUN_00132c3e, which sends again as long as they differ, 500 ticks at most): the B's byte is put back in the
#     echo when it carries our retouch;
#   - the choice of a Programme (prog_choix, step 4) sends command 5 (liaisonA_envoyerCommande, queued),
#     since the B's block itself has not changed;
#   - the Programme leaves only in P (low nibble of 0x83CE974D = 0): in S, A, M and in scene modes, the A receives the
#     user's byte, as it is. Turning the dial changes this nibble and sends command 5 (FUN_0004c2b0 →
#     FUN_001342a0 → FUN_00138546, verified in the emulator): the A follows the mode at each click.
# Without the patch of the A, a Nikon A would read 9 to 13 outside its table of minimum shutter speeds: do not flash this
# step without the matching A (or choose Standard before going back to the original A).
LIAISON_CODE = 0x40F200          # free space, after step 8
PREPARER = 0xA9516               # liaisonA_preparer
FIN_06 = 0xA9BF4                 # end function of command 0x06 (echo of block 0x05)
ENVOYER_CMD = 0xA9A50            # liaisonA_envoyerCommande(n)
CMD_EN_COURS = 0x83CEE960        # command prepared by liaisonA_preparer
COPIE_ENVOI = 0x83CEE85A         # data copied for sending
ECHO_05 = 0x83CE975B             # buffer of command 0x06 (echo of 0x05)
PROG_MAX_A = 5
MODE_P = 0                       # 0x83CE974D & 0xF: mode of the dial (0 P, 1 S, 2 A, 3 M, then scene modes)
LIAISON_CROCHETS = {             # diverted entry: original bytes moved (none relative to the PC)
    'preparer': (PREPARER, '8f709f8583cee960'),          # STM1 (R9-R11) ; LDI:32 #0x83CEE960,R5
    'fin06': (FIN_06, '8fe017819f8483ce975b'),           # STM1; ST RP,@-R15; LDI:32 #0x83CE975B,R4 (10 bytes)
}


def code_liaison(prog_choix, reinit):
    s = Asm(LIAISON_CODE)

    def surcharge(dest, tmp):
        """dest ← modified Auto ISO byte: bit 7, the user's maximum ISO, low nibble = 8 + Programme.
        Input: R1 = 8 + Programme, R0 = the user's byte."""
        s.mov(0, dest)
        s.ldi8(0x70, tmp)
        s.and_(tmp, dest)
        s.ldi8(0x80, tmp)
        s.or_(tmp, dest)
        s.or_(1, dest)

    def programme(saut):
        """R1 = 8 + Programme; jumps to `saut` if Standard or out of bounds."""
        s.ldi32(PROG_OCTET, 12)
        s.ldub(12, 1)
        s.cmpi(0, 1)
        s.b('eq', saut)
        s.cmpi(PROG_MAX_A + 1, 1)
        s.b('ge', saut)
        s.addi(8, 1)

    # --- liaisonA_preparer: complete call, then retouch of the copy of command 5; R4 (result) kept
    s.label('env_preparer')
    s.push_rp()
    s.appel('tr_preparer')
    s.ldi32(CMD_EN_COURS, 12)
    s.ldub(12, 0)
    s.cmpi(5, 0)
    s.b('ne', 'preparer_fin')
    programme('preparer_fin')
    s.ldi32(COPIE_ENVOI, 12)             # mode of the dial (low nibble of the 1st byte): Programme in P only
    s.ldub(12, 0)
    s.ldi8(0x0F, 13)
    s.and_(13, 0)
    s.cmpi(MODE_P, 0)
    s.b('ne', 'preparer_fin')
    s.ldi32(COPIE_ENVOI + 2, 12)
    s.ldub(12, 0)
    surcharge(2, 13)
    s.stb(2, 12)
    s.label('preparer_fin')
    s.pop_rp()
    s.ret()
    s.label('tr_preparer')
    s.brut(bytes.fromhex(LIAISON_CROCHETS['preparer'][1]))
    s.ldi32(PREPARER + 8, 12)
    s.jmp_r(12)

    # --- end of 0x06: the original function copies the A's echo into the B's block (the A is the reference);
    # a low nibble of 8 or more exists only through our retouch (the B sets only 0 to 7): the echo then takes back
    # the B's byte, which remains that of the menu, whether the Programme is active or not (A and B out of step).
    # At startup, the B reads back its block in flash (0x83CED254 → 0x83CE974D, FUN_0004044c) then sends 5: an echo
    # that arrived before this read-back is overwritten by it (scenario programme-a-demarrage)
    s.align()
    s.label('env_fin06')
    s.ldi32(ECHO_05 + 2, 12)
    s.ldub(12, 1)
    s.ldi8(0x0F, 13)
    s.and_(13, 1)
    s.cmpi(8, 1)
    s.b('lt', 'tr_fin06')
    s.ldi32(ISO_OCTET, 13)
    s.ldub(13, 0)
    s.stb(0, 12)
    s.label('tr_fin06')
    s.brut(bytes.fromhex(LIAISON_CROCHETS['fin06'][1]))
    s.ldi32(FIN_06 + 10, 12)
    s.jmp_r(12)

    # --- choice of a Programme: original action (step 4), then command 5 queued; R4 returned as it is
    s.align()
    s.label('env_prog')
    s.push_rp()
    s.appel('tr_prog')
    s.push(4)
    s.ldi8(5, 4)
    s.appel(ENVOYER_CMD)
    s.pop(4)
    s.pop_rp()
    s.ret()
    s.label('tr_prog')
    s.brut(bytes.fromhex(PROG_CHOIX_DEBUT))
    s.ldi32(prog_choix + 8, 12)
    s.jmp_r(12)

    # --- Réinitialiser (Reset) (preglage_reinit, V1 presets): sends to the A then sets the Programme back to Standard;
    # as the B's block has not changed, FUN_00132c3e would send nothing more: command 5 queued, afterwards
    s.align()
    s.label('env_reinit')
    s.push_rp()
    s.appel('tr_reinit')
    s.push(4)
    s.ldi8(5, 4)
    s.appel(ENVOYER_CMD)
    s.pop(4)
    s.pop_rp()
    s.ret()
    s.label('tr_reinit')
    s.brut(bytes.fromhex(REINIT_DEBUT))
    s.ldi32(reinit + 8, 13)              # R13: the replayed bytes have just loaded R12 (CALL @R12 that follows)
    s.jmp_r(13)
    return s


PROG_CHOIX_DEBUT = '9f8483cee49c0440'   # prog_choix (step 4): LDI:32 #0x83CEE49C,R4; LD @R4,R0
REINIT_DEBUT = '17819f8c00138546'       # preglage_reinit (V1 presets): ST RP,@-R15; LDI:32 #0x138546,R12


def etape_liaison(orig):
    prog_choix = code_menus(disposition()).labels['prog_choix']
    import preglages_v1
    reinit = preglages_v1.assembler()[0].labels['preglage_reinit']
    s = code_liaison(prog_choix, reinit)
    code = s.octets()
    assert LIAISON_CODE + len(code) <= FIN_LIBRE
    assert all(c == 0xFF for c in mot(orig, LIAISON_CODE, len(code)))
    patchs = [remplace(orig, LIAISON_CODE, mot(orig, LIAISON_CODE, len(code)), code,
                       'Programme to the A: copy of block 0x05 retouched, echo 0x06 restored, sent on choosing '
                       '(code in the free space)')]
    for nom, (adr, dep) in LIAISON_CROCHETS.items():
        assert mot(orig, adr, len(dep) // 2).hex() == dep, nom
        neuf = struct.pack('>HIH', 0x9F8C, s.labels['env_' + nom], 0x970C) + b'\x9f\xa0' * ((len(dep) // 2 - 8) // 2)
        patchs.append(remplace(orig, adr, bytes.fromhex(dep), neuf,
                               f'{adr:#x}: entry diverted to env_{nom} (LDI:32 #…,R12 ; JMP @R12)'))
    # prog_choix is code from step 4: the original byte to verify is that of the firmware with step 4
    patchs.append({'offset': hex(prog_choix - BASE), 'avant': {'hex': PROG_CHOIX_DEBUT},
                   'apres': {'hex': struct.pack('>HIH', 0x9F8C, s.labels['env_prog'], 0x970C).hex()},
                   'texte': f'prog_choix ({prog_choix:#x}, step 4): entry diverted to env_prog'})
    patchs.append({'offset': hex(reinit - BASE), 'avant': {'hex': REINIT_DEBUT},
                   'apres': {'hex': struct.pack('>HIH', 0x9F8C, s.labels['env_reinit'], 0x970C).hex()},
                   'texte': f'preglage_reinit ({reinit:#x}, V1 presets): entry diverted to env_reinit'})
    return patchs


# ---------------------------------------------------------------- assembly

def appliquer(b, patchs):
    return bytes(patchpy.appliquer(bytearray(b), patchs))


def construire(ecrire=True):
    orig = bytes(patchpy.charger_original())
    pre = json.loads((PATCHS / 'menu-preglages.json').read_text(encoding='utf-8'))['patchs']
    b_pre = appliquer(orig, pre)
    # the labels of steps 2 to 5 are drawn in DIN Condensed (a Mac font): elsewhere (cloud session),
    # the JSON files already built are reused, so as not to burn other glyphs into the firmware
    import icones
    police = os.path.exists(icones.POLICE)
    etapes = [
        ('pipboy-1-couleurs', 'Pip-Boy menu, step 1: colors (palettes 0xD87C3 and 0x1B0000), data only.',
         etape_couleurs(orig)),
        ('pipboy-2-textes', 'Pip-Boy menu, step 2: French text table rebuilt (titles PRISE DE VUE, VISU, '
                            'PERSO, CONFIG; labels of the new entries) and table of the help texts, data only. Assumes menu-preglages.json.',
         etape_textes(b_pre) if police else None),
        ('pipboy-3-onglets', 'Pip-Boy menu, step 3: Retouche tab removed (navigation and column of tabs), '
                             '4 code constants.', etape_onglets(orig) if police else None),
        ('pipboy-4-menus', 'Pip-Boy menu, step 4: PRISE DE VUE with 7 entries, screens Programme, ISO auto (values on the '
                           'right), Marche, Si trop sombre, ISO mini, Menus; written values (data + code added '
                           'in the free space).', etape_menus(orig) if police else None),
        ('pipboy-5-onglets', 'Pip-Boy menu, step 5: tabs as words in a banner at the top (PRISE DE VUE, VISU, PERSO, '
                             'CONFIG), no more column on the left, rows at full width, title of the sub-screen under the '
                             'banner, "?" help at the top right; ▲▼ navigation in the order of the banner. Code and '
                             'data in the free space (0x40C000), 11 function entries diverted, 5 constants.',
         etape_bandeau(orig) if police else None),
        ('pipboy-6-style', 'Pip-Boy menu, step 6 (after the first flash): menus and info screen forced to the '
                           'Graphic style, whatever CONFIG › Style écran infos (Info display format) says, and JPEG background of the info '
                           'screen replaced with a black background. 2 + 2 bytes of code, data.',
         etape_style(orig)),
        ('pipboy-7-navigation', 'Pip-Boy menu, step 7 (after the first flash): navigation following the banner. '
                                'On the tabs, ◀ ▶ change tab, ▼ goes into the list (OK too), ▲ does '
                                'nothing; ▲ on the first row of a top-level list goes back up to the banner. '
                                'Assumes step 5. Two entries diverted, code in the free space (0x40F000).',
         etape_navigation(orig)),
        ('pipboy-8-chiffres', 'Pip-Boy menu, step 8 (photo of the camera): digits of the info screen readable. '
                              'Values (filled with black by Nikon) in green, ghost "8"s in very dark green '
                              'without outline. Two entries diverted (0x7B59E, 0x7B9C8), code at 0x40F100; '
                              'colors 0x94, 0xBB, 0x91 in step 1.',
         etape_chiffres(orig)),
        ('pipboy-9-programme-a', 'Pip-Boy menu, step 9: the Programme sent to the A processor (low nibble of the '
                                 'Auto ISO byte of the copy of block 0x05 = 8 + Programme, bit 7 = Auto ISO). No effect without '
                                 'the patch of the A (patchs/a-programmes.json), not to be flashed without it. Assumes step 4.',
         etape_liaison(orig)),
    ]
    tout = list(pre)
    docs = {}
    # step 9: written separately, outside menu-pipboy.json (it goes only with the patched A, build/V5/)
    a_part = {'pipboy-9-programme-a'}
    for nom, desc, p in etapes:
        if p is None:   # font missing: patches already built, reused as they are
            p = json.loads((PATCHS / f'{nom}.json').read_text(encoding='utf-8'))['patchs']
            print(f'{nom}: font {icones.POLICE} missing, patchs/{nom}.json reused as is')
        docs[nom] = {'description': desc, 'patchs': p}
        if nom not in a_part:
            tout += p
    docs['menu-pipboy'] = {'description': 'Complete Pip-Boy menu (mockup design/pipboy-planche.png): menu-preglages.json '
                                          '+ steps 1 to 8 of outils/pipboy.py (step 9 is separate). Camera set to French.', 'patchs': tout}
    appliquer(orig, tout)  # verifies that there is neither an overlap nor a wrong original byte
    if ecrire:
        for nom, doc in docs.items():
            (PATCHS / f'{nom}.json').write_text(json.dumps(doc, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
            print(f'patchs/{nom}.json: {len(doc["patchs"])} patches')
    return docs


def self_test():
    a = Asm(0x1000)
    a.label('x')
    a.ldi32(0x83CEE49C, 4)
    a.ldi8(0x1C, 13)
    a.ld13(4, 0)
    a.b('eq', 'x')
    a.push_rp()
    a.pop_rp()
    a.ret()
    assert a.octets().hex() == '9f8483cee49cc1cd0040e2fa178107819720', a.octets().hex()
    assert ycc(0, 0, 0) == bytes([16, 128, 128])
    docs = construire(ecrire=False)
    b = appliquer(bytes(patchpy.charger_original()), docs['menu-pipboy']['patchs'])
    pc = struct.unpack('>I', b[TABLE_LANGUES + 4 * (3 * LANGUE + 2) - BASE:][:4])[0]
    assert pc == TEXTES

    def d(i):
        a0, a1 = struct.unpack('>II', b[pc + 4 * (31 + i) - BASE:][:8])
        return b[a0 - BASE:a1 - BASE]
    assert d(0x21) == b'PRISE DE VUE', d(0x21)
    assert d(0x22).startswith(b'Pr\x81\x21r\x81\x21glage'), d(0x22)
    assert d(ID['pique']) == b'Piqu\x81\x21 max'
    orig = Firmware()
    ch = orig.chaines(LANGUE)
    assert d(0x23) == ch[('D', 0x23)][1]          # string not touched, copied as it is
    assert d(0x22) == b'Pr\x81\x21r\x81\x21glage' and d(0x2D) == b'Personnalis\x81\x21'
    # help texts: B table rebuilt, original help texts copied, new help texts in place
    pb = struct.unpack('>I', b[TABLE_LANGUES + 4 * (3 * LANGUE + 1) - BASE:][:4])[0]
    assert pb == TEXTES_B

    def aide(i):
        a0, a1 = struct.unpack('>II', b[pb + 4 * i - BASE:][:8])
        return b[a0 - BASE:a1 - BASE]
    assert aide(0x47) == ch[('B', 0x47)][1]
    assert aide(AIDE['programme'])[0] == aide(AIDE['programme']).count(b'\n') + 1
    assert b'Rapide:' in aide(AIDE['programme'])
    assert all(len(l) <= 40 for i in NOUVELLES_AIDES for l in aide(i)[1:].split(b'\n'))
    # sheet 4: descriptor to the copy, original glyphs identical
    desc = PLANCHES + 12 * PLANCHE_VAL
    assert struct.unpack('>I', b[desc + 8 - BASE:][:4])[0] == GLYPHES
    assert b[GLYPHES - BASE:GLYPHES - BASE + 21 * 400] == orig.b[0x27107C - BASE:0x27107C - BASE + 21 * 400]
    # code: no overlap with the texts
    code = code_menus(disposition()).octets()
    assert CODE + len(code) <= TEXTES
    # step 5: each diverted function jumps to its wrapper, which starts with the airlock of the rescue
    # route; each trampoline = the original bytes moved, then the jump to the rest of the original
    import icones
    if not os.path.exists(icones.POLICE):
        print(f'step 5 not rechecked: font {icones.POLICE} missing')
    else:
        blob, a, mots = donnees_bandeau()
        s = code_bandeau(a)
        assert BANDEAU + len(s.octets()) <= BANDEAU_DONNEES and BANDEAU_DONNEES + len(blob) <= FIN_LIBRE
        assert b[BANDEAU_DONNEES - BASE:BANDEAU_DONNEES - BASE + len(blob)] == blob
        debut_sas = struct.pack('>HI', 0x9F8C, MENU_COURANT)
        for nom, (adr, dep) in CROCHETS.items():
            n = len(dep) // 2
            assert b[adr - BASE:adr - BASE + 8] == struct.pack('>HIH', 0x9F8C, s.labels['env_' + nom], 0x970C), nom
            assert b[adr - BASE + 8:adr - BASE + n] == b'\x9f\xa0' * ((n - 8) // 2), nom
            e = s.labels['env_' + nom] - BASE
            assert b[e:e + 6] == debut_sas, nom
            t = s.labels['tr_' + nom] - BASE
            assert b[t:t + n + 8] == bytes.fromhex(dep) + struct.pack('>HIH', 0x9F8C, adr + n, 0x970C), nom
        assert b[VARS - RAM - BASE:VARS - RAM - BASE + 6] == bytes(6)   # flags at zero at startup
        assert all(c == 0 for c in b[0x15BAE0 - BASE:0x15BAF0 - BASE])
        for adr, avant, apres, texte in NAV_BANDEAU:
            assert b[adr - BASE:adr - BASE + 4] == struct.pack('>I', apres)
        assert [m['texte'] for m in mots] == ['PRISE DE VUE', 'VISU', 'PERSO', 'CONFIG']
    # step 6: Graphic style forced, black background decodable and uniform, 0x22 left to Nikon
    import io
    from PIL import Image
    assert b[STYLE_COURANT - BASE:STYLE_COURANT - BASE + 2] == bytes.fromhex('c014')
    assert b[INFOS_STYLE - BASE:INFOS_STYLE - BASE + 4] == bytes.fromhex('9fa0c010')
    fond = b[FOND_JPEG - BASE:FOND_JPEG - BASE + FOND_LONGUEUR]
    im = Image.open(io.BytesIO(fond))
    im.draft('YCbCr', im.size)
    assert im.size == (640, 480) and im.layer == [(1, 2, 1, 0), (2, 1, 1, 1), (3, 1, 1, 1)]
    assert im.convert('YCbCr').getextrema() == ((16, 16), (128, 128), (128, 128))
    o = bytes(patchpy.charger_original())
    assert b[PAL3 - BASE + 3 * 0x22:PAL3 - BASE + 3 * 0x23] == o[PAL3 - BASE + 3 * 0x22:PAL3 - BASE + 3 * 0x23]
    # step 7: entries diverted to their wrapper, trampolines = original bytes then return right after
    s = code_navigation()
    code = s.octets()
    assert b[NAV - BASE:NAV - BASE + len(code)] == code
    for nom, (adr, dep) in NAV_CROCHETS.items():
        assert b[adr - BASE:adr - BASE + 8] == struct.pack('>HIH', 0x9F8C, s.labels['env_' + nom], 0x970C), nom
        t = s.labels['tr_' + nom] - NAV
        assert code[t:t + 16] == bytes.fromhex(dep) + struct.pack('>HIH', 0x9F8C, adr + 8, 0x970C), nom
    mots = [struct.unpack('>H', code[i:i + 2])[0] for i in range(0, len(code), 2)]
    assert not any(m in (0x9F0C, 0x9F1C) or (m & 0xF000) == 0xF000 for m in mots)   # no delay slot
    print('self-test OK')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('action', nargs='?', choices=['construire', 'asm'])
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if a.action == 'construire':
        construire()
    elif a.action == 'asm':
        s = code_menus(disposition())
        for k, v in sorted(s.labels.items(), key=lambda t: t[1]):
            print(f'{v:#08x} {k}')
        print(s.octets().hex())
    else:
        ap.print_help()


if __name__ == '__main__':
    sys.exit(main())
