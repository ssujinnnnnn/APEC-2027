"""
Analyze a saved frozen capture (npz: t, gate2, gate6, i_s6, vo) for S6 body-diode margins.
Rogowski zero is taken per pulse from the S6-off windows just before and after the pulse
(linear baseline between them), not from a global offset.

  python edge_analyze.py data/closed_loop_190V_frozen_XXXX.npz [don_ns] [doff_ns]
"""
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

TH = (0.5, 1.5)        # A above local zero (turn-off side), two levels -> extrapolate to 0 A
TH_ON = (1.5, 4.0)     # turn-on side: Rogowski baseline creeps ~0.5 A before the rise, so use the steep part


def cross(t, y, lev, d):
    s = np.sign(y - lev)
    k = np.flatnonzero((s[:-1] < 0) & (s[1:] >= 0)) if d > 0 else np.flatnonzero((s[:-1] > 0) & (s[1:] <= 0))
    return t[k] + (lev - y[k]) * (t[k + 1] - t[k]) / (y[k + 1] - y[k])


def main(path, don_ns=700, doff_ns=700):
    w = np.load(path)
    t, g2, g6, i = w["t"], w["gate2"], w["gate6"], w["i_s6"]
    lo, hi = np.percentile(g6, 2), np.percentile(g6, 98)
    L = {p: lo + p * (hi - lo) for p in (0.1, 0.5, 0.9)}
    r50, f50 = cross(t, g6, L[0.5], 1), cross(t, g6, L[0.5], -1)
    r10, f10 = cross(t, g6, L[0.1], 1), cross(t, g6, L[0.1], -1)
    g2lo, g2hi = np.percentile(g2, 2), np.percentile(g2, 98)
    g2r = cross(t, g2, (g2lo + g2hi) / 2, 1); g2f = cross(t, g2, (g2lo + g2hi) / 2, -1)
    T = np.median(np.diff(r50))
    print(f"gate6 10/50/90 %: {L[0.1]:.2f}/{L[0.5]:.2f}/{L[0.9]:.2f} V, period {T*1e6:.3f} us ({1/T/1e3:.1f} kHz)")
    rows = []
    for r in r50:
        f = f50[f50 > r]
        if not len(f): continue
        f = f[0]
        # local zero: S6-off windows (gate6 low, other half cycle) before and after this pulse
        pre = (t > r - 0.75 * T) & (t < r - 0.45 * T)
        post = (t > f + 0.35 * T) & (t < f + 0.6 * T)
        if pre.sum() < 50 or post.sum() < 50: continue
        z0, z1 = np.median(i[pre]), np.median(i[post])
        tz0, tz1 = np.median(t[pre]), np.median(t[post])
        zero = z0 + (z1 - z0) * (t - tz0) / (tz1 - tz0)
        ic = i - zero
        win = (t > r - 0.5 * T) & (t < f + 0.4 * T)
        tw, iw = t[win], ic[win]
        try:
            a1 = cross(tw, iw, TH_ON[0], 1); a1 = a1[a1 < r][-1]
            a2 = cross(tw, iw, TH_ON[1], 1); a2 = a2[a2 > a1][0]
            b1 = cross(tw, iw, TH[0], -1); b1 = b1[b1 > f - 0.2 * T][0]
            b2 = cross(tw, iw, TH[1], -1); b2 = b2[b2 < b1][-1]
        except IndexError:
            continue
        a = a1 - (a2 - a1) * TH_ON[0] / (TH_ON[1] - TH_ON[0])
        b = b1 + (b1 - b2) * TH[0] / (TH[1] - TH[0])
        after = (t > b) & (t < b + 0.25e-6)
        g2rise = g2r[(g2r < r) & (g2r > r - 0.5 * T)]
        g2fall = g2f[(g2f > f) & (g2f < f + 0.5 * T)]
        rows.append(dict(r=r, f=f, a=a, b=b, a1=a1, b1=b1, z0=z0, z1=z1,
                         r10=r10[r10 <= r][-1], f10=f10[f10 >= f][0] if (f10 >= f).any() else np.nan,
                         g2r=g2rise[-1] if len(g2rise) else np.nan, g2f=g2fall[0] if len(g2fall) else np.nan,
                         ipk=iw.max(), undershoot=ic[after].min() if after.any() else np.nan))
    if not rows:
        print("no pulse found"); return
    R = {k: np.array([x[k] for x in rows]) for k in rows[0]}
    ns = lambda x: x * 1e9
    print(f"{len(rows)} S6 pulses, local Rogowski zero {R['z0'].min():+.2f} ~ {R['z0'].max():+.2f} A "
          f"(change across a pulse up to {np.abs(R['z1']-R['z0']).max():.2f} A)")
    print(f"i_S6 peak {R['ipk'].mean():.2f} A, dip right after current end {np.nanmean(R['undershoot']):+.2f} A")
    don_m = ns(R['r'] - R['a']); doff_m = ns(R['b'] - R['f'])
    don_m10 = ns(R['r10'] - R['a']); doff_m10 = ns(R['b'] - R['f10'])
    print(f"\n                     gate 50 %          gate 10 %")
    print(f"d_on  margin r-a : {don_m.mean():6.0f} ns (sd {don_m.std():4.0f})   {np.nanmean(don_m10):6.0f} ns")
    print(f"d_off margin b-f : {doff_m.mean():6.0f} ns (sd {doff_m.std():4.0f})   {np.nanmean(doff_m10):6.0f} ns")
    print(f"zero-threshold only ({TH[0]} A, no extrapolation): on {ns(R['r']-R['a1']).mean():.0f} ns, off {ns(R['b1']-R['f']).mean():.0f} ns")
    print(f"\ngate2 rise -> gate6 rise (50 %): {ns(R['r']-R['g2r']).mean():.0f} ns,  gate6 fall -> gate2 fall: {ns(R['g2f']-R['f']).mean():.0f} ns")
    print(f"current start relative to gate2 rise: {ns(R['a']-R['g2r']).mean():+.0f} ns, current end relative to gate2 fall: {ns(R['b']-R['g2f']).mean():+.0f} ns")
    print(f"\nestimated reverse-current boundary (from DON/DOFF = {don_ns:.0f}/{doff_ns:.0f} ns):")
    for lab, m_on, m_off in (("gate 50 %", don_m.mean(), doff_m.mean()), ("gate 10 %", np.nanmean(don_m10), np.nanmean(doff_m10))):
        print(f"  {lab}: DON ~ {don_ns-m_on:5.0f} ns ({(don_ns-m_on)/10:4.0f} cnt),  DOFF ~ {doff_ns-m_off:5.0f} ns ({(doff_ns-m_off)/10:4.0f} cnt)")

    # figure: one pulse
    x = rows[len(rows) // 2]
    m = (t > x['r'] - 0.6 * T) & (t < x['f'] + 0.6 * T)
    zero = x['z0'] + (x['z1'] - x['z0']) * (t - np.median(t[(t > x['r'] - 0.75*T) & (t < x['r'] - 0.45*T)])) / (
        np.median(t[(t > x['f'] + 0.35*T) & (t < x['f'] + 0.6*T)]) - np.median(t[(t > x['r'] - 0.75*T) & (t < x['r'] - 0.45*T)]))
    fig, ax = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    tt = (t[m] - x['r']) * 1e9
    ax[0].plot(tt, g2[m], color="#d6338a", label="Gate 2"); ax[0].plot(tt, g6[m], color="#1f77b4", label="Gate 6")
    ax[0].axhline(L[0.5], ls=":", c="gray"); ax[0].legend(); ax[0].set_ylabel("V")
    ax[1].plot(tt, i[m] - zero[m], color="#7cb518", label="i_S6 (local zero removed)")
    ax[1].axhline(0, c="k", lw=0.8)
    for k, c in (("a", "g"), ("r", "b"), ("f", "b"), ("b", "g")):
        for a_ in ax: a_.axvline((x[k] - x['r']) * 1e9, ls="--", c=c, lw=0.8)
    ax[1].set_ylabel("A"); ax[1].set_xlabel("time from Gate 6 rise [ns]"); ax[1].legend()
    ax[0].set_title(f"d_on margin {(x['r']-x['a'])*1e9:.0f} ns, d_off margin {(x['b']-x['f'])*1e9:.0f} ns")
    for a_ in ax: a_.grid(alpha=.4)
    png = path.replace(".npz", ".png"); plt.tight_layout(); plt.savefig(png, dpi=130)
    print("figure", png)


if __name__ == "__main__":
    main(sys.argv[1], *(float(v) for v in sys.argv[2:4]))
