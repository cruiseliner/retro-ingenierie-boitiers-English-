#!/usr/bin/env python3
"""The D750's nine Picture Controls (C-1 to C-9) as files for the memory card, to be loaded without a computer.

Source: the blocks read back over USB just after each write to the camera (`sondes/d750/usb/ecriture-*/apres_20n_0.bin`,
listed in `recettes/d750/HISTORIQUE.md`), so exactly what is in C-1 to C-9, curve included to the byte.
Format: .NP2, the one the D750 looks for on the card (strings `B:\\NIKON\\CUSTOMPC\\`, `PICCON`, `NP2` in the firmware);
the .NCP keeps neither quarter steps nor clarity, which these recipes use.

  python3 outils/d750_carte.py [output folder]       writes NIKON/CUSTOMPC/PICCON01.NP2 to PICCON09.NP2, then reads back and compares
  python3 outils/d750_carte.py --self-test           builds and reads back the nine files in a temporary folder
"""
import os, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import picture_control as pc

RACINE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# R&D folder: sondes/d750/usb; public repository: sondes/d750/d750/usb
SONDES = next(d for d in (os.path.join(RACINE, 'd750', 'sondes', 'usb'), os.path.join(RACINE, 'd750', 'sondes', 'd750', 'usb')) if os.path.isdir(d))
SORTIE = os.path.join(RACINE, 'd750', 'recettes', 'carte')

# slot, block read back after the write that is still in the camera, white balance to set alongside
PROFILS = [
    (1, 'ecriture-2026-10.14/apres_201_0.bin', '6 250 K'),
    (2, 'ecriture-2026-11.43/apres_202_0.bin', '5 600 K'),
    (3, 'ecriture-2026-11.44/apres_203_0.bin', '5 600 K'),
    (4, 'ecriture-2026-11.45/apres_204_0.bin', '5 600 K'),
    (5, 'ecriture-2026-11.46/apres_205_0.bin', '5 600 K'),
    (6, 'ecriture-2026-10.17/apres_206_0.bin', '5 600 K'),
    (7, 'ecriture-2026-10.29/apres_207_0.bin', '10 000 K'),
    (8, 'ecriture-2026-10.18/apres_208_0.bin', '10 000 K'),
    (9, 'ecriture-2026-10.18/apres_209_0.bin', '10 000 K'),
]
BASES_NP2 = {nom: ident for ident, nom in pc.BASES.items()}
BASES_NP2['Flat'] = 0x028E
REGLAGES = ('accentuation', 'contraste', 'luminosite', 'clarte')


def np2_du_bloc(bloc):
    """(name, .NP2 bytes) of a 610-byte USB block (custom Picture Control with a curve)."""
    r = pc.lire_bloc_ptp(bloc)
    if r['genre'] != 'custom' or not r['courbe']: raise ValueError(f"{r['nom']}: custom Picture Control with a curve expected")
    reglages = {k: r[k] for k in REGLAGES}
    if r['monochrome']:
        reglages.update(filtre=pc.FILTRES.index(r['filtre']), virage=pc.VIRAGES.index(r['virage']), force_virage=r['force_virage'])
    else:
        reglages.update(saturation=r['saturation'], teinte=r['teinte'])
    return r['nom'], pc.ecrire_np2(r['nom'], BASES_NP2[r['base']], reglages, courbe=bloc[32:610])


def verifier(np2, bloc):
    """Reads back the .NP2 and compares it with the block: name, base, settings, curve (257 values and header)."""
    f, r = pc.lire_np2(np2), pc.lire_bloc_ptp(bloc)
    c = f['cartes']
    assert c['version'] == '0200' and c['nom'] == r['nom'] and c['base'] == r['base'], (c, r['nom'])
    assert c['accentuation'] == r['accentuation'] and c['clarte'] == r['clarte'], (c, r)
    assert c['contraste'] == c['luminosite'] == 'courbe'
    if not r['monochrome']: assert c['saturation'] == r['saturation'] and c['teinte'] == r['teinte'], (c, r)
    assert f['courbe']['lut'] == r['lut'], r['nom']
    assert pc.courbe_ncp(np2) == bloc[32:610], r['nom']   # same type/length reading: the curve record copied as is


def ecrire(sortie=SORTIE):
    dossier = os.path.join(sortie, 'NIKON', 'CUSTOMPC')
    os.makedirs(dossier, exist_ok=True)
    lignes = []
    for n, chemin, wb in PROFILS:
        bloc = open(os.path.join(SONDES, chemin), 'rb').read()
        nom, np2 = np2_du_bloc(bloc)
        verifier(np2, bloc)
        fichier = os.path.join(dossier, f'PICCON{n:02d}.NP2')
        with open(fichier, 'wb') as f: f.write(np2)
        lignes.append(f'PICCON{n:02d}.NP2  C-{n}  {nom:<15} WB {wb}  {len(np2)} bytes')
    return lignes


def self_test():
    with tempfile.TemporaryDirectory() as t:
        lignes = ecrire(t)
        assert len(lignes) == 9 and len(os.listdir(os.path.join(t, 'NIKON', 'CUSTOMPC'))) == 9
    print('Self-test OK')


if __name__ == '__main__':
    if sys.argv[1:] == ['--self-test']: self_test()
    else: print('\n'.join(ecrire(*sys.argv[1:2])))
