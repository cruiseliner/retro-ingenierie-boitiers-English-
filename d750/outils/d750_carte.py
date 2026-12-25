#!/usr/bin/env python3
"""Les neuf Picture Control du D750 (C-1 à C-9) en fichiers pour la carte mémoire, à charger sans ordinateur.

Source : les blocs relus par USB juste après chaque écriture dans le boîtier (`sondes/d750/usb/ecriture-*/apres_20n_0.bin`,
liste dans `recettes/d750/HISTORIQUE.md`), donc exactement ce qui est dans C-1 à C-9, courbe comprise à l'octet près.
Format : .NP2, celui que le D750 cherche sur la carte (chaînes `B:\\NIKON\\CUSTOMPC\\`, `PICCON`, `NP2` du firmware) ;
le .NCP ne garde ni les quarts de cran ni la clarté, dont se servent ces recettes.

  python3 outils/d750_carte.py [dossier de sortie]   écrit NIKON/CUSTOMPC/PICCON01.NP2 à PICCON09.NP2, puis relit et compare
  python3 outils/d750_carte.py --self-test           fabrique et relit les neuf fichiers dans un dossier temporaire
"""
import os, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import picture_control as pc

RACINE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# dossier de R&D : sondes/d750/usb ; dépôt public : sondes/d750/d750/usb
SONDES = next(d for d in (os.path.join(RACINE, 'd750', 'sondes', 'usb'), os.path.join(RACINE, 'd750', 'sondes', 'd750', 'usb')) if os.path.isdir(d))
SORTIE = os.path.join(RACINE, 'd750', 'recettes', 'carte')

# emplacement, bloc relu après l'écriture qui est encore dans le boîtier, balance des blancs à régler à côté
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
    """(nom, octets du .NP2) d'un bloc USB de 610 octets (Picture Control perso avec courbe)."""
    r = pc.lire_bloc_ptp(bloc)
    if r['genre'] != 'custom' or not r['courbe']: raise ValueError(f"{r['nom']} : Picture Control perso avec courbe attendu")
    reglages = {k: r[k] for k in REGLAGES}
    if r['monochrome']:
        reglages.update(filtre=pc.FILTRES.index(r['filtre']), virage=pc.VIRAGES.index(r['virage']), force_virage=r['force_virage'])
    else:
        reglages.update(saturation=r['saturation'], teinte=r['teinte'])
    return r['nom'], pc.ecrire_np2(r['nom'], BASES_NP2[r['base']], reglages, courbe=bloc[32:610])


def verifier(np2, bloc):
    """Relit le .NP2 et le compare au bloc : nom, base, réglages, courbe (257 valeurs et entête)."""
    f, r = pc.lire_np2(np2), pc.lire_bloc_ptp(bloc)
    c = f['cartes']
    assert c['version'] == '0200' and c['nom'] == r['nom'] and c['base'] == r['base'], (c, r['nom'])
    assert c['accentuation'] == r['accentuation'] and c['clarte'] == r['clarte'], (c, r)
    assert c['contraste'] == c['luminosite'] == 'courbe'
    if not r['monochrome']: assert c['saturation'] == r['saturation'] and c['teinte'] == r['teinte'], (c, r)
    assert f['courbe']['lut'] == r['lut'], r['nom']
    assert pc.courbe_ncp(np2) == bloc[32:610], r['nom']   # même lecture type/longueur : la carte de courbe recopiée telle quelle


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
        lignes.append(f'PICCON{n:02d}.NP2  C-{n}  {nom:<15} WB {wb}  {len(np2)} octets')
    return lignes


def self_test():
    with tempfile.TemporaryDirectory() as t:
        lignes = ecrire(t)
        assert len(lignes) == 9 and len(os.listdir(os.path.join(t, 'NIKON', 'CUSTOMPC'))) == 9
    print('Self-test OK')


if __name__ == '__main__':
    if sys.argv[1:] == ['--self-test']: self_test()
    else: print('\n'.join(ecrire(*sys.argv[1:2])))
