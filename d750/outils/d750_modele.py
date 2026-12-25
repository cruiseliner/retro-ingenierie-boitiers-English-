#!/usr/bin/env python3
"""Model of the D750's JPEG processing, measured on the calibration sessions (blocks from d750_blocs.py).

Input of the model: x = sensor RGB, black subtracted, as a fraction of full scale, the shot's white balance
applied (green = 1). Output: sRGB code 0..1 of the JPEG. Building blocks, all fitted by robust least squares in CIELAB:
- vignetting corrected by the camera (vignette control): radial gain V(r) = 1 + a r² + b r⁴ on x;
- 3 × 3 matrix M (rows summing to 1: a neutral stays neutral);
- curve T, increasing, the same on R, G, B (a curve on luminance alone does clearly less well, report §2.1);
- chroma stage in the CbCr plane (BT.601, after the curve): gain and rotation that depend on hue
  (Fourier series of order 2), like the D40's sector stage.

Functions used by d750_analyse.py; no access to the camera.
"""
import numpy as np

# --- color ---------------------------------------------------------------------------------------------------
M709 = np.array([[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750], [0.0193339, 0.1191920, 0.9503041]])
BLANC = M709.sum(1)


def eotf(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((np.clip(c, 0, None) + 0.055) / 1.055) ** 2.4)


def oetf(v):
    v = np.asarray(v, float)
    return np.where(v <= 0.0031308, 12.92 * v, 1.055 * np.clip(v, 0, None) ** (1 / 2.4) - 0.055)


def xyz_lab(xyz):
    t = np.asarray(xyz, float) / BLANC
    f = np.where(t > 216 / 24389, np.cbrt(np.clip(t, 0, None)), (24389 / 27 * t + 16) / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def lab_xyz(lab):
    lab = np.asarray(lab, float)
    fy = (lab[..., 0] + 16) / 116
    f = np.stack([fy + lab[..., 1] / 500, fy, fy - lab[..., 2] / 200], -1)
    t = np.where(f > 6 / 29, f ** 3, (116 * f - 16) / (24389 / 27))
    return t * BLANC


def code_lab(code):
    """sRGB code (0..1) → CIELAB D65."""
    return xyz_lab(eotf(code) @ M709.T)


def lab_code(lab):
    return oetf(lab_xyz(lab) @ np.linalg.inv(M709).T)


def de2000(a, b):
    import colour
    return colour.delta_E(a, b, method='CIE 2000')


def stats(e):
    e = np.asarray(e)
    return {'mediane': round(float(np.median(e)), 2), 'p90': round(float(np.percentile(e, 90)), 2)}


# --- YCbCr (BT.601, on the codes) ---------------------------------------------------------------------------
YCC = np.array([[0.299, 0.587, 0.114], [-0.168736, -0.331264, 0.5], [0.5, -0.418688, -0.081312]])
YCC_INV = np.linalg.inv(YCC)


# --- increasing curve ---------------------------------------------------------------------------------------
NOEUDS = np.geomspace(2e-4, 2.5, 28)


def courbe_valeurs(p):
    """28 free parameters → increasing values at the nodes (the first set by p[0])."""
    return np.cumsum(np.exp(p))


def courbe(p, x):
    y = courbe_valeurs(p)
    lx = np.log(np.clip(x, 1e-6, None))
    ln = np.log(NOEUDS)
    out = np.interp(lx, ln, y)
    # below the first node: straight line towards 0 in linear
    bas = x < NOEUDS[0]
    return np.where(bas, y[0] * np.clip(x, 0, None) / NOEUDS[0], out)


def courbe_init(T=None):
    """Starting parameters: the sRGB curve (or a given function T), at the nodes."""
    y = oetf(np.clip(NOEUDS * 2.5, 0, 1)) if T is None else T(NOEUDS)
    y = np.maximum.accumulate(np.maximum(y, 1e-4))
    d = np.diff(np.r_[0, y])
    return np.log(np.maximum(d, 1e-5))


# --- chroma stage -------------------------------------------------------------------------------------------
ORDRE = 2


def etage(q, code):
    """q = [gain0, cos1, sin1, cos2, sin2 (gain), rot0, cos1, sin1, cos2, sin2 (rotation, rad)]; acts on CbCr."""
    ycc = code @ YCC.T
    h = np.arctan2(ycc[..., 2], ycc[..., 1])
    base = lambda c: c[0] + sum(c[2 * k - 1] * np.cos(k * h) + c[2 * k] * np.sin(k * h) for k in range(1, ORDRE + 1))
    n = 2 * ORDRE + 1
    g = np.exp(base(q[:n]))
    r = base(q[n:2 * n])
    cb, cr = ycc[..., 1], ycc[..., 2]
    c, s = np.cos(r), np.sin(r)
    ycc = np.stack([ycc[..., 0], g * (c * cb - s * cr), g * (s * cb + c * cr)], -1)
    return ycc @ YCC_INV.T


ETAGE_NEUTRE = np.zeros(2 * (2 * ORDRE + 1))


# --- matrix with rows summing to 1 ------------------------------------------------------------------------
def matrice(m6):
    """6 off-diagonal parameters → 3 × 3, rows summing to 1."""
    M = np.zeros((3, 3))
    M[0, 1], M[0, 2], M[1, 0], M[1, 2], M[2, 0], M[2, 1] = m6
    M[np.diag_indices(3)] = 1 - M.sum(1)
    return M


def vignetage(v, r):
    return 1 + v[0] * r ** 2 + v[1] * r ** 4
