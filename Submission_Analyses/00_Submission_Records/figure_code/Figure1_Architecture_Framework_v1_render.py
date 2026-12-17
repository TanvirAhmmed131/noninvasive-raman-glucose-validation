"""Architecture_Framework_v3 (from v2 redesign 2): one left-to-right pipeline with a validation-split container.

Schematic only; no data are plotted. Design ideas only (nothing reused):
 - overall flow: data -> split container -> lightly filled model blocks -> output curves with a distance
   arrow and an arrow-type legend (author-supplied remote heart-rate figure; Yagis et al. 2021, Fig 1);
 - split cards: rows of samples coloured train/test (Vabalas et al. 2019, Fig 2) combined with person
   icons and cascading fold cards (Zhang et al. 2025, Fig 3d);
 - colours: purple training, green test, orange warnings (author-supplied pipeline example);
 - v3: X with labels attached row by row and split together (Raschka 2018, arXiv:1811.12808, Fig 2);
   output as a schematic paired estimation plot (Ho et al. 2018 bioRxiv 377978, Fig 1E; no data).
All content is from our Draft 08.
"""
import sys
from pathlib import Path
import numpy as np
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon, Arc, Circle, FancyBboxPatch

OUT = Path(sys.argv[1]); STEM = sys.argv[2]
OUT.mkdir(parents=True, exist_ok=True)
FONT = "Times New Roman"
mpl.rcParams.update({
    "font.family": FONT, "font.size": 8,
    "mathtext.fontset": "custom", "mathtext.rm": FONT, "mathtext.it": f"{FONT}:italic",
    "mathtext.bf": f"{FONT}:bold", "mathtext.sf": FONT, "mathtext.default": "it",
    "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none",
    "axes.unicode_minus": True, "savefig.facecolor": "white",
})
INK = "#1d1f26"; GREY = "#8c8f99"; UNUSED = "#d4d5db"; EDGE = "#5b5e6b"
TRAIN = "#7571B3"; TEST = "#1F9F78"; NOTE = "#D96227"
F_PRE = "#DCE6F5"; F_REG = "#FBE3CC"; F_CV = "#E7E5F3"
MATH = 11.5

W, H, YB = 189.0, 107.5, -6.5
fig = plt.figure(figsize=(W / 25.4, (H - YB) / 25.4))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(YB, H); ax.axis("off")


def T(x, y, s, size=8, ha="center", va="center", color=INK, z=8, **k):
    return ax.text(x, y, s, fontsize=size, ha=ha, va=va, color=color, zorder=z, **k)


def head(tip, frm, color=INK, hl=1.7, hw=1.25, z=7):
    tx, ty = tip; fx, fy = frm
    dx, dy = tx - fx, ty - fy; n = (dx * dx + dy * dy) ** 0.5; ux, uy = dx / n, dy / n
    bx, by = tx - ux * hl, ty - uy * hl; px, py = -uy * hw / 2, ux * hw / 2
    ax.add_patch(Polygon([(tx, ty), (bx + px, by + py), (bx - px, by - py)], closed=True, fc=color, ec=color, lw=0.3, zorder=z))
    return bx, by


def arrow(pts, color=INK, lw=0.9, dot=False, dashed=False, both=False):
    pts = [tuple(p) for p in pts]
    if dot:
        ax.plot([pts[0][0]], [pts[0][1]], "o", ms=3.4, color=color, zorder=7)
    bx, by = head(pts[-1], pts[-2], color)
    body = pts[:-1] + [(bx, by)]
    if both:
        sx, sy = head(pts[0], pts[1], color)
        body = [(sx, sy)] + body[1:]
    xs, ys = zip(*body)
    ax.plot(xs, ys, color=color, lw=lw, zorder=6, ls=(0, (2.2, 1.6)) if dashed else "-",
            solid_joinstyle="miter", solid_capstyle="butt", dash_capstyle="butt")


def block(x0, y0, w, h, fc, label=None):
    ax.add_patch(Rectangle((x0, y0), w, h, fc=fc, ec=INK, lw=0.8, zorder=3))
    if label:
        T(x0 + w / 2, y0 + h + 2.4, label, size=8.5)


def spectrum(x0, y0, w, h, color=INK, lw=0.55, z=6, noise=0.0, seed=0):
    t = np.linspace(0, 1, 160)
    s = 0.18 + 0.25 * t + 0.55 * np.exp(-((t - 0.32) / 0.035) ** 2) + 0.35 * np.exp(-((t - 0.55) / 0.05) ** 2) \
        + 0.7 * np.exp(-((t - 0.78) / 0.03) ** 2)
    if noise:
        s = s + noise * np.random.default_rng(seed).standard_normal(t.size)
    ax.plot(x0 + t * w, y0 + s / 1.15 * h, color=color, lw=lw, zorder=z, solid_joinstyle="round")


def slab_stack(x0, y0, w, h, n, d, curve=True, fc="white"):
    """Stack of frames receding up-right; the front frame carries a spectrum."""
    for i in reversed(range(n)):
        ax.add_patch(Rectangle((x0 + i * d, y0 + i * d), w, h, fc=fc, ec=EDGE, lw=0.6, zorder=4 + (n - i) * 0.01))
    if curve:
        spectrum(x0 + 0.9, y0 + 1.0, w - 1.8, h - 2.4, z=5)


def person(x, yc, color, s=1.0, z=7):
    ax.add_patch(Circle((x, yc + 1.05 * s), 0.72 * s, fc=color, ec="none", zorder=z))
    ax.add_patch(FancyBboxPatch((x - 1.05 * s, yc - 1.55 * s), 2.1 * s, 1.75 * s,
                                boxstyle=f"round,pad=0,rounding_size={0.7 * s}", fc=color, ec="none", zorder=z))


def lock(x, y, s=0.72, color=INK):
    ax.add_patch(Rectangle((x - 1.5 * s, y - 1.2 * s), 3.0 * s, 2.4 * s, fc=color, zorder=9))
    ax.add_patch(Arc((x, y + 1.2 * s), 2.0 * s, 2.6 * s, theta1=0, theta2=180, color=color, lw=0.9, zorder=9))


# =============================================================== 1. Raman spectra (input)
NR = 9
XX0, XW, XY0, XH = 4.0, 12.8, 60.0, 25.2
RH = XH / NR
TOPX = XY0 + XH
XC = (XX0 + 18.0 + 2 * 2.9 + 2.2) / 2
T(XC, TOPX + 6.6, "Raman spectra", size=8.5)
ax.add_patch(Rectangle((XX0, XY0), XW, XH, fc="white", ec=INK, lw=0.7, zorder=4))
for r in range(NR):
    y0r = TOPX - (r + 1) * RH
    if r:
        ax.plot([XX0, XX0 + XW], [y0r + RH] * 2, color=UNUSED, lw=0.35, zorder=4.2)
    spectrum(XX0 + 0.6, y0r + 0.35, XW - 1.2, RH - 0.75, lw=0.4, noise=0.012, seed=r)
PAT = ["#F2D08A", "#A9C7E8", "#E8B4C8"]          # one colour per patient (illustrative)
YV = [0.25, 0.55, 0.80, 0.35, 0.15, 0.65, 0.90, 0.45, 0.30]
for i, v in enumerate("ygd"):
    vx = 18.0 + i * 2.9
    for r in range(NR):
        y0r = TOPX - (r + 1) * RH
        if v == "y":
            fc = mpl.colormaps["Greys"](0.12 + 0.6 * YV[r])
        elif v == "g":
            fc = PAT[r // 3]
        else:
            fc = mpl.colormaps["Greys"](0.12 + 0.22 * (r % 3))
        ax.add_patch(Rectangle((vx, y0r), 2.2, RH, fc=fc, ec="white", lw=0.3, zorder=4))
    ax.add_patch(Rectangle((vx, XY0), 2.2, XH, fc="none", ec=INK, lw=0.6, zorder=4.5))
    T(vx + 1.1, TOPX + 2.4, rf"$\mathbf{{{v}}}$", size=MATH)
T(XX0 + XW / 2, TOPX + 2.4, r"$\mathbf{X}$", size=MATH)
T(2.0, XY0 + XH / 2, "4,341 spectra", size=8, rotation=90)
ax.plot([XX0, XX0, XX0 + XW, XX0 + XW], [XY0 - 0.9, XY0 - 1.6, XY0 - 1.6, XY0 - 0.9], color=INK, lw=0.5, zorder=5)
ax.plot([XX0 + XW / 2] * 2, [XY0 - 1.6, XY0 - 2.2], color=INK, lw=0.5, zorder=5)
T(XC, XY0 - 4.1, "940 wavenumbers", size=8)
T(XC, XY0 - 7.6, "external: 353 × 789", size=8)
T(XC, XY0 - 11.1, "separate fits, no C", size=8)

# =============================================================== 2. Outer validation split (container)
BX0, BX1, BY0, BY1 = 33.0, 96.5, 3.0, 102.5
ax.add_patch(Rectangle((BX0, BY0), BX1 - BX0, BY1 - BY0, fc="white", ec=GREY, lw=0.8, ls=(0, (3, 2)), zorder=2))
T((BX0 + BX1) / 2, 105.3, "Outer validation split", size=8.5)
arrow([(18.0 + 2 * 2.9 + 2.2, XY0 + XH / 2), (BX0, XY0 + XH / 2)])

CW, CH = 45.0, 20.0
CX = 36.0
NCELL, CS, CP = 10, 3.1, 3.6
B_TEST = {0: {2, 7}, 1: {0, 5}, 2: {3, 8}, 3: {1, 6}, 4: {4, 9}}   # 2 of 10 spectra per patient (illustrative)


def card(y0, kind):
    if kind in ("A", "B"):                      # cascading outer folds
        for k in (2, 1):
            ax.add_patch(Rectangle((CX + 1.5 * k, y0 + 1.5 * k), CW, CH, fc="white", ec=GREY, lw=0.6, zorder=3))
    ax.add_patch(Rectangle((CX, y0), CW, CH, fc="white", ec=INK, lw=0.7, zorder=3.5))
    for r in range(5):
        yc = y0 + CH - 2.5 - r * 3.75
        if kind == "A":
            col = TEST if r == 2 else TRAIN
            person(CX + 3.0, yc, col, s=0.82)
            cols = [col] * NCELL
        elif kind == "B":
            person(CX + 3.0, yc, EDGE, s=0.82)
            cols = [TEST if j in B_TEST[r] else TRAIN for j in range(NCELL)]
        else:
            person(CX + 3.0, yc, EDGE, s=0.82)
            cols = [TRAIN] * 7 + [UNUSED] + [TEST] * 2
        for j, c in enumerate(cols):
            ax.add_patch(Rectangle((CX + 6.2 + j * CP, yc - 1.3), CS, 2.6, fc=c, ec="none", zorder=4))


PANELS = [("A", 73.5, "A / EXT-PD: participant-disjoint", None),
          ("B", 40.0, "B / EXT-SL: spectrum-level split", "leakage stress test"),
          ("C", 6.5, "C: later observed days, per patient", "not unseen patients")]
for kind, y0, title, note in PANELS:
    card(y0, kind)
    T(CX, y0 + (29.6 if note else 26.6), title, size=8.5, ha="left")
    if note:
        T(CX, y0 + 26.1, note, size=8, ha="left", color=NOTE)
y0c = 6.5
T(CX + 6.2 + 3.5 * CP - (CP - CS) / 2, y0c + 22.0, "first 25", size=8, color=TRAIN)
T(CX + 6.2 + 9.0 * CP - (CP - CS) / 2, y0c + 22.0, "last 5", size=8, color=TEST)

# =============================================================== 3. Model: fit on training rows, apply frozen to test rows
PX0, PW, PY0, PH = 103.5, 24.0, 49.0, 22.0
RX0, RW = 143.5, 17.0
block(PX0, PY0, PW, PH, F_PRE, "Preprocessing")
T(PX0 + PW / 2, PY0 + 19.0, r"$\phi_{\psi}(\mathbf{X})$", size=MATH)
T(PX0 + 1.2, 63.8, "fit", size=8, ha="left")
spectrum(PX0 + 1.6, 58.4, 8.6, 3.2, lw=0.45, noise=0.04, seed=3)
ax.add_patch(Rectangle((PX0 + 4.6, 58.0), 1.9, 4.2, fc="#aeb3c2", ec="none", alpha=0.55, zorder=5.5))
arrow([(PX0 + 10.9, 60.0), (PX0 + 13.5, 60.0)], lw=0.6)
spectrum(PX0 + 14.0, 58.4, 8.4, 3.2, lw=0.5)
T(PX0 + 1.2, 56.2, "apply (frozen)", size=8, ha="left")
T(PX0 + PW / 2, PY0 + 2.3, "SG, where used", size=8)

# X rows leave the split container: training (purple) is fitted, test (green) is only transformed
arrow([(BX1, 63.8), (PX0, 63.8)], color=TRAIN, lw=1.1)
arrow([(BX1, 56.2), (PX0, 56.2)], color=TEST, lw=1.1)
T((BX1 + PX0) / 2 + 0.4, 66.5, r"$\mathbf{X}_{\mathrm{tr}}$", size=MATH, color=TRAIN)
T((BX1 + PX0) / 2 + 0.4, 58.9, r"$\mathbf{X}_{\mathrm{te}}$", size=MATH, color=TEST)

# preprocessed spectra
arrow([(PX0 + PW, 60.0), (131.0, 60.0)])
slab_stack(131.0, 55.0, 7.0, 9.0, 4, 0.9, curve=False, fc="#f3f6fb")
spectrum(131.6, 55.8, 5.8, 6.2, lw=0.45, z=5)
T(134.5, 51.6, r"$\tilde{\mathbf{X}}$", size=MATH)
arrow([(140.7, 60.0), (RX0, 60.0)])

block(RX0, PY0, RW, PH, F_REG, "Regressor")
T(RX0 + RW / 2, PY0 + PH / 2, r"$f_{\theta}(\tilde{\mathbf{X}})$", size=MATH)

# y rows: training references go to fitting only; held-out references join only after predictions are locked
YTR, YTE = 79.0, 86.0
XYTR = RX0 + RW - 1.0
arrow([(BX1, YTR), (XYTR, YTR), (XYTR, PY0 + PH)], color=TRAIN, lw=1.1)
T(BX1 + 4.6, YTR + 2.4, r"$\mathbf{y}_{\mathrm{tr}}$", size=MATH, color=TRAIN)
T(128.0, YTR + 2.2, "training only", size=8)
EY0, EY1 = 54.5, 68.3
EX0, EX1 = 176.7 - 6.9, 176.7 + 6.9
XYTE = (EX0 + EX1) / 2
arrow([(BX1, YTE), (XYTE, YTE), (XYTE, EY1)], color=TEST, lw=1.1)
T(BX1 + 4.6, YTE + 2.4, r"$\mathbf{y}_{\mathrm{te}}$", size=MATH, color=TEST)
T(137.0, YTE + 2.2, "scoring only, after lock", size=8)

# inner CV on training rows only; selection feeds back
CVX0, CVX1, CVY0, CVY1 = 105.0, 158.0, 24.0, 37.0
block(CVX0, CVY0, CVX1 - CVX0, CVY1 - CVY0, F_CV)
T((CVX0 + CVX1) / 2, 33.4, "Inner CV → refit", size=9)
T((CVX0 + CVX1) / 2, 28.0, "4 folds (C: 10 day-blocks)", size=8)
arrow([(BX1, 30.5), (CVX0, 30.5)], color=TRAIN, lw=1.1)
arrow([(PX0 + PW / 2, CVY1), (PX0 + PW / 2, PY0)], dashed=True)
T(PX0 + PW / 2 + 1.4, (CVY1 + PY0) / 2 + 1.8, "pipeline choice", size=8, ha="left")
T(PX0 + PW / 2 + 1.4, (CVY1 + PY0) / 2 - 1.8, "(not C)", size=8, ha="left")
arrow([(RX0 + RW / 2, CVY1), (RX0 + RW / 2, PY0)], dashed=True)
T(RX0 + RW / 2 - 1.4, (CVY1 + PY0) / 2, "settings", size=8, ha="right")

# =============================================================== 4. Evaluation (locked predictions vs references)
arrow([(RX0 + RW, 60.0), (EX0, 60.0)])
lock(165.2, 63.4)
ax.plot([EX0, EX0, EX1], [EY1, EY0, EY0], color=INK, lw=0.6, zorder=5)
ax.plot([EX0, EX1], [EY0, EY1], color=GREY, lw=0.6, zorder=4)          # identity line
PTS = [(0.18, 0.30), (0.30, 0.24), (0.38, 0.47), (0.50, 0.42), (0.57, 0.63),
       (0.66, 0.55), (0.74, 0.80), (0.83, 0.70), (0.45, 0.56), (0.88, 0.92)]   # illustrative
for u, v in PTS:
    ax.plot([EX0 + u * (EX1 - EX0)], [EY0 + v * (EY1 - EY0)], "o", ms=2.6, color=TEST, zorder=6)
T(EX1 - 0.4, EY0 - 2.6, r"$\mathbf{y}$", size=MATH)
T(EX0 - 2.2, EY1 - 1.2, r"$\hat{\mathbf{y}}$", size=MATH)

# patient-balanced endpoints (Draft 08 Eqs. 14-15): a_p, v_p = patient MAE, MSE
arrow([(XYTE, EY0), (XYTE, 48.0)])
def tseq(xc, y, parts, gap=0.25):
    """Place text/math parts left to right, measured, centred at xc; returns (x0, x1) in mm."""
    fig.canvas.draw(); rr = fig.canvas.get_renderer(); inv = ax.transData.inverted()
    objs, widths = [], []
    for txt, size, dy in parts:
        o = ax.text(0, y + dy, txt, fontsize=size, ha="left", va="center", color=INK, zorder=8)
        e = o.get_window_extent(rr); (u0, _), (u1, _) = inv.transform([(e.x0, 0), (e.x1, 0)])
        objs.append(o); widths.append(u1 - u0)
    total = sum(widths) + gap * (len(parts) - 1)
    x = xc - total / 2
    for o, w in zip(objs, widths):
        o.set_x(x); x += w + gap
    return xc - total / 2, xc + total / 2


T(XYTE - 2.0, 45.4, "PB-MAE, PB-RMSE", size=8.5)
T(XYTE - 2.0, 41.8, "patients weighted equally", size=8)

# schematic paired estimation plot (illustrative only; not data)
arrow([(XYTE, 39.4), (XYTE, 22.4)])
YA = [17.5, 20.1, 15.3, 20.9, 18.7, 16.5]
YBv = [12.0, 13.8, 16.4, 14.4, 12.9, 17.3]       # two illustrated patients rise: no per-patient claim
JA = [-1.0, 0.7, -0.5, 1.0, -0.2, 0.4]
JB = [0.5, -0.8, 0.9, 0.2, -0.4, -1.0]
XA, XBc = 146.0, 158.0
ax.plot([141.0, 141.0], [6.0, 22.0], color=INK, lw=0.6, zorder=5)
for a, b, ja, jb in zip(YA, YBv, JA, JB):
    ax.plot([XA + ja, XBc + jb], [a, b], color="#c4c6cd", lw=0.5, zorder=4)
for a, b, ja, jb in zip(YA, YBv, JA, JB):
    ax.plot([XA + ja], [a], "o", ms=3.6, mfc="white", mec=INK, mew=0.7, zorder=6)
    ax.plot([XBc + jb], [b], "o", ms=3.6, mfc="white", mec=NOTE, mew=0.7, zorder=6)
mA, mB = float(np.mean(YA)), float(np.mean(YBv))
for m, x0 in ((mA, XA + 2.0), (mB, XBc + 2.0)):
    ax.plot([x0, 185.6], [m, m], color=GREY, lw=0.45, zorder=3)
yy = np.linspace(mA - 2.4, mA + 2.4, 80)
dens = np.exp(-0.5 * ((yy - mA) / 0.9) ** 2)
ax.fill_betweenx(yy, XYTE + 0.7, XYTE + 0.7 + 5.0 * dens, color="#c9cbd2", lw=0, zorder=4)
ax.plot([XYTE, XYTE], [mA - 1.6, mA + 1.6], color=INK, lw=1.1, zorder=6)
ax.plot([XYTE], [mA], "o", ms=4.0, color=INK, zorder=7)
ax.plot([185.6, 185.6], [mB, mA + 2.8], color=INK, lw=0.6, zorder=5)
ax.plot([185.6, 186.4], [mB, mB], color=INK, lw=0.6, zorder=5)
T(187.2, mB, "0", size=8, ha="left")
T(142.4, 7.4, "schematic, not data", size=8, ha="left", color=GREY)
T(XA, 2.9, "A", size=8.5); T(XA, -0.6, "EXT-PD", size=8)
T(XBc, 2.9, "B", size=8.5, color=NOTE); T(XBc, -0.6, "EXT-SL", size=8, color=NOTE)
T(XYTE, 2.9, "A − B", size=8.5); T(XYTE, -0.6, "EXT-PD − EXT-SL", size=8)
T((141.0 + 185.6) / 2, -4.6, "95% CI: paired patient bootstrap", size=8)

# =============================================================== legend (bottom left)
LX0, LY1 = 1.0, 38.0
ax.add_patch(Rectangle((LX0, 4.0), 29.0, LY1 - 4.0, fc="white", ec=INK, lw=0.6, zorder=3))
items = [("sw", TRAIN, "Training"), ("sw", TEST, "Test"), ("sw", UNUSED, "Not used"),
         ("ar", False, "Data flow"), ("ar", True, "Selection"), ("lk", None, "Locked")]
for i, (kind, val, lab) in enumerate(items):
    yy = LY1 - 4.3 - i * 5.3
    if kind == "sw":
        ax.add_patch(Rectangle((LX0 + 2.0, yy - 1.4), 4.0, 2.8, fc=val, ec="none", zorder=4))
    elif kind == "ar":
        arrow([(LX0 + 1.8, yy), (LX0 + 8.0, yy)], lw=0.8, dashed=val)
    else:
        lock(LX0 + 4.0, yy - 0.2)
    T(LX0 + 10.0, yy, lab, size=8, ha="left")

fig.canvas.draw()
_r = fig.canvas.get_renderer()
_bb = [(t.get_text(), t.get_window_extent(_r)) for t in ax.texts if t.get_text().strip()]
_hits = 0
for _i in range(len(_bb)):
    for _j in range(_i + 1, len(_bb)):
        a, b = _bb[_i][1], _bb[_j][1]
        if a.x0 < b.x1 - 1 and b.x0 < a.x1 - 1 and a.y0 < b.y1 - 1 and b.y0 < a.y1 - 1:
            print("TEXT OVERLAP:", repr(_bb[_i][0]), repr(_bb[_j][0])); _hits += 1
print("text overlaps:", _hits)
_inv = ax.transData.inverted()
for _t, _b in _bb:
    (x0, y0), (x1, y1) = _inv.transform([(_b.x0, _b.y0), (_b.x1, _b.y1)])
    if x0 < 0 or x1 > W:
        print("TEXT OUTSIDE CANVAS:", repr(_t), round(x0, 1), round(x1, 1))
    if 33.0 < x0 < 96.5 and x1 > 96.0 and y0 < 102.5:
        print("TEXT CROSSES CONTAINER EDGE:", repr(_t), round(x1, 1))
for ext in ("pdf", "svg", "png"):
    fig.savefig(OUT / f"{STEM}.{ext}", dpi=600, bbox_inches="tight", pad_inches=0.02)
print("saved")
