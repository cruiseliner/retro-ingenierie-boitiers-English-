#!/usr/bin/env python3
"""Menu texts of the D200's firmware B (2.01): search, list, rename.

Structure (verified on the binary, d200/recherche/d200-firmware-image.md §9):
  13 language tables of 2395 32-bit pointers (big-endian), one per language; the text
  identifier (0 to 2394) is the same in all the languages. The active language is chosen by
  FUN_001389e4 (0x1389E4) from bits 3 to 6 of byte 0x9799106A, which stores the address of the
  table in the RAM word 0x9799112C. There is no single resolving function: everywhere the code reads
  `*(u32 *)(0x9799112C + 4 × identifier)`, then passes the pointer to the text drawer
  FUN_00085224 (0x85224) or to the width calculation FUN_00085D68 (0x85D68). A menu line is
  drawn by FUN_00143DA4 (label = identifier at offset +2 of the entry).
  The strings of each language are stored right after its table, in the reverse order of the
  identifiers, without gaps: string i occupies exactly [pointer i, pointer i-1). The space
  available is therefore the length of the string itself, terminator included.
Encoding of a string: big-endian 16-bit words, terminated by 0xFFFF. Proportional font
  of the menus: 0x200 + ASCII code (0x220 space, 0x230 to 0x239 digits, 0x241 'A'...), accented
  lowercase letters 0x280 to 0x296, accented uppercase letters 0x201 to 0x21F (0x208 = É, 0x214 = ß),
  Cyrillic 0x2A0 to 0x2C0 (uppercase) and 0x2D0 to 0x2F0 (lowercase).
  A code below 0x100 is a character of the fixed font (for example the ":" of the help
  texts), codes 0xF001 and following are pictograms.

Notation of the decoded text (also accepted by "renommer"):
  ordinary letters and accents in clear; `x = character x of the fixed font (raw code);
  <f005> = any 16-bit word (4 hexadecimal digits).

Usage:
  d200_textes.py langues                         the 13 tables
  d200_textes.py chercher <text> [-i] [--brut]   all the occurrences (16-bit encoding) in the file
  d200_textes.py lister <address> [n]            decodes n consecutive strings (1 by default)
  d200_textes.py id <language> <id> [n]          same, by identifier (e.g. id fr 254)
  d200_textes.py optimiser [--langue fr|toutes]  the 7 Optimize image entries and their help
  d200_textes.py renommer names.json [--sortie patch.json] [--repointer] [--zone 0x3F7300] [--avec patch.json]
  d200_textes.py --self-test

Names file for "renommer": {"0x25924C": "Tri-X", "fr:214": "Chrome"}. The key is the address
of a string (or "langue:id"). The name must fit in the space of the original string (terminator
included): otherwise it is refused, except with --repointer, which writes the text in a free area (--zone,
2-byte alignment, original bytes 0xFF) and changes the table's pointer. The 8-bit ASCII strings
of the playback data pages (0x16BCF4 to 0x16BD3C) are accepted (15 characters at most).
Output: patch file in the format of d40/patch.py ("firmware": "D200B"), to be passed to
`python3 d40/patch.py <file>`. Nothing is flashed, no file of the project is modified by this script
except the output requested (by default d200/patchs/d200-noms.json).
"""
import argparse
import bisect
import json
import re
import struct
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent.parent.parent
FIRMWARE = Path.home() / 'Library/Caches/retro-ingenierie-boitiers/firmware/d200-201/B2000201.bin'
BASE = 0x50000
NB_IDS = 2395
TABLE_LARGEURS = 0x2AE398      # 256 16-bit widths, indexed by the low byte of code 0x2xx
LARGEUR_FIXE = 11              # advance of the fixed font (codes below 0x100)
LARGEUR_LIBELLE = 154          # longest label already displayed in the Optimize image list (English)
# Outside the 8 KB sectors 0x3F8000-0x3FFFFF, which Nikon never programs (d200-firmware-image.md §6, point 5);
# 0x177000-0x17B9FF is taken by the presets (d200_preglages.py, overlap checked when combining).
ZONES_LIBRES = [(0x0E3600, 0x0EFBF0), (0x1765EA, 0x1D0000), (0x3F72A8, 0x3F8000), (0x400000, 0x40FFFE)]
ZONE_PAR_DEFAUT = 0x3F7300

# (code, name, base of the pointer table, value of the language selector)
LANGUES = [
    ('de', 'German', 0x21F3D0, 0), ('en', 'English', 0x233F08, 1), ('es', 'Spanish', 0x29A504, 2),
    ('fr', 'French', 0x246600, 3), ('it', 'Italian', 0x26661C, 4), ('nl', 'Dutch', 0x286548, 5),
    ('pt', 'Portuguese', 0x35D894, 6), ('ru', 'Russian', 0x341708, 7), ('sv', 'Swedish', 0x20D188, 8),
    ('zh1', 'Chinese (1)', 0x35400C, 9), ('zh2', 'Chinese (2)', 0x3713FC, 10),
    ('ja', 'Japanese', 0x27A504, 11), ('ko', 'Korean', 0x25ABD8, 12)]
LATINES = ('de', 'en', 'es', 'fr', 'it', 'nl', 'pt', 'sv')

# The 7 Optimize image entries: (English name, identifier of the label, identifiers of the help lines).
# Menu entries at 0x159BE0 (20 bytes each, label at offset +2, help at +0xC: 0x1FA, 21 lines).
ENTREES = [
    ('Normal', 214, (506, 507)), ('Softer', 251, (508, 509)), ('Vivid', 252, (510, 511, 512, 513)),
    ('More vivid', 253, (514, 515, 516, 517)), ('Portrait', 217, (518, 519, 520)),
    ('Custom', 221, (521, 522)), ('Black-and-white', 254, ())]

# 8-bit ASCII strings of page 2 of the playback data ("DEVELOPMENT" line), pointer
# table at 0x16BC90 (index = Optimize image mode 0 to 6). address: (text, bytes of the slot).
CRENEAUX_ASCII = {0x16BD34: ('NORMAL', 8), 0x16BD2C: ('SOFT', 8), 0x16BD24: ('VIVID', 8),
                  0x16BD18: ('MORE VIVID', 12), 0x16BD0C: ('PORTRAIT', 12), 0x16BD04: ('CUSTOM', 8),
                  0x16BCF4: ('BLACK AND WHITE', 16)}
LONGUEUR_ASCII_MAX = 15        # 16-byte buffer in the data block, 15 visible columns

MINUSCULES = 'àáâãäçèéêëòóôõöùúûüíåîìï≈'          # 0x280 + indice
MAJUSCULES = {0x201: 'À', 0x202: 'Á', 0x203: 'Â', 0x204: 'Ã', 0x205: 'Ä', 0x206: 'Ç', 0x207: 'È',
              0x208: 'É', 0x209: 'Ê', 0x20A: 'Ë', 0x20B: 'Ò', 0x20C: 'Ó', 0x20D: 'Ô', 0x20E: 'Õ',
              0x20F: 'Ö', 0x210: 'Ù', 0x211: 'Ú', 0x212: 'Û', 0x213: 'Ü', 0x214: 'ß', 0x215: 'Ø',
              0x216: 'ñ', 0x217: '¡', 0x218: '¿', 0x219: 'Í', 0x21A: 'º', 0x21B: 'Å', 0x21F: 'Ñ'}
DECODE = {0x280 + i: c for i, c in enumerate(MINUSCULES)}
DECODE.update(MAJUSCULES)
# Cyrillic (Russian): uppercase 0x2A0 + rank in the alphabet (Ё in 6th place), lowercase 0x2D0 + rank
DECODE.update({0x2A0 + i: c for i, c in enumerate('АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ')})
DECODE.update({0x2D0 + i: c for i, c in enumerate('абвгдеёжзийклмнопрстуфхцчшщъыьэюя')})
ENCODE = {c: m for m, c in DECODE.items()}


def decoder(mots):
    """16-bit words -> text (notation of the module)."""
    s = []
    for w in mots:
        if 0x220 <= w < 0x27F and w != 0x260:
            s.append(chr(w - 0x200))
        elif w in DECODE:
            s.append(DECODE[w])
        elif 0x20 <= w < 0x7F:
            s.append('`' + chr(w))
        else:
            s.append('<%04x>' % w)
    return ''.join(s)


def encoder(texte):
    """Text (notation of the module) -> 16-bit words, without the terminator."""
    mots, i = [], 0
    while i < len(texte):
        c = texte[i]
        m = re.match(r'<([0-9a-fA-F]{4})>', texte[i:])
        if m:
            mots.append(int(m.group(1), 16))
            i += 6
        elif c == '`' and i + 1 < len(texte):
            mots.append(ord(texte[i + 1]))
            i += 2
        elif 0x20 <= ord(c) < 0x7F:
            mots.append(0x200 + ord(c))
            i += 1
        elif c in ENCODE:
            mots.append(ENCODE[c])
            i += 1
        else:
            raise ValueError("character %r without a known code (write <xxxx> for a raw code)" % c)
    if 0xFFFF in mots:
        raise ValueError('0xFFFF is the terminator')
    return mots


class Firmware:
    def __init__(self, chemin=None):
        self.b = bytes(Path(chemin or FIRMWARE).read_bytes())
        self.tables = {code: [self.u32(base + 4 * i) for i in range(NB_IDS)] for code, _, base, _ in LANGUES}
        self.base = {code: base for code, _, base, _ in LANGUES}
        self.par_adresse = {}
        self.tries = {}
        for code, ptrs in self.tables.items():
            for i, p in enumerate(ptrs):
                self.par_adresse.setdefault(p, []).append((code, i))
            self.tries[code] = sorted((p, i) for i, p in enumerate(ptrs))
        self.largeurs = [self.u16(TABLE_LARGEURS + 2 * i) for i in range(256)]

    def u16(self, a):
        return struct.unpack('>H', self.b[a - BASE:a - BASE + 2])[0]

    def u32(self, a):
        return struct.unpack('>I', self.b[a - BASE:a - BASE + 4])[0]

    def brut(self, a):
        """16-bit words of the string at a, without the terminator."""
        mots = []
        while len(mots) < 4000:
            w = self.u16(a + 2 * len(mots))
            if w == 0xFFFF:
                return mots
            mots.append(w)
        raise ValueError('no terminator at 0x%X' % a)

    def pointeur(self, langue, ident):
        return self.tables[langue][ident]

    def octets(self, langue, ident):
        """Size of the string (terminator included) = space available."""
        p = self.tables[langue][ident]
        if ident == 0:
            return 2 * len(self.brut(p)) + 2
        return self.tables[langue][ident - 1] - p

    def bornes_pool(self, langue):
        p0 = self.tables[langue][0]
        return self.tables[langue][-1], p0 + 2 * len(self.brut(p0)) + 2

    def chaine_contenant(self, a):
        """(language, id, start) of the string that contains address a, or None."""
        for code in self.tables:
            debut, fin = self.bornes_pool(code)
            if debut <= a < fin:
                t = self.tries[code]
                k = bisect.bisect_right(t, (a, 99999)) - 1
                p, i = t[k]
                return code, i, p
        return None

    def largeur(self, mots):
        """Width in screen pixels, like FUN_00085D68 (0x85D68): sum of the advances minus 1."""
        t = 0
        for w in mots:
            if w < 0x100:
                t += LARGEUR_FIXE
            elif 0x200 <= w < 0x300:
                t += self.largeurs[w & 0xFF]
            elif 0xF001 <= w < 0xFF00:
                t += self.b[0x2AE598 - BASE + 4 * (w - 0xF001) + 1] * 21      # columns of the pictogram
            else:
                t += 21
        return max(t - 1, 0)

    def texte(self, langue, ident):
        return decoder(self.brut(self.tables[langue][ident]))


def verifier_tables(fw):
    """Check: decreasing pointers, contiguous strings, a single reference per address."""
    for code, ptrs in fw.tables.items():
        for i in range(1, NB_IDS):
            assert ptrs[i] < ptrs[i - 1] or (ptrs[i] == ptrs[i - 1] - 2 and not fw.brut(ptrs[i])), (code, i)
            assert ptrs[i] + 2 * len(fw.brut(ptrs[i])) + 2 == ptrs[i - 1], (code, i, 'strings not contiguous')
    for a, refs in fw.par_adresse.items():
        assert len(refs) == 1, (hex(a), refs)


# ---------------------------------------------------------------------------------------------
def commande_langues(fw):
    print('code\tname\tselector\tpointer table\tstrings (from - to)')
    for code, nom, base, sel in LANGUES:
        d, f = fw.bornes_pool(code)
        print('%s\t%s\t%d\t0x%06X-0x%06X\t0x%06X-0x%06X' % (code, nom, sel, base, base + 4 * NB_IDS - 1, d, f - 1))


def decrire(fw, a):
    mots = fw.brut(a)
    refs = fw.par_adresse.get(a)
    ref = ('%s:%d' % refs[0]) if refs else '-'
    return '0x%06X\t%s\t%d bytes\t%d px\t%s' % (a, ref, 2 * len(mots) + 2, fw.largeur(mots), decoder(mots))


def commande_lister(fw, a, n):
    for _ in range(n):
        print(decrire(fw, a))
        a += 2 * len(fw.brut(a)) + 2


def commande_id(fw, langue, ident, n):
    for i in range(ident, ident + n):
        print('%d (0x%04X)\t%s' % (i, i, decrire(fw, fw.pointeur(langue, i))))


def commande_chercher(fw, texte, minuscule_majuscule, brut):
    if brut:
        modele_mots = [ord(c) for c in texte]
    else:
        modele_mots = encoder(texte)
    cibles = [modele_mots]
    if minuscule_majuscule and not brut:
        cibles = [encoder(texte.lower()), encoder(texte.upper()), encoder(texte.capitalize()), modele_mots]
    trouves = {}
    for mots in cibles:
        motif = b''.join(struct.pack('>H', w) for w in mots)
        i = fw.b.find(motif)
        while i >= 0:
            if (i + BASE) % 2 == 0:
                trouves[i + BASE] = len(motif)
            i = fw.b.find(motif, i + 1)
    for a in sorted(trouves):
        c = fw.chaine_contenant(a)
        if c:
            code, ident, debut = c
            mots = fw.brut(debut)
            ext = 'whole' if debut == a and len(mots) == len(modele_mots) else 'inside a string'
            print('0x%06X\t%s:%d\tstart 0x%06X\t%s\t%s' % (a, code, ident, debut, ext, decoder(mots)))
        else:
            print('0x%06X\t(outside the 13 tables)' % a)
    print('%d occurrence(s)' % len(trouves))


def commande_optimiser(fw, langues):
    for code in langues:
        nom = next(n for c, n, _, _ in LANGUES if c == code)
        print('== %s (%s), table 0x%06X' % (nom, code, fw.base[code]))
        print('entry\tid\taddress\tbytes\tmax characters\tpx\ttext')
        for anglais, ident, aide in ENTREES:
            mots = fw.brut(fw.pointeur(code, ident))
            o = fw.octets(code, ident)
            print('%s\t%d\t0x%06X\t%d\t%d\t%d\t%s' % (anglais, ident, fw.pointeur(code, ident), o, o // 2 - 1,
                                                       fw.largeur(mots), decoder(mots)))
            for h in aide:
                mots = fw.brut(fw.pointeur(code, h))
                o = fw.octets(code, h)
                print('  aide\t%d\t0x%06X\t%d\t%d\t%d\t%s' % (h, fw.pointeur(code, h), o, o // 2 - 1,
                                                           fw.largeur(mots), decoder(mots)))


# ---------------------------------------------------------------------------------------------
def hexa(octets):
    return octets.hex()


def mots_en_octets(mots):
    return b''.join(struct.pack('>H', w) for w in mots)


def resoudre_cle(fw, cle):
    """Key of the names file -> address of the string."""
    if re.fullmatch(r'[a-z0-9]+:\d+', cle) and cle.split(':')[0] in fw.tables:
        langue, ident = cle.split(':')
        return fw.pointeur(langue, int(ident))
    return int(cle, 0)


def construire(fw, noms, repointer=False, zone=ZONE_PAR_DEFAUT):
    """List of patches (format of d40/patch.py) for {key: new name}. Raises SystemExit if a name does not fit."""
    patchs, avertissements, zone_courante, occupe = [], [], zone, []
    for cle, nom in noms.items():
        a = resoudre_cle(fw, cle)
        if a in CRENEAUX_ASCII:
            ancien, taille = CRENEAUX_ASCII[a]
            try:
                brut = nom.encode('ascii')
            except UnicodeEncodeError:
                sys.exit('%s: ASCII text only (data page, fixed font)' % cle)
            limite = min(taille - 1, LONGUEUR_ASCII_MAX)
            if len(brut) > limite:
                sys.exit('%s: "%s" is %d characters long, slot 0x%X accepts %d' % (cle, nom, len(brut), a, limite))
            avant = fw.b[a - BASE:a - BASE + taille]
            apres = brut + b'\0' * (taille - len(brut))
            patchs.append({'offset': '0x%X' % (a - BASE), 'avant': {'hex': hexa(avant)}, 'apres': {'hex': hexa(apres)},
                           'note': 'data page, ASCII slot 0x%X: "%s" -> "%s"' % (a, ancien, nom)})
            continue
        refs = fw.par_adresse.get(a)
        if not refs:
            sys.exit("%s: no language table points to 0x%X (give the address of the start of a string, see \"chercher\")" % (cle, a))
        langue, ident = refs[0]
        place = fw.octets(langue, ident)
        try:
            mots = encoder(nom)
        except ValueError as e:
            sys.exit('%s : %s' % (cle, e))
        px = fw.largeur(mots)
        if ident in [e[1] for e in ENTREES] and px > LARGEUR_LIBELLE:
            avertissements.append('%s: "%s" is %d px wide, the longest label of this list is %d px (English)' % (cle, nom, px, LARGEUR_LIBELLE))
        ancien = fw.texte(langue, ident)
        taille = 2 * len(mots) + 2
        note = '%s id %d (0x%X): "%s" -> "%s"' % (langue, ident, a, ancien, nom)
        if taille <= place:
            avant = fw.b[a - BASE:a - BASE + place]
            apres = mots_en_octets(mots + [0xFFFF] * (place // 2 - len(mots)))
            patchs.append({'offset': '0x%X' % (a - BASE), 'avant': {'hex': hexa(avant)}, 'apres': {'hex': hexa(apres)}, 'note': note})
            continue
        if not repointer:
            sys.exit('%s: "%s" takes %d bytes, the original string "%s" offers %d (%d characters at most); '
                     'add --repointer to place it in a free area' % (cle, nom, taille, ancien, place, place // 2 - 1))
        n = taille
        debut = (zone_courante + 1) & ~1
        if not any(lo <= debut and debut + n <= hi for lo, hi in ZONES_LIBRES):
            sys.exit('zone 0x%X + %d bytes outside the free areas %s' % (debut, n, ['0x%X-0x%X' % z for z in ZONES_LIBRES]))
        libre = fw.b[debut - BASE:debut - BASE + n]
        if libre != b'\xff' * n:
            sys.exit('zone 0x%X is not empty (original bytes other than 0xFF)' % debut)
        zone_courante = debut + n
        occupe.append((debut, debut + n))
        patchs.append({'offset': '0x%X' % (debut - BASE), 'avant': {'hex': 'ff' * n}, 'apres': {'hex': hexa(mots_en_octets(mots + [0xFFFF]))},
                       'note': note + ' (new text, free area)'})
        cellule = fw.base[langue] + 4 * ident
        patchs.append({'offset': '0x%X' % (cellule - BASE), 'avant': {'hex': hexa(struct.pack('>I', a))},
                       'apres': {'hex': hexa(struct.pack('>I', debut))}, 'note': 'pointeur %s:%d, 0x%X -> 0x%X' % (langue, ident, a, debut)})
    return patchs, avertissements


def octets_de(v):
    """Field "avant" or "apres" of a patch (format of d40/patch.py): {"hex": ...} or ASCII text."""
    return bytes.fromhex(v['hex']) if isinstance(v, dict) else v.encode('ascii')


def intervalles(patchs):
    res = []
    for p in patchs:
        o = int(p['offset'], 16)
        res.append((o, o + len(octets_de(p['avant'])), p.get('note', '')))
    return sorted(res)


def controler_chevauchement(patchs):
    iv = intervalles(patchs)
    for (a0, a1, n0), (b0, b1, n1) in zip(iv, iv[1:]):
        if b0 < a1:
            sys.exit('two patches overlap at 0x%X (%s / %s)' % (b0 + BASE, n0, n1))


def appliquer_en_memoire(fw, patchs):
    data = bytearray(fw.b)
    for p in patchs:
        o = int(p['offset'], 16)
        avant, apres = octets_de(p['avant']), octets_de(p['apres'])
        apres = apres.ljust(len(avant), b' ')
        assert bytes(data[o:o + len(avant)]) == avant, 'original bytes differ at 0x%X' % (o + BASE)
        data[o:o + len(avant)] = apres
    return bytes(data)


def commande_renommer(fw, fichier, sortie, repointer, zone, avec):
    noms = json.loads(Path(fichier).read_text(encoding='utf-8'))
    patchs, avertissements = construire(fw, noms, repointer, zone)
    description = 'D200 2.01, menu names: ' + ', '.join('%s -> %s' % (k, v) for k, v in noms.items()) + '. Never flashed.'
    if avec:
        autre = json.loads(Path(avec).read_text(encoding='utf-8'))
        if autre.get('firmware') != 'D200B':
            sys.exit('%s is not a D200B patch' % avec)
        patchs = autre['patchs'] + patchs
        description = autre.get('description', '').rstrip() + ' + ' + description
    controler_chevauchement(patchs)
    appliquer_en_memoire(fw, patchs)       # check: original bytes conform
    for av in avertissements:
        print('ATTENTION largeur : ' + av, file=sys.stderr)
    sortie = Path(sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text(json.dumps({'firmware': 'D200B', 'description': description, 'patchs': patchs}, indent=1, ensure_ascii=False) + '\n',
                      encoding='utf-8')
    print('%d patch(es) written to %s' % (len(patchs), sortie))
    print('next: python3 d40/patch.py %s --sortie <folder>' % sortie)


# ---------------------------------------------------------------------------------------------
def self_test():
    import importlib.util
    import tempfile
    sys.dont_write_bytecode = True
    if not FIRMWARE.exists():
        sys.exit('firmware missing: %s' % FIRMWARE)
    fw = Firmware()
    verifier_tables(fw)
    # "Noir et blanc" at 0x25924C (menu, id 254) and 0x2592B8 (Monochrome group, id 248)
    assert fw.pointeur('fr', 254) == 0x25924C and fw.pointeur('fr', 248) == 0x2592B8
    assert fw.texte('fr', 254) == 'Noir et blanc' and fw.texte('fr', 248) == 'Noir et blanc'
    assert fw.octets('fr', 254) == 28
    assert fw.texte('en', 254) == 'Black-and-white' and fw.pointeur('en', 254) == 0x244FA4
    assert [fw.texte('fr', e[1]) for e in ENTREES] == ['Normale', 'Moins nette', 'Saturée', 'Plus saturée', 'Portrait', 'Personnalisée', 'Noir et blanc']
    assert [fw.texte('en', e[1]) for e in ENTREES] == ['Normal', 'Softer', 'Vivid', 'More vivid', 'Portrait', 'Custom', 'Black-and-white']
    motif_perso = mots_en_octets(encoder('Personnalis'))
    perso, i = [], fw.b.find(motif_perso)
    while i >= 0:
        perso.append(i + BASE)
        i = fw.b.find(motif_perso, i + 1)
    assert perso == [0x25799C, 0x257B82, 0x259394, 0x2594F2], [hex(x) for x in perso]
    # decoding / encoding round trip on all the strings of the Latin languages
    for code in LATINES + ('ru',):
        for i in range(NB_IDS):
            mots = fw.brut(fw.pointeur(code, i))
            assert encoder(decoder(mots)) == mots, (code, i, decoder(mots))
    assert decoder([0x287, 0x208, 0x214]) == 'éÉß' and encoder('Élevée') == [0x208, 0x26C, 0x265, 0x276, 0x287, 0x265]
    assert fw.largeur(encoder('Tri-X')) < LARGEUR_LIBELLE
    # chercher
    d = tempfile.TemporaryDirectory()
    trouves = {}
    for a in (0x25924C, 0x2592B8):
        trouves[a] = fw.chaine_contenant(a)
    assert trouves[0x25924C][:2] == ('fr', 254)
    motif = mots_en_octets(encoder('Noir et blanc'))
    adresses = set()
    i = fw.b.find(motif)
    while i >= 0:
        adresses.add(i + BASE)
        i = fw.b.find(motif, i + 1)
    assert {0x25924C, 0x2592B8} <= adresses
    # zones libres bien vides
    for lo, hi in ZONES_LIBRES:
        assert set(fw.b[lo - BASE:hi - BASE]) == {0xFF}, hex(lo)
    # d40/patch.py
    spec = importlib.util.spec_from_file_location('patch_d200', ICI / 'd40/patch.py')
    patch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(patch)
    original = bytes(patch.charger_original('D200B'))
    assert original == fw.b, 'the firmware read is not the one of d40/patch.py'
    # shorter name: "Noir et blanc" -> "Tri-X"
    patchs, _ = construire(fw, {'0x25924C': 'Tri-X'})
    mod = bytes(patch.appliquer(bytearray(original), patchs))
    f2 = Firmware.__new__(Firmware)
    f2.b = mod
    assert decoder(f2.brut(0x25924C)) == 'Tri-X' and mod[0x25924C - BASE + 12:0x25924C - BASE + 28] == b'\xff' * 16
    assert patch.crc16_xmodem(mod) == 0, 'CRC of the modified file'
    # too long: refused; --repointer: free area + pointer
    try:
        construire(fw, {'fr:254': 'Noir et blanc contrasté'})
    except SystemExit:
        pass
    else:
        raise AssertionError('name too long accepted without --repointer')
    patchs, _ = construire(fw, {'fr:254': 'Noir et blanc contrasté'}, repointer=True)
    assert len(patchs) == 2 and patchs[1]['offset'] == '0x%X' % (fw.base['fr'] + 4 * 254 - BASE)
    mod = bytes(patch.appliquer(bytearray(original), patchs))
    f2.b = mod
    nouveau = f2.u32(fw.base['fr'] + 4 * 254)
    assert nouveau == ZONE_PAR_DEFAUT and decoder(f2.brut(nouveau)) == 'Noir et blanc contrasté'
    assert patch.crc16_xmodem(mod) == 0
    # ASCII slot of the data page
    patchs, _ = construire(fw, {'0x16BD34': 'TRI-X'})
    mod = bytes(patch.appliquer(bytearray(original), patchs))
    assert mod[0x16BD34 - BASE:0x16BD34 - BASE + 8] == b'TRI-X\0\0\0'
    try:
        construire(fw, {'0x16BD34': 'TRI-X HP5'})
    except SystemExit:
        pass
    else:
        raise AssertionError('oversized ASCII slot accepted')
    # merge with the existing Tri-X patch (without an overlap)
    existant = ICI / 'd200' / 'patchs' / 'd200-nb-trix.json'
    if existant.exists():
        autre = json.loads(existant.read_text(encoding='utf-8'))
        fusion = autre['patchs'] + construire(fw, {'fr:254': 'Tri-X'})[0]
        controler_chevauchement(fusion)
        mod = bytes(patch.appliquer(bytearray(original), fusion))
        assert patch.crc16_xmodem(mod) == 0
    # complete command in a temporary folder
    chemin = Path(d.name) / 'noms.json'
    chemin.write_text(json.dumps({'0x25924C': 'Tri-X'}), encoding='utf-8')
    commande_renommer(fw, chemin, Path(d.name) / 'patch.json', False, ZONE_PAR_DEFAUT, None)
    doc = json.loads((Path(d.name) / 'patch.json').read_text(encoding='utf-8'))
    assert doc['firmware'] == 'D200B' and len(doc['patchs']) == 1
    d.cleanup()
    print('self-test OK')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('action', nargs='?', choices=['langues', 'chercher', 'lister', 'id', 'optimiser', 'renommer'])
    ap.add_argument('args', nargs='*')
    ap.add_argument('-i', action='store_true', help='chercher: case-insensitive (lowercase, uppercase, initial capital)')
    ap.add_argument('--brut', action='store_true', help='chercher: raw codes (fixed font), without the 0x200 offset')
    ap.add_argument('--langue', default='fr', help='optimiser: language code or "toutes"')
    ap.add_argument('--sortie', default=str(ICI / 'd200' / 'patchs' / 'd200-noms.json'))
    ap.add_argument('--repointer', action='store_true')
    ap.add_argument('--zone', default=hex(ZONE_PAR_DEFAUT))
    ap.add_argument('--avec', help='existing patch to merge (e.g. d200/patchs/d200-nb-trix.json)')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.action:
        ap.error('action manquante')
    fw = Firmware()
    if a.action == 'langues':
        commande_langues(fw)
    elif a.action == 'chercher':
        commande_chercher(fw, ' '.join(a.args), a.i, a.brut)
    elif a.action == 'lister':
        commande_lister(fw, int(a.args[0], 0), int(a.args[1]) if len(a.args) > 1 else 1)
    elif a.action == 'id':
        commande_id(fw, a.args[0], int(a.args[1], 0), int(a.args[2]) if len(a.args) > 2 else 1)
    elif a.action == 'optimiser':
        commande_optimiser(fw, [c for c, _, _, _ in LANGUES] if a.langue == 'toutes' else [a.langue])
    elif a.action == 'renommer':
        if not a.args:
            ap.error('names file missing')
        commande_renommer(fw, a.args[0], a.sortie, a.repointer, int(a.zone, 0), a.avec)


if __name__ == '__main__':
    sys.exit(main())
