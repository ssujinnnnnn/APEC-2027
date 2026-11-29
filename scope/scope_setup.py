"""
LeCroy HDO6054B setup for the APEC 2027 SR timing experiment.

  python scope_setup.py base   # channels + 1 ms/div, C1 falling edge, NORMAL  (TF / loop gain / steady state)
  python scope_setup.py A      # whole tuning: EXT (update_pulse) rising, SINGLE, trigger at 10 %
  python scope_setup.py B      # reverse-current case: C3 falling -0.5 A, SINGLE, trigger at 50 %
  python scope_setup.py C      # steady-state zoom: 500 ns/div, C1 falling, NORMAL
  python scope_setup.py T180   # tuning view, one grid: Vo + Track(DON) + Track(DOFF), Gate 6 width trigger (180 V)
  python scope_setup.py T190   # same, width threshold for 190 V
  python scope_setup.py read   # print current settings only

C1 Gate 2, C2 Gate 6, C3 i_S6, C4 Vo.  Probe attenuations are not changed.
"""
import sys
import pyvisa

ADDR = "TCPIP0::192.168.10.10::inst0::INSTR"


def connect():
    s = pyvisa.ResourceManager("@py").open_resource(ADDR)
    s.timeout = 20000
    s.write("COMM_HEADER OFF")
    return s


def vbs(s, cmd):
    s.write(f"VBS '{cmd}'")


def q(s, cmd):
    return s.query(cmd).strip()


def channels(s):
    # Quad grid: each channel in its own grid (8 div each)
    vbs(s, 'app.Display.GridMode = "Quad"')
    for ch in ("C1", "C2", "C3", "C4"):
        s.write(f"{ch}:TRA ON")
    # Gates: 5 V/div, 0 V at -2 div
    s.write("C1:VDIV 5"); s.write("C1:OFST -10")
    s.write("C2:VDIV 5"); s.write("C2:OFST -10")
    # Current: 2 A/div, 0 A at -3 div (-2 A ... +14 A)
    s.write("C3:VDIV 2"); s.write("C3:OFST -6")
    # Vo: 200 mV/div, 24 V at center, BW 20 MHz
    s.write("C4:VDIV 0.2"); s.write("C4:OFST -24")
    s.write("BWL C1,200MHZ,C2,200MHZ,C3,OFF,C4,20MHZ")


def horizontal(s, tdiv, trig_div_from_left, sample_rate=1.25e9):
    # fixed 1.25 GS/s: 1 ms/div -> 12.5 Mpts (checked on this HDO6054B)
    vbs(s, 'app.Acquisition.Horizontal.Maximize = "FixedSampleRate"')
    vbs(s, f"app.Acquisition.Horizontal.SampleRate = {sample_rate}")
    s.write(f"TDIV {tdiv}")
    vbs(s, f"app.Acquisition.Horizontal.HorOffsetOrigin = {trig_div_from_left}")
    vbs(s, "app.Acquisition.Horizontal.HorOffset = 0")


def edge(s, src, slope, level, mode):
    s.write(f"TRSE EDGE,SR,{src},HT,OFF")
    s.write(f"{src}:TRSL {slope}")
    s.write(f"{src}:TRLV {level}")
    s.write(f"TRMD {mode}")


def tuning_view(s, width_trig):
    """One grid. P1 = DON (Gate2 rise -> Gate6 rise), P2 = DOFF (Gate6 fall -> Gate2 fall),
    F1/F2 = Track(P1/P2), C4 = Vo.  Trigger: Gate 6 positive pulse wider than width_trig
    (the first DOFF decrease makes the Gate 6 pulse 100 ns wider)."""
    vbs(s, 'app.Display.GridMode = "Single"')
    s.write("C1:TRA ON"); s.write("C2:TRA ON"); s.write("C4:TRA ON")
    s.write("C3:TRA OFF")
    s.write("C4:VDIV 0.05")                      # Vo: 50 mV/div (offset kept as set by the user)
    s.write("BWL C1,200MHZ,C2,200MHZ,C3,OFF,C4,20MHZ")
    vbs(s, "app.Measure.ShowMeasure = True")
    for P, src1, src2, sl in (("P1", "C1", "C2", "Pos"), ("P2", "C2", "C1", "Neg")):
        vbs(s, f'app.Measure.{P}.ParamEngine = "DeltaTimeAtLevel"')
        vbs(s, f'app.Measure.{P}.Source1 = "{src1}"')
        vbs(s, f'app.Measure.{P}.Source2 = "{src2}"')
        vbs(s, f'app.Measure.{P}.Operator.Slope1 = "{sl}"')
        vbs(s, f'app.Measure.{P}.Operator.Slope2 = "{sl}"')
        vbs(s, f"app.Measure.{P}.View = True")
    for F, P in (("F1", "P1"), ("F2", "P2")):
        vbs(s, f'app.Math.{F}.Operator1 = "Track"')
        vbs(s, f'app.Math.{F}.Source1 = "{P}"')
        vbs(s, f"app.Math.{F}.View = True")
    horizontal(s, 1e-3, 1)
    s.write(f"TRSE GLIT,SR,C2,HT,PL,HV,{width_trig:.4g}")
    s.write("C2:TRSL POS"); s.write("C2:TRLV 5")
    s.write("TRMD SINGLE")


def read(s):
    for ch in ("C1", "C2", "C3", "C4"):
        print(ch, "VDIV", q(s, f"{ch}:VDIV?"), "OFST", q(s, f"{ch}:OFST?"), "CPL", q(s, f"{ch}:CPL?"),
              "unit", q(s, f"VBS? 'return=app.Acquisition.{ch}.Unit'"))
    print("BWL ", q(s, "BWL?"))
    print("TDIV", q(s, "TDIV?"), "| trig origin div",
          q(s, "VBS? 'return=app.Acquisition.Horizontal.HorOffsetOrigin'"),
          "| SR", q(s, "VBS? 'return=app.Acquisition.Horizontal.SamplingRate'"),
          "| samples", q(s, "VBS? 'return=app.Acquisition.Horizontal.NumPoints'"))
    print("TRIG", q(s, "TRSE?"), "| mode", q(s, "TRMD?"))
    print("GRID", q(s, "VBS? 'return=app.Display.GridMode'"))
    for P in ("P1", "P2"):
        print(P, q(s, f"VBS? 'return=app.Measure.{P}.ParamEngine'"), q(s, f"VBS? 'return=app.Measure.{P}.Source1'"),
              "->", q(s, f"VBS? 'return=app.Measure.{P}.Source2'"), q(s, f"VBS? 'return=app.Measure.{P}.Operator.Slope1'"))
    for F in ("F1", "F2"):
        print(F, q(s, f"VBS? 'return=app.Math.{F}.Operator1'"), q(s, f"VBS? 'return=app.Math.{F}.Source1'"),
              "view", q(s, f"VBS? 'return=app.Math.{F}.View'"))


def main(mode):
    s = connect()
    print(q(s, "*IDN?"))
    if mode != "read":
        if not mode.startswith("T"):
            channels(s)
        if mode == "base":
            horizontal(s, 1e-3, 1)
            edge(s, "C1", "NEG", 5, "NORM")
        elif mode == "A":
            horizontal(s, 1e-3, 1)
            edge(s, "EX", "POS", 1.6, "SINGLE")
        elif mode == "B":
            horizontal(s, 1e-3, 5)
            edge(s, "C3", "NEG", -0.5, "SINGLE")
        elif mode == "C":
            horizontal(s, 500e-9, 5)
            edge(s, "C1", "NEG", 5, "NORM")
        elif mode == "T180":
            tuning_view(s, 1.035e-6)     # Gate 6 width ~985 ns at 700/700 ns, 180 V
        elif mode == "T190":
            tuning_view(s, 0.835e-6)     # ~785 ns at 700/700 ns, 190 V
        else:
            raise SystemExit(__doc__)
        q(s, "*OPC?")
    read(s)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "read")
