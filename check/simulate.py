"""
Simulates the netlists exported from the two KiCad schematics.

    pip install numpy
    python check/simulate.py

After you change a schematic: File > Export > Netlist, save over check/red.net or check/green.net, run again.
Simple models, no SPICE. It finds wrong wiring and wrong values. It doesn't replace the bench test.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import netsim  # noqa: E402
from netlist import load_components  # noqa: E402
from netsim import MODELS, Sim, _gate, _nand, _QUAD  # noqa: E402

NAMES = {"Fuse": "F_2A", "Polyfuse": "F_2A", "D_TVS": "SMCJ28CA", "LM4040DBZ-4.1": "LM4040-4.1", "74LS86": "74HC86",
         "4075": "74HC4075", "74LS11": "74HC11", "74LS132": "74HC132", "TLC555xD": "TLC555", "Q_PMOS_GDS": "PMOS"}


def _l7805(sim, ref, n):
    vin = sim.volts(n[1])
    sim.push(ref, n[3], min(5.0, vin - 2.0) if vin > 3 else None, 0.2)
    sim.push(ref, n[1], 0.0, 2000.0)


def _npn(sim, ref, n):  # 1 B, 2 E, 3 C. Base current is loaded with 10k, good enough for on/off
    sim.push(ref, n[3], 0.1 if sim.volts(n[1]) > 0.7 else None, 5.0)
    sim.push(ref, n[1], 0.7, 100.0) if sim.volts(n[1]) > 0.7 else sim.push(ref, n[1], 0.0, 1e5)


def _pmos(sim, ref, n):  # 1 G, 2 D, 3 S
    on = sim.volts(n[3]) - sim.volts(n[1]) > 4.0  # NDT2955 worst case threshold
    sim.push(ref, n[2], sim.volts(n[3]) if on else None, 0.5)


MODELS.update({"74HC4075": _gate([(1, 2, 8, 9), (3, 4, 5, 6), (11, 12, 13, 10)], any),
               "74HC11": _gate([(1, 2, 13, 12), (3, 4, 5, 6), (9, 10, 11, 8)], all),
               "74HC132": _gate(_QUAD, _nand, schmitt=True), "L7805": _l7805, "MMBT3904": _npn, "PMOS": _pmos})


def board(name):
    out = {}
    for ref, c in load_components(HERE / f"{name}.net").items():
        part = NAMES.get(c["name"], c["name"])
        if part == "D":
            part = c["value"]
        elif part == "LED":
            part = "LED_" + c["value"].split()[0]
        elif part.startswith("Conn"):
            part = "MicroFit"
        pins = {p: {"GND": "0", "TS_NEG": "0"}.get(n.lstrip("/"), n.lstrip("/")) for p, n in c["pins"].items()}
        out[ref] = (part, c["value"], pins)
    return out


RED, GREEN = board("red"), board("green")
RESULTS = []


def check(what, got, ok):
    RESULTS.append((what, got, bool(ok)))
    print("PASS" if ok else "FAIL", f"{what:<74}", got)


def flash(sim, vbat):
    sim.watch, sim.trace = ["LAMP_RED"], []
    sim.run(3)
    on = [v > 0.6 * vbat for _, v in sim.trace]
    up = [i for i, (a, b) in enumerate(zip(on, on[1:])) if b and not a]
    if len(up) < 2:
        return 0, 0
    part = on[up[0] + 1:up[-1] + 1]
    return (len(up) - 1) / ((up[-1] - up[0]) * sim.dt), 100 * sum(part) / len(part)


def red(volts, vbat=12.0, **over):
    s = Sim(RED, dt=1e-3, overrides=over)
    s.add_res("lamp", "LAMP_RED", "0", 60)
    s.drive("VBAT_IN", vbat)
    s.drive("TS_POS", volts)
    return s.run(0.6)


def test_red():
    s = red(0)
    s.watch = ["LAMP_RED"]
    s.run(1)
    check("red: 0 V, lamp stays off", f"max {max(v for _, v in s.trace):.1f} V", max(v for _, v in s.trace) < 1)
    for vbat in (9.0, 12.0, 14.6):
        f, d = flash(red(60, vbat), vbat)
        check(f"red: 60 V, LV {vbat} V, flash rate and duty", f"{f:.2f} Hz, {d:.0f} %", 2 <= f <= 5 and 45 < d < 55)
    for c in ("0.77u", "1.27u"):
        f, _ = flash(red(400, C131=c), 12)
        check(f"red: flash rate with C131 = {c}", f"{f:.2f} Hz", 2 <= f <= 5)
    s = red(400)
    s.add_res("short", "HV_RAW_N", "+5V", 1)
    s.run(0.1)
    f, _ = flash(s, 12)
    check("red: sense signal shorted to 5 V, lamp off (FB EV4.10.12)", f"{f:.1f} Hz", f == 0)
    for name, net in (("red", RED), ("green", GREEN)):
        n = 100 if name == "red" else 200
        worst = {f"R{n + 11 + i}": 249e3 * 1.01 for i in range(6)} | {f"R{n + 17}": 35.7e3 * 0.99}
        for label, over in (("nominal", {}), ("resistors all 1 % wrong, plus reference and offset", worst), ("one 249k shorted", {f"R{n + 11}": 0.01})):
            s = Sim(net, dt=1e-3, overrides=over)
            s.drive("VBAT_IN", 12)
            v = 35.0
            s.drive("TS_POS", v)
            s.run(0.5)
            while s["HV_RAW_N"] > 1.5 and v < 80:
                v += 0.1
                s.drive("TS_POS", v)
                s.run(0.004)
            on = v * (1.0282 if over is worst else 1)
            text = f"{on:.1f} V"
            if not over:
                while s["HV_RAW_N"] < 3 and v > 20:
                    v -= 0.1
                    s.drive("TS_POS", v)
                    s.run(0.004)
                text += f", releases at {v:.1f} V"
            check(f"{name}: trips at, {label}", text, on < 60 and (over or on > 52))


RELAYS = ("AIRP", "AIRN", "PRE")


class Car:
    def __init__(self, vbat=12.0, **over):
        self.s = s = Sim(GREEN, dt=1e-3, overrides=over)
        for r in RELAYS:
            s.add_res(r + "_wire", r + "_SIG", "x" + r, 0.05)
            s.add_res(r + "_contact", "x" + r, "0", 1e12)
            s.add_res(r + "_coilwire", "c" + r, r + "_COIL+", 0.05)
            s.add_res(r + "_coilret", r + "_COIL-", "0", 0.05)
            s.drive("c" + r, 0)
        s.add_res("ts", "xts", "TS_POS", 0.05)
        s.add_res("lamp", "LAMP_GREEN", "0", 60)
        s.add_res("cockpit", "LAMP_COCKPIT", "0", 240)
        self.v = vbat
        s.drive("VBAT_IN", vbat)
        self.ts(0)

    def ts(self, v):
        self.s.drive("xts", v, 1.0)

    def run(self, t):
        self.s.run(t)
        return self

    def contact(self, r, closed):
        self.s.set_res(r + "_contact", 0.1 if closed else 1e12)

    def relay(self, r, on, delay=0.03, moves=True):
        self.s.drive("c" + r, self.v if on else 0)
        self.run(delay)
        if moves:
            self.contact(r, on)

    green = property(lambda c: c.s["LAMP_GREEN"] > 0.6 * c.v)
    cockpit = property(lambda c: c.s["LAMP_COCKPIT"] > 0.6 * c.v)
    fault = property(lambda c: c.s["FAULT"] > 2.5)

    def start(self, ts=400.0):
        self.relay("AIRN", True)
        self.relay("PRE", True)
        for i in range(10):
            self.ts(ts * (1 - 0.05 ** ((i + 1) / 10)))
            self.run(0.1)
        self.relay("AIRP", True)
        self.ts(ts)
        self.run(0.3)
        self.relay("PRE", False)
        self.run(0.5)

    def stop(self, ts=400.0, delay=0.03):
        self.relay("AIRP", False, delay)
        self.relay("AIRN", False, delay)
        for i in range(10):
            self.ts(ts * (45 / ts) ** ((i + 1) / 10))
            self.run(0.3)

    def power_cycle(self):
        self.s.drive("VBAT_IN", 0)
        self.run(2)
        self.s.drive("VBAT_IN", self.v)
        return self.run(0.8)


def test_green():
    for bits in range(8):
        for ts in (0, 400):
            car = Car().run(0.8)
            car.ts(ts)
            shut = [r for i, r in enumerate(RELAYS) if bits >> i & 1]
            for r in shut:
                car.relay(r, True, 0.01)
            car.run(0.05)
            want = not shut and ts == 0
            check(f"green: closed {'+'.join(shut) or 'none'}, TS {ts} V", "ON" if car.green else "off", car.green == car.cockpit == want)
    # Timer spread: C -23..+27 %, 74HC132 threshold 34..70 % of 5 V gives 88..413 ms. Slow relay = 60 ms.
    for label, over in (("nominal", {}), ("fault timer at its shortest, 88 ms", {"C401": "0.42u"})):
        for vbat in (9.0, 12.0, 14.6):
            car = Car(vbat, **over).run(0.8)
            a = car.green
            car.start()
            b = car.green or car.fault
            car.stop(delay=0.06)
            check(f"normal drive, LV {vbat} V, {label}: before / during / after", f"{a} {b} {car.green}", a and not b and car.green and not car.fault)
    car = Car().run(0.8)
    car.ts(200)
    car.run(10)
    a = car.green or car.fault
    car.ts(0)
    car.run(0.5)
    check("car pushed, 200 V back-EMF for 10 s: no latch, green comes back", f"{a} {car.green}", not a and car.green)


def latches(what, car, repair):
    trip = car.fault and not car.green
    repair()
    for r in RELAYS:
        car.relay(r, False)
    car.ts(0)
    car.run(1.5)
    held = car.fault and not car.green
    car.power_cycle()
    check(what + ": latches / stays / clears by LVS cycle", f"{trip} {held} {car.green}", trip and held and car.green)


def test_faults():
    for r in RELAYS:
        car = Car().run(0.8)
        car.contact(r, True)
        car.run(0.03)
        fast = not car.green
        car.run(0.5)
        check(f"{r} welded: green off within 30 ms", str(fast), fast)
        latches(f"{r} welded", car, lambda: car.contact(r, False))
        car = Car().run(0.8)
        car.relay(r, True, moves=False)
        car.run(0.5)
        latches(f"{r} doesn't close", car, lambda: None)
        car = Car().run(0.8)
        car.s.add_res("short", r + "_SIG", "0", 0.5)
        car.run(0.5)
        latches(f"{r} contact wire to ground", car, lambda: car.s.set_res("short", 1e12))
        for label, act, undo in (("open", lambda c: c.s.set_res(r + "_wire", 1e12), lambda c: c.s.set_res(r + "_wire", 0.05)),
                                 ("to 12 V", lambda c: (c.s.drive("batt", 12), c.s.add_res("short", r + "_SIG", "batt", 0.5)), lambda c: c.s.set_res("short", 1e12))):
            car = Car().run(0.8)
            act(car)
            car.run(0.5)
            idle = car.green
            rail = car.s["+5V"]
            if label == "open":
                car.relay(r, True)
                car.run(0.5)
                latches(f"{r} contact wire open, next time it closes (green before that: {idle})", car, lambda: undo(car))
            else:
                car.relay(r, True, moves=False)
                car.run(0.5)
                check(f"{r} contact wire to 12 V: 5 V rail, latch at next close", f"{rail:.2f} V {car.fault}", rail < 5.3 and car.fault)
        car = Car().run(0.8)
        car.s.set_res(r + "_coilwire", 1e12)
        car.relay(r, True)
        car.run(0.5)
        latches(f"{r} coil sense wire open", car, lambda: car.s.set_res(r + "_coilwire", 0.05))
    car = Car().run(0.8)
    car.s.set_res("ts", 1e12)
    car.start()
    latches("TS sense wire open, normal start", car, lambda: car.s.set_res("ts", 0.05))
    car = Car().run(0.8)
    car.s.add_res("short", "HV_RAW_N", "+5V", 1)
    car.start()
    latches("HV signal stuck at 5 V, normal start", car, lambda: car.s.set_res("short", 1e12))
    # Every gate model needs one step to react, so use tiny steps here and ignore blips of up to 3 steps.
    car = Car()
    car.contact("AIRP", True)
    car.s.watch, car.s.dt, car.s.lu = ["LAMP_GREEN"], 2e-5, {}
    car.run(0.02)
    lit = sum(v > 5 for _, v in car.s.trace) * 20
    car.s.dt, car.s.lu, car.s.trace = 1e-3, {}, []
    car.run(1.5)
    late = max(v for _, v in car.s.trace)
    check("switch-on with AIR+ already welded: green never on", f"{lit} us, then max {late:.1f} V", lit <= 60 and late < 1)


if __name__ == "__main__":
    test_red()
    test_green()
    test_faults()
    good = sum(r[2] for r in RESULTS)
    (HERE / "results.md").write_text("# Simulation results\n\nFrom `simulate.py`, simple models, not a bench test. "
                                     f"{good} of {len(RESULTS)} passed.\n\n| Check | Result | |\n|---|---|---|\n"
                                     + "".join(f"| {a} | {b} | {'pass' if c else '**FAIL**'} |\n" for a, b, c in RESULTS), encoding="utf-8")
    print(f"\n{good}/{len(RESULTS)} passed")
    sys.exit(good != len(RESULTS))
