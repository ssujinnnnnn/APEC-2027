"""Read the waveform the user already froze (no re-arm), save C1..C4 and analyze.
   python freeze_analyze.py <tag> <don_ns> <doff_ns> [--rearm]   (--rearm: NORM, wait, STOP first)"""
import sys, time, numpy as np
import sr_edge_measure as M, edge_analyze as E
tag, don, doff = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
s = M.connect()
if "--rearm" in sys.argv:
    s.write("TRMD NORM"); time.sleep(1.5); s.write("STOP"); s.query("*OPC?")
print("trigger mode:", s.query("TRMD?").strip())
w = {}
for ch, k in (("C1", "gate2"), ("C2", "gate6"), ("C3", "i_s6"), ("C4", "vo")):
    t, y = M.read_wf(s, ch); w[k] = y; w["t"] = t
p = f"data/{tag}_{time.strftime('%m%d_%H%M%S')}.npz"
np.savez(p, **w)
print("saved", p, "| Vo mean %.3f V" % w["vo"].mean())
E.main(p, don, doff)
