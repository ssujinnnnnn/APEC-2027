"""Layout mock-ups for the APEC 2027 experimental figures (synthetic shapes, not measured data).

Run:  python make_layout_mockups.py   -> writes PNG files next to this script.
Sizes are the intended printed sizes (IEEE two-column conference format).
"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
CM = 1 / 2.54
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 8, "mathtext.fontset": "stix",
                     "axes.linewidth": 0.6, "xtick.direction": "out", "ytick.direction": "out"})
# palette shared with Fig. 2 (Visio)
C_VO, C_G1, C_G5, C_IS = "#E46C0A", "#C0399B", "#3B4BA8", "#2E7D32"
C_DON, C_DOFF, C_REV, C_REVF, C_BODY, C_BODYF = "#C00000", "#31859B", "#EA700D", "#FBD5B5", "#4BACC6", "#CAE6EE"
C_ACC = "#7E649E"


def clean(ax, xlabel=None, ylabel=None):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    if xlabel: ax.set_xlabel(xlabel)
    if ylabel: ax.set_ylabel(ylabel)


def dim(fig, text):
    fig.text(0.005, 0.005, text, ha="left", va="bottom", fontsize=6, color="0.45")


# ---------------------------------------------------------------- Fig. A : overall process (190 V)
def fig_overall(fname, width_cm, height_cm, title):
    fig = plt.figure(figsize=(width_cm * CM, height_cm * CM))
    gs = fig.add_gridspec(3, 1, height_ratios=[1.25, 1.0, 0.35], hspace=0.12, left=0.075, right=0.985, top=0.9, bottom=0.17)
    t = np.linspace(-1, 9, 4000)
    steps = [(0.0, "off", True), (0.55, "on", True), (1.1, "off", True), (1.65, "on", True), (2.2, "off", False),
             (2.75, "on", True), (3.3, "off", False), (3.85, "on", True), (4.4, "off", False), (4.95, "on", False)]
    rng = np.random.default_rng(1)
    vo = 24 + 0.03 * rng.standard_normal(t.size)
    don, doff = np.full(t.size, 700.0), np.full(t.size, 700.0)
    d = {"on": 700, "off": 700}
    for ts, var, acc in steps:
        m = t >= ts
        d[var] -= 100
        (don if var == "on" else doff)[m] = d[var]
        bump = (0.12 if acc else -0.18) * np.exp(-np.clip(t - ts, 0, None) / 0.35) * (t >= ts) * np.clip((t - ts) / 0.12, 0, 1)
        vo += bump
        if not acc:
            d[var] += 100
            mr = t >= ts + 0.25
            (don if var == "on" else doff)[mr] = d[var]
    ax1 = fig.add_subplot(gs[0]); ax2 = fig.add_subplot(gs[1], sharex=ax1); ax3 = fig.add_subplot(gs[2], sharex=ax1)
    ax1.plot(t, vo, color=C_VO, lw=0.6)
    ax1.annotate("", xy=(6.6, 24.48), xytext=(6.6, 23.52), arrowprops=dict(arrowstyle="<->", lw=0.6))
    ax1.text(6.7, 24.38, r"$<\pm$2%", va="center")
    ax1.set_ylim(23.4, 24.6); ax1.set_yticks([23.5, 24, 24.5]); clean(ax1, ylabel=r"$v_o$ [V]")
    ax1.tick_params(labelbottom=False)
    ax2.step(t, don, where="post", color=C_DON, lw=1.0, label=r"$d_{on}$")
    ax2.step(t, doff, where="post", color=C_DOFF, lw=1.0, label=r"$d_{off}$")
    ax2.set_ylim(-50, 780); ax2.set_yticks([0, 300, 600]); clean(ax2, ylabel="[ns]"); ax2.tick_params(labelbottom=False)
    ax2.text(-0.9, 640, r"$d_{on}$", color=C_DON); ax2.text(-0.9, 470, r"$d_{off}$", color=C_DOFF)
    for ts, var, acc in steps:
        ax3.plot(ts + 0.12, 0.5, marker="o" if acc else "x", ms=3.5 if acc else 4.5, color=C_ACC if acc else C_REV,
                 mfc=C_ACC if acc else "none", mew=1.0)
    ax3.set_ylim(0, 1); ax3.set_yticks([]); ax3.spines["left"].set_visible(False); clean(ax3, xlabel="Time [ms]")
    ax3.text(-0.95, 0.5, "Decision", va="center", fontsize=7)
    ax3.text(5.9, 0.5, "●  maintained ($Q\\geq0$)     ×  restored ($Q<0$)", va="center", fontsize=6.5)
    for lab, x in (("B(a)", 2.2), ("B(b)", 2.75), ("B(c)", 7.5)):
        for a in (ax1, ax2, ax3):
            a.axvline(x, color="0.55", lw=0.5, ls=":")
        ax1.text(x, 24.62, lab, ha="center", fontsize=7, color="0.35")
    ax2.annotate("", xy=(5.3, 730), xytext=(0, 730), arrowprops=dict(arrowstyle="<->", lw=0.6))
    ax2.text(2.65, 745, "Adjustment time", ha="center", fontsize=7)
    ax1.set_xlim(-1, 9)
    fig.suptitle(title, fontsize=8, y=0.995)
    dim(fig, f"printed size {width_cm} cm x {height_cm} cm   (mock-up, synthetic shapes)")
    fig.savefig(os.path.join(HERE, fname), dpi=300); plt.close(fig)


# ---------------------------------------------------------------- Fig. B : zoomed waveforms (190 V)
def sr_wave(t, Ts, on, off, rev):
    """synthetic gate/current shapes for one SR, times in us"""
    ph = np.mod(t, Ts)
    c0, c1 = 0.25 * Ts, 0.70 * Ts                     # current conduction interval
    i = np.where((ph > c0) & (ph < c1), 9 * np.clip(np.sin(np.pi * (ph - c0) / (c1 - c0)), 0, None) ** 0.9, 0.0)
    g_on, g_off = c0 + on, c1 - off
    g = ((ph > g_on) & (ph < g_off)).astype(float)
    if rev:                                           # gate stays on after zero crossing
        g = ((ph > g_on) & (ph < c1 + 0.12 * Ts)).astype(float)
        i = np.where((ph >= c1) & (ph < c1 + 0.12 * Ts), -1.6 * (ph - c1) / (0.12 * Ts), i)
    g1 = (ph < 0.5 * Ts).astype(float)
    return g1, g, i, (g_on, g_off, c0, c1)


def zoom_panel(ax, kind):
    Ts = 5.2; t = np.linspace(0, 2 * Ts, 3000)
    if kind == "rev":
        g1, g5, i5, (a, b, c0, c1) = sr_wave(t, Ts, 0.15, 0.1, True)
        title, col, lab = "(a) After decreasing $d_{off}$: reverse current, restored", C_REVF, "Reverse"
        spans = [(c1, c1 + 0.12 * Ts)]
    elif kind == "body":
        g1, g5, i5, (a, b, c0, c1) = sr_wave(t, Ts, 0.15, 0.2, False)
        title, col, lab = "(b) After decreasing $d_{on}$: body-diode conduction reduced, maintained", C_BODYF, "Body diode"
        spans = [(c0, c0 + 0.15), (c1 - 0.2, c1)]
    else:
        g1, g5, i5, (a, b, c0, c1) = sr_wave(t, Ts, 0.0, 0.12, False)
        title, col, lab = "(c) Initial (gray) and final (black) timings", None, ""
        spans = []
    for k in range(2):
        for s0, s1 in spans:
            ax.add_patch(Rectangle((s0 + k * Ts, -2.2), s1 - s0, 34, color=col, lw=0, zorder=0))
    ax.plot(t, 22 + 6 * g1, color=C_G1, lw=0.8)
    if kind == "final":
        _, g0, _, _ = sr_wave(t, Ts, 0.7, 0.7, False)
        ax.plot(t, 12 + 6 * g0, color="0.65", lw=0.9)
    ax.plot(t, 12 + 6 * g5, color=C_G5 if kind != "final" else "k", lw=0.9)
    ax.plot(t, i5, color=C_IS, lw=0.9)
    ax.axhline(0, color="0.6", lw=0.4)
    ax.text(-0.15, 25, r"$v_{G1}$", ha="right", va="center", color=C_G1, fontsize=7)
    ax.text(-0.15, 15, r"$v_{G5}$", ha="right", va="center", color=C_G5, fontsize=7)
    ax.text(-0.15, 3, r"$i_{S5}$", ha="right", va="center", color=C_IS, fontsize=7)
    if lab:
        ax.text(spans[-1][0] + Ts - 0.1, 5.0, lab, ha="right", color=C_REV if kind == "rev" else C_BODY, fontsize=7, style="italic")
    ax.set_xlim(0, 2 * Ts); ax.set_ylim(-2.5, 30); ax.set_yticks([])
    ax.spines["left"].set_visible(False); clean(ax)
    ax.set_title(title, fontsize=7.5, loc="left", pad=2)


def fig_zoom(fname):
    w, h = 8.8, 9.0
    fig, axs = plt.subplots(3, 1, figsize=(w * CM, h * CM), sharex=True)
    fig.subplots_adjust(left=0.1, right=0.98, top=0.9, bottom=0.1, hspace=0.42)
    for ax, k in zip(axs, ("rev", "body", "final")):
        zoom_panel(ax, k)
    axs[-1].set_xlabel(r"Time [$\mu$s]  (1 $\mu$s/div)")
    fig.suptitle(f"Fig. B  Zoomed waveforms at 190 V  ({w} cm x {h} cm, one column)", fontsize=8, y=0.995)
    fig.savefig(os.path.join(HERE, fname), dpi=300); plt.close(fig)


# ---------------------------------------------------------------- Fig. C : 180 V compact
def fig_180(fname):
    w, h = 8.8, 6.2
    fig = plt.figure(figsize=(w * CM, h * CM))
    gs = fig.add_gridspec(2, 1, height_ratios=[1.0, 0.85], hspace=0.55, left=0.12, right=0.98, top=0.88, bottom=0.12)
    ax = fig.add_subplot(gs[0])
    t = np.linspace(-1, 9, 2000); rng = np.random.default_rng(3)
    ax.plot(t, 24 + 0.03 * rng.standard_normal(t.size) + 0.1 * np.sin(t), color=C_VO, lw=0.6)
    ax.set_ylim(23.4, 24.6); clean(ax, xlabel="Time [ms]", ylabel=r"$v_o$ [V]")
    ax.set_title("(a) Overall process at 180 V (same layout as Fig. A, compact)", fontsize=7.5, loc="left", pad=2)
    ax2 = fig.add_subplot(gs[1]); zoom_panel(ax2, "final")
    ax2.set_title("(b) Final timings at 180 V", fontsize=7.5, loc="left", pad=2)
    ax2.set_xlabel(r"Time [$\mu$s]")
    fig.suptitle(f"Fig. C  Results at 180 V  ({w} cm x {h} cm, one column)", fontsize=8, y=0.995)
    fig.savefig(os.path.join(HERE, fname), dpi=300); plt.close(fig)


# ---------------------------------------------------------------- page overview
def page_overview(fname):
    W, H = 21.6, 27.9                       # US letter [cm]
    L, colw, gap = 1.9, 8.89, 0.42
    top, bot = H - 1.9, 1.9
    xl, xr = L, L + colw + gap
    fig = plt.figure(figsize=(W * CM * 0.55, H * CM * 0.55))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")
    ax.add_patch(Rectangle((0, 0), W, H, fill=False, lw=0.8))
    def box(x, y, w, h, txt, fc):
        ax.add_patch(Rectangle((x, y - h), w, h, fc=fc, ec="k", lw=0.6))
        ax.text(x + w / 2, y - h / 2, txt, ha="center", va="center", fontsize=6.5)
        return y - h
    def lines(x, y0, y1):
        for y in np.arange(y0 - 0.2, y1, -0.45):
            ax.plot([x + 0.05, x + colw - 0.05], [y, y], color="0.88", lw=1.6)
    # double-column Fig. A at the top of the page
    y = box(xl, top, 2 * colw + gap, 6.0, "Fig. A  overall process at 190 V\n(double column, 18.2 cm x 5.5 cm + caption)", "#FDE9D9")
    # left column
    yl = y - 0.5; lines(xl, yl, yl - 3.2); yl -= 3.4
    yl = box(xl, yl, colw, 5.8, "Experimental setup photo\n(8.8 cm x 5 cm + caption)", "#F2F2F2") - 0.3
    yl = box(xl, yl, colw, 3.4, "Table I  system parameters", "#F2F2F2") - 0.3
    yl = box(xl, yl, colw, 3.0, "Table II  results at\n180 V and 190 V", "#F2F2F2") - 0.3
    lines(xl, yl, bot)
    # right column
    yr = y - 0.5
    yr = box(xr, yr, colw, 9.8, "Fig. B  zoomed waveforms at 190 V\n(one column, 8.8 cm x 9.0 cm + caption)\n\n(a) d_off decreased: reverse, restored\n(b) d_on decreased: maintained\n(c) initial / final timings", "#DAEEF3") - 0.4
    yr = box(xr, yr, colw, 7.0, "Fig. C  results at 180 V\n(one column, 8.8 cm x 6.2 cm + caption)\n(a) overall process\n(b) final timings", "#E4DFEC") - 0.3
    lines(xr, yr, bot)
    ax.text(W / 2, H - 0.9, "Section IV page layout (example, US letter, IEEE two-column)", ha="center", fontsize=8)
    fig.savefig(os.path.join(HERE, fname), dpi=200); plt.close(fig)


if __name__ == "__main__":
    fig_overall("figA_overall_190V_double_column.png", 18.2, 5.5, "Fig. A  Overall timing adjustment at 190 V (double column)")
    fig_overall("figA_overall_190V_one_column.png", 8.8, 5.5, "Fig. A'  same, one-column option")
    fig_zoom("figB_zoom_190V_one_column.png")
    fig_180("figC_180V_one_column.png")
    page_overview("page_layout_section_IV.png")
    print("done")
