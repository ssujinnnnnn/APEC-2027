"""
S6 body-diode interval at the present SR timing (e.g. DON/DOFF = 700/700 ns).

  python sr_edge_measure.py [n_acq] [don_ns] [doff_ns]

Reads C2 (Gate 6) and C3 (i_S6) from the HDO6054B, then per gate pulse:
  a  = i_S6 rises through 0 (extrapolated from two thresholds)
  r  = Gate 6 rising  (50 % of the gate swing, also 10 %/90 %)
  f  = Gate 6 falling (50 %)
  b  = i_S6 falls through 0
  d_on_margin  = r - a   (body diode before turn-on)
  d_off_margin = b - f   (body diode after turn-off; negative = reverse current already)
The i_S6 zero is taken from the interval where S6 does not conduct (probe offset removed).
Saves the raw waveforms to C:/apec2027/scope/data/edge_<time>.npz
"""
import os
import sys
import time
import struct

import numpy as np
import pyvisa

ADDR = "TCPIP0::192.168.10.10::inst0::INSTR"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
I_TH = (0.3, 0.9)          # A, two levels for zero extrapolation


def connect():
    s = pyvisa.ResourceManager("@py").open_resource(ADDR)
    s.timeout = 30000
    s.write("COMM_HEADER OFF")
    s.write("COMM_FORMAT DEF9,WORD,BIN")
    s.write("COMM_ORDER LO")
    return s


def setup(s):
    vbs = lambda c: s.write(f"VBS '{c}'")
    vbs('app.Acquisition.Horizontal.Maximize = "FixedSampleRate"')
    vbs("app.Acquisition.Horizontal.SampleRate = 2.5e9")
    s.write("TDIV 1E-6")                                # 10 us: about two switching periods
    vbs("app.Acquisition.Horizontal.HorOffsetOrigin = 2")
    vbs("app.Acquisition.Horizontal.HorOffset = 0")
    s.write("TRSE EDGE,SR,C2,HT,OFF"); s.write("C2:TRSL POS"); s.write("C2:TRLV 5")
    s.query("*OPC?")


def read_wf(s, ch):
    s.write(f"{ch}:WF? ALL")
    raw = s.read_raw()
    i = raw.find(b"WAVEDESC")
    d = raw[i:]
    u16 = lambda o: struct.unpack_from("<H", d, o)[0]
    i32 = lambda o: struct.unpack_from("<i", d, o)[0]
    f32 = lambda o: struct.unpack_from("<f", d, o)[0]
    f64 = lambda o: struct.unpack_from("<d", d, o)[0]
    comm_type = u16(32)                     # 0 byte, 1 word
    ldesc, ltext, lres, ltrig, lris, lres1, lw1 = (i32(36), i32(40), i32(44), i32(48), i32(52), i32(56), i32(60))
    gain, off = f32(156), f32(160)
    dt, t0 = f32(176), f64(180)
    start = ldesc + ltext + lres + ltrig + lris + lres1
    dtype = "<i2" if comm_type == 1 else "i1"
    code = np.frombuffer(d[start:start + lw1], dtype=dtype).astype(float)
    y = code * gain - off
    t = t0 + dt * np.arange(len(y))
    return t, y


def crossings(t, y, level, direction):
    s = np.sign(y - level)
    idx = np.flatnonzero((s[:-1] < 0) & (s[1:] >= 0)) if direction > 0 else \
          np.flatnonzero((s[:-1] > 0) & (s[1:] <= 0))
    return t[idx] + (level - y[idx]) * (t[idx + 1] - t[idx]) / (y[idx + 1] - y[idx])


def analyze(t, g, i):
    lo, hi = np.percentile(g, 2), np.percentile(g, 98)
    lev = {p: lo + p * (hi - lo) for p in (0.1, 0.5, 0.9)}
    r50, f50 = crossings(t, g, lev[0.5], +1), crossings(t, g, lev[0.5], -1)
    r10, f90 = crossings(t, g, lev[0.1], +1), crossings(t, g, lev[0.9], -1)
    # i_S6 zero = median while the gate is low and far from edges
    gate_low = g < lev[0.1]
    i0 = np.median(i[gate_low]) if gate_low.any() else 0.0
    ic = i - i0
    rows = []
    for r in r50:
        fs = f50[f50 > r]
        if not len(fs):
            continue
        f = fs[0]
        # current rising before r, falling after f (two levels -> extrapolate to 0 A)
        a_l = [crossings(t, ic, L, +1) for L in I_TH]
        b_l = [crossings(t, ic, L, -1) for L in I_TH]
        T_half = 3e-6
        try:
            a1 = a_l[0][(a_l[0] < r) & (a_l[0] > r - T_half)][-1]
            a2 = a_l[1][(a_l[1] > a1)][0]
            b1 = b_l[0][(b_l[0] > a1)][0]
            b2 = b_l[1][(b_l[1] < b1)][-1]
        except IndexError:
            continue
        a = a1 - (a2 - a1) * I_TH[0] / (I_TH[1] - I_TH[0])
        b = b1 + (b1 - b2) * I_TH[0] / (I_TH[1] - I_TH[0])
        win = (t > r - 0.5e-6) & (t < f + 1.0e-6)
        rows.append(dict(a=a, r=r, f=f, b=b,
                         r10=r10[(r10 <= r)][-1] if (r10 <= r).any() else np.nan,
                         f90=f90[(f90 <= f)][-1] if (f90 <= f).any() else np.nan,
                         i_pk=ic[win].max(), i_min=ic[(t > a) & (t < b + 0.3e-6)].min()))
    return rows, i0, lev


def main():
    n_acq = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    don_ns = float(sys.argv[2]) if len(sys.argv) > 2 else 700
    doff_ns = float(sys.argv[3]) if len(sys.argv) > 3 else 700
    s = connect()
    print(s.query("*IDN?").strip())
    setup(s)
    all_rows, waves = [], {}
    for k in range(n_acq):
        s.write("TRMD SINGLE"); s.write("ARM"); s.query("WAIT 5;*OPC?")
        t, g = read_wf(s, "C2")
        _, i = read_wf(s, "C3")
        rows, i0, lev = analyze(t, g, i)
        all_rows += rows
        if k == 0:
            waves = dict(t=t, gate6=g, i_s6=i)
            _, g2 = read_wf(s, "C1"); waves["gate2"] = g2
            print(f"gate6 levels 10/50/90 %: {lev[0.1]:.2f} / {lev[0.5]:.2f} / {lev[0.9]:.2f} V, "
                  f"i_S6 zero offset {i0:+.3f} A")
    s.write("TRMD NORM")
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, time.strftime("edge_%m%d_%H%M%S.npz"))
    np.savez(path, **waves)
    if not all_rows:
        print("no complete gate/current pulse found: check C2/C3 signals and C3 polarity")
        return
    on = np.array([(x["r"] - x["a"]) * 1e9 for x in all_rows])
    off = np.array([(x["b"] - x["f"]) * 1e9 for x in all_rows])
    on10 = np.array([(x["r10"] - x["a"]) * 1e9 for x in all_rows])
    imin = np.array([x["i_min"] for x in all_rows]); ipk = np.array([x["i_pk"] for x in all_rows])
    print(f"\n{len(all_rows)} S6 pulses from {n_acq} acquisitions")
    print(f"i_S6 peak {ipk.mean():.2f} A, minimum in conduction window {imin.min():+.2f} A")
    print(f"d_on  margin (gate 50 % rise - current start) : {on.mean():7.1f} ns  (std {on.std():.1f}, 10 % rise: {np.nanmean(on10):.1f})")
    print(f"d_off margin (current end - gate 50 % fall)   : {off.mean():7.1f} ns  (std {off.std():.1f})")
    print(f"\nat DON/DOFF = {don_ns:.0f}/{doff_ns:.0f} ns the estimated reverse-current boundary is")
    print(f"  DON  ~ {don_ns - on.mean():.0f} ns  (= {(don_ns - on.mean())/10:.0f} count)")
    print(f"  DOFF ~ {doff_ns - off.mean():.0f} ns  (= {(doff_ns - off.mean())/10:.0f} count)")
    print("saved", path)


if __name__ == "__main__":
    main()
