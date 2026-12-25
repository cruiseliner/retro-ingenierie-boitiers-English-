#!/usr/bin/env python3
"""Color matrices of the D40 computed from its measured spectral sensitivities (without a ColorChecker).

Source of the sensitivities: camspec database, Jiang, Liu, Gu, Süsstrunk, "What is the space of spectral
sensitivity functions for digital color cameras?", WACV 2013 (EPFL), Zenodo 3245883, CC BY-NC-SA 4.0.
33 values per channel, 400 to 720 nm in steps of 10 nm. The file is not copied here: path as an argument.

Method: spectral reflectances of the ColorChecker (colour-science, Ohta measurements) × illuminant →
camera RGB (balanced on perfect white) and XYZ (CIE 1931 2°, adapted to D65 with Bradford);
3x3 matrix that keeps white, fitted for the lowest mean ΔE2000. Then the 18 matrices of the
firmware (0x332888, scale 512, camera → linear sRGB) are scored on the same criterion.

  matrices_spectrales.py <camspec.txt>              matrices and ΔE2000 per illuminant
  matrices_spectrales.py <camspec.txt> --self-test
"""
import argparse
import pathlib
import struct
import sys

import numpy as np
import colour
from scipy.optimize import minimize

ICI = pathlib.Path(__file__).resolve().parent.parent
FIRMWARE = ICI / 'firmware' / 'BD400111.bin'
BASE = 0x40000
MATRICES = 0x332888
FORME = colour.SpectralShape(400, 720, 10)
XYZ_VERS_SRGB = colour.RGB_COLOURSPACES['sRGB'].matrix_XYZ_to_RGB
D65 = colour.CCS_ILLUMINANTS['CIE 1931 2 Degree Standard Observer']['D65']


def lire_camspec(chemin, nom='Nikon D40'):
    lignes = pathlib.Path(chemin).read_text().splitlines()
    i = [k for k, l in enumerate(lignes) if l.strip() == nom][0]
    return np.array([[float(v) for v in lignes[i + 1 + c].split()] for c in range(3)])  # 3 × 33


def matrices_firmware():
    b = FIRMWARE.read_bytes()
    o = MATRICES - BASE
    return [np.array(struct.unpack('>9h', b[o + 18 * n:o + 18 * n + 18])).reshape(3, 3) / 512 for n in range(18)]


def donnees(sens, illuminant):
    """Balanced camera RGB and XYZ D65 (white Y = 1) of the 24 patches."""
    cmf = colour.MSDS_CMFS['CIE 1931 2 Degree Standard Observer'].copy().align(FORME).values  # 33 × 3
    E = colour.SDS_ILLUMINANTS[illuminant].copy().align(FORME).values
    cc = colour.SDS_COLOURCHECKERS['ColorChecker N Ohta']
    R = np.array([sd.copy().align(FORME).values for sd in cc.values()])  # 24 × 33
    rgb = (R * E) @ sens.T
    rgb /= E @ sens.T  # perfect white = (1, 1, 1): equivalent to white balance
    xyz = (R * E) @ cmf / (E @ cmf[:, 1])
    blanc = E @ cmf / (E @ cmf[:, 1])
    xyz = colour.adaptation.chromatic_adaptation_VonKries(xyz, blanc, colour.xy_to_XYZ(D65), 'Bradford')
    return rgb, xyz, list(cc.keys())


def de2000(xyz_a, xyz_b):
    return colour.delta_E(colour.XYZ_to_Lab(xyz_a, D65), colour.XYZ_to_Lab(xyz_b, D65), method='CIE 2000')


def ajuster(rgb, xyz):
    """Camera → XYZ D65 matrix that sends (1,1,1) to D65 white, with the lowest mean ΔE2000."""
    w = colour.xy_to_XYZ(D65)
    m0 = np.linalg.lstsq(rgb, xyz, rcond=None)[0].T

    def mat(p):
        m = np.zeros((3, 3))
        m[:, :2] = p.reshape(3, 2)
        m[:, 2] = w - m[:, :2].sum(1)
        return m

    f = lambda p: de2000(rgb @ mat(p).T, xyz).mean()
    r = minimize(f, m0[:, :2].ravel(), method='Nelder-Mead', options={'maxiter': 20000, 'xatol': 1e-7, 'fatol': 1e-7})
    return mat(r.x)


def noter_srgb(m_srgb, rgb, xyz):
    """ΔE2000 of a camera → linear sRGB matrix (firmware convention)."""
    return de2000(rgb @ (np.linalg.inv(XYZ_VERS_SRGB) @ m_srgb).T, xyz)


def rapport(sens):
    fw = matrices_firmware()
    for ill in ('D65', 'D50', 'A'):
        rgb, xyz, noms = donnees(sens, ill)
        m = ajuster(rgb, xyz)
        ms = XYZ_VERS_SRGB @ m
        e = de2000(rgb @ m.T, xyz)
        print(f'— illuminant {ill}: camera → linear sRGB matrix (×512, rows = 512)')
        print('  ' + ' | '.join(' '.join(f'{v:6.0f}' for v in l) for l in ms * 512))
        print(f'  mean ΔE2000 {e.mean():.2f}, max {e.max():.2f} ({noms[int(e.argmax())]})')
        notes = sorted((noter_srgb(f, rgb, xyz).mean(), n) for n, f in enumerate(fw) if n < 6)
        print('  firmware matrices 0–5 (mode Ia, sRGB): ' + ', '.join(f'no. {n} {v:.2f}' for v, n in notes))
    return m


def self_test(chemin):
    sens = lire_camspec(chemin)
    assert sens.shape == (3, 33) and sens[1].max() == 1
    fw = matrices_firmware()
    assert all(abs(f.sum(1) - 1).max() < 0.01 for f in fw), 'rows ≠ 512'
    rgb, xyz, _ = donnees(sens, 'D65')
    assert abs(xyz[18][1] - 0.9).max() < 0.05  # white patch ≈ Y 0.9
    m = ajuster(rgb, xyz)
    assert de2000(rgb @ m.T, xyz).mean() < 3
    print('self-test OK')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('camspec')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test(a.camspec)
    rapport(lire_camspec(a.camspec))


if __name__ == '__main__':
    sys.exit(main())
