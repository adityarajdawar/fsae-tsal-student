"""
Small transient simulator that runs the generated KiCad netlist.

ERC tells you every pin goes somewhere. It doesn't tell you the comparator inputs are the
right way round. This does: it reads output/tsal.net, builds the circuit from what is actually
connected, and lets test_tsal.py turn relays on and cut wires.

What it is: modified nodal analysis, backward Euler, diodes and optos as piecewise-linear
devices, ICs as behavioural models (input thresholds, output drive, timing from datasheets).

What it isn't: SPICE. No temperature, no tolerance beyond what a test sets by hand, no slew
rates, no noise. It finds wiring and logic mistakes, wrong values and wrong time constants. It
does not replace the bench test in docs/esf_scrutineering_checklist.md.
"""

import os
import re
from collections import defaultdict

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # small matrices, threads only slow it down

import numpy as np  # noqa: E402

from netlist import load_netlist  # noqa: E402, F401

GMIN = 1e-10
OPAMP_ROUT = 60.0


def number(text):
    m = re.fullmatch(r"([\d.]+)([pnumkM]?)", text)
    scale = {"": 1, "p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3, "M": 1e6}
    return float(m[1]) * scale[m[2]]


class Sim:
    """sim = Sim(netlist); sim.drive('G_VBAT_IN', 12); sim.run(0.5); sim['G_LAMP_GREEN']"""

    def __init__(self, netlist, dt=5e-4, overrides=None, jumpers=None, module=None):
        self.dt, self.t = dt, 0.0
        self.jumpers = jumpers or {}
        self.parts = dict(netlist)
        self.overrides = overrides or {}
        if module:  # one half at a time is a much smaller matrix
            keep = (f"{module}_", f"TS_{module}_")
            self.parts = {r: p for r, p in self.parts.items()
                          if any(n.startswith(keep) or re.match(r"U\d+_", n) and self._side(r) == module
                                 for n in p[2].values())}
        self.nodes = {}
        self.res = {}  # name -> [a, b, conductance]
        self.caps, self.diodes, self.optos, self.logic = [], [], [], []
        self.v_src = {}  # node -> volts, stiff sources
        self.out = defaultdict(lambda: None)  # net driver name -> (net, volts or None, rout)
        self.trace = []
        self.watch = []
        self._build()
        self.x = np.zeros(len(self.nodes) + 200)
        self.lu = {}
        self.state = {}

    @staticmethod
    def _side(ref):
        return "R" if int(re.search(r"\d+", ref)[0]) < 200 else "G"

    # -- topology -----------------------------------------------------------------------
    def node(self, name):
        if name.endswith("_GND") or re.fullmatch(r"TS_[RG]_NEG", name) or name == "0":
            return -1
        return self.nodes.setdefault(name, len(self.nodes))

    def add_res(self, name, a, b, ohms):
        self.res[name] = [self.node(a), self.node(b), 1.0 / ohms]
        self.lu = {}

    def set_res(self, name, ohms):
        g = 1.0 / ohms
        if self.res[name][2] != g:
            self.res[name][2] = g
            self.lu = {}

    def _build(self):
        for ref, (name, value, pin) in self.parts.items():
            value = self.overrides.get(ref, value)
            p = lambda n: pin.get(str(n), f"nc_{ref}_{n}")  # noqa: E731, B023
            if name == "R":
                self.add_res(ref, p(1), p(2), number(value) if isinstance(value, str) else value)
            elif name == "C":
                if ref not in DNP:
                    self.caps.append([self.node(p(1)), self.node(p(2)), number(value), 0.0])
            elif name.startswith("SolderJumper"):
                closed = self.jumpers.get(ref, name.endswith("Bridged"))
                self.add_res(ref, p(1), p(2), 0.01 if closed else 1e12)
            elif name == "F_2A":
                self.add_res(ref, p(1), p(2), 0.05)
            elif name in ("S3M", "SS310", "1N4148W"):
                vf = {"S3M": 0.65, "SS310": 0.45, "1N4148W": 0.62}[name]
                self._diode(ref, p(2), p(1), vf, 1.0)
            elif name.startswith("LED_"):
                self._diode(ref, p(2), p(1), 2.7 if name == "LED_GREEN" else 1.9, 20.0)
            elif name == "BAV199":
                self._diode(ref + "a", p(1), p(3), 0.6, 5.0)
                self._diode(ref + "b", p(3), p(2), 0.6, 5.0)
            elif name == "LM4040-4.1":
                self._diode(ref + "z", p(1), p(2), 4.096, 1.0)
                self._diode(ref + "f", p(2), p(1), 0.7, 1.0)
            elif name == "HCNW139":
                d = self._diode(ref, p(2), p(3), 1.35, 30.0)
                self.optos.append((d, self.node(p(6)), self.node(p(5)), 4.0, 100.0))  # CTR min 400 %
            elif name == "TLP291":
                d = self._diode(ref, p(1), p(2), 1.2, 20.0)
                self.optos.append((d, self.node(p(4)), self.node(p(3)), 0.5, 100.0))
            elif name in MODELS:
                nets = {num: p(num) for num in range(1, 15)}
                for n in nets.values():
                    self.node(n)
                self.logic.append((ref, MODELS[name], nets))
            elif name not in ("TestPoint", "SMCJ28CA") and not name.startswith(("Sabre", "MicroFit")):
                raise ValueError(f"no model for {ref} {name}")

    def _diode(self, name, a, k, vf, ron):
        d = {"name": name, "a": self.node(a), "k": self.node(k), "vf": vf, "g": 1.0 / ron, "on": False, "i": 0.0}
        self.diodes.append(d)
        return d

    # -- outside world ------------------------------------------------------------------
    def drive(self, net_name, volts, ohms=0.05):
        self.out[f"src:{net_name}"] = (self.node(net_name), volts, ohms)

    def release(self, net_name):
        self.out[f"src:{net_name}"] = (self.node(net_name), None, 1.0)

    def __getitem__(self, net_name):
        n = self.node(net_name)
        return 0.0 if n < 0 else self.x[n]

    # -- solver -------------------------------------------------------------------------
    def _factor(self, key, size):
        a = np.zeros((size, size))
        idx = np.arange(size)
        a[idx, idx] += GMIN

        def stamp(i, j, g):
            if i >= 0:
                a[i, i] += g
            if j >= 0:
                a[j, j] += g
            if i >= 0 and j >= 0:
                a[i, j] -= g
                a[j, i] -= g

        for i, j, g in self.res.values():
            stamp(i, j, g)
        for i, j, c, _ in self.caps:
            stamp(i, j, c / self.dt)
        on, drivers, sat = key
        for d, is_on in zip(self.diodes, on):
            if is_on:
                stamp(d["a"], d["k"], d["g"])
        for node, rout in drivers:
            stamp(node, -1, 1.0 / rout)
        for (_, c, e, _, ron), is_sat in zip(self.optos, sat):
            if is_sat:
                stamp(c, e, 1.0 / ron)
        return np.linalg.inv(a)

    def step(self):
        size = len(self.nodes)
        if len(self.x) != size:
            x = np.zeros(size)
            n = min(size, len(self.x))
            x[:n] = self.x[:n]
            self.x, self.lu = x, {}
        x = self.x
        v = lambda n: 0.0 if n < 0 else x[n]  # noqa: E731

        for ref, model, nets in self.logic:
            model(self, ref, nets)

        rhs0 = np.zeros(size)

        def inject(n, i):
            if n >= 0:
                rhs0[n] += i

        for c in self.caps:
            i = c[2] / self.dt * (v(c[0]) - v(c[1]))
            inject(c[0], i)
            inject(c[1], -i)
        drivers = []
        for item in self.out.values():
            if item and item[1] is not None and item[0] >= 0:
                node, volts, rout = item
                drivers.append((node, rout))
                inject(node, volts / rout)
        drivers = tuple(drivers)

        sat = [d["i"] > 1e-7 for d, *_ in self.optos]
        limited = [None] * len(self.optos)
        for _ in range(60):
            key = (tuple(d["on"] for d in self.diodes), drivers, tuple(sat))
            if key not in self.lu:
                if len(self.lu) > 400:
                    self.lu.clear()
                self.lu[key] = self._factor(key, size)
            rhs = rhs0.copy()
            for d in self.diodes:
                if d["on"]:
                    i = d["vf"] * d["g"]
                    if d["a"] >= 0:
                        rhs[d["a"]] += i
                    if d["k"] >= 0:
                        rhs[d["k"]] -= i
            for (_, c, e, *_), lim in zip(self.optos, limited):
                if lim is not None:
                    if c >= 0:
                        rhs[c] -= lim
                    if e >= 0:
                        rhs[e] += lim
            new = self.lu[key] @ rhs
            nv = lambda n: 0.0 if n < 0 else new[n]  # noqa: E731
            changed = False
            for d in self.diodes:
                vd = nv(d["a"]) - nv(d["k"])
                d["i"] = max(0.0, (vd - d["vf"]) * d["g"]) if d["on"] else 0.0
                want = vd > d["vf"]
                if want != d["on"]:
                    d["on"], changed = want, True
            for k, (d, c, e, ctr, ron) in enumerate(self.optos):
                if sat[k] and (nv(c) - nv(e)) / ron > ctr * d["i"] + 1e-9:
                    sat[k], limited[k], changed = False, ctr * d["i"], True
            if not changed:
                break
        self.x = new
        self.t += self.dt
        if self.watch:
            self.trace.append((self.t, *(self[w] for w in self.watch)))

    def run(self, seconds):
        for _ in range(int(round(seconds / self.dt))):
            self.step()
        return self

    # helpers for the IC models
    def volts(self, net_name):
        return self[net_name]

    def push(self, ref, net_name, volts, rout=OPAMP_ROUT, pin=""):
        # keyed by pin as well: two open collectors of one IC can sit on the same wired-AND net
        self.out[f"{ref}.{pin}:{net_name}"] = (self.node(net_name), volts, rout)


# ----------------------------------------------------------------------------------------
# IC models. Pin numbers, not names, so a wrong pin table in parts.py shows up here.
# ----------------------------------------------------------------------------------------
DNP = {"C411", "C421", "C431"}


def _gate(units, func, vcc=14, schmitt=False):
    def model(sim, ref, n):
        supply = sim.volts(n[vcc]) - sim.volts(n[7])
        for *ins, out in units:
            if supply < 2.0:
                sim.push(ref, n[out], 0.0, 1e6)
                continue
            bits = []
            for i in ins:
                key = (ref, i)
                volts = sim.volts(n[i])
                was = sim.state.get(key, volts > supply / 2)
                hi, lo = (0.54, 0.33) if schmitt else (0.5, 0.5)
                bit = volts > (lo if was else hi) * supply
                sim.state[key] = bit
                bits.append(bit)
            sim.push(ref, n[out], supply if func(bits) else 0.0)
    return model


def _nand(bits):
    return not all(bits)


def _comparator(sim, ref, n):
    alive, regulated = sim.volts(n[3]) > 2.0, sim.volts(n[3]) > 4.7  # ignore the rail collapsing at switch-off
    for minus, plus, out in ((4, 5, 2), (6, 7, 1), (8, 9, 14), (10, 11, 13)):
        # Input common mode is VCC-2. Outside that the output is only right if the other
        # input is inside it, so a threshold up there would be a design error.
        assert not (regulated and min(sim.volts(n[minus]), sim.volts(n[plus])) > sim.volts(n[3]) - 1.9), \
            f"{ref}: both inputs above common-mode range"
        low = alive and sim.volts(n[plus]) < sim.volts(n[minus])
        sim.push(ref, n[out], 0.0 if low else None, 50.0, pin=out)


def _tlv3012(sim, ref, n):
    vcc = sim.volts(n[6])
    alive = vcc > 1.8
    assert vcc < 5.5, f"{ref}: supply {vcc:.2f} V"
    sim.push(ref, n[5], 1.242 if alive else None, 500.0)
    diff = sim.volts(n[3]) - sim.volts(n[4])
    was = sim.state.get(ref, False)
    now = alive and diff > (-0.003 if was else 0.003)
    sim.state[ref] = now
    sim.push(ref, n[1], (vcc if now else 0.0) if alive else None, 40.0)


def _ldo(sim, ref, n):
    vin = sim.volts(n[1])
    sim.push(ref, n[3], min(5.0, vin - 0.4) if vin > 2.5 else None, 0.2)
    sim.push(ref, n[1], 0.0, 1000.0)


def _supervisor(sim, ref, n):
    vdd = sim.volts(n[3])
    if vdd < 4.55:
        sim.state[ref] = sim.t
    done = vdd >= 4.55 and sim.t - sim.state.get(ref, sim.t) > 0.2
    sim.push(ref, n[2], vdd if done else 0.0)


def _tlc555(sim, ref, n):
    vdd = sim.volts(n[8])
    if vdd < 2:
        return sim.push(ref, n[3], 0.0)
    ctrl = 2 / 3 * vdd
    sim.push(ref, n[5], ctrl, 33e3)
    q = sim.state.get(ref, False)
    if sim.volts(n[4]) < 1.1:
        q = False
    elif sim.volts(n[2]) < ctrl / 2:
        q = True
    elif sim.volts(n[6]) > ctrl:
        q = False
    sim.state[ref] = q
    return sim.push(ref, n[3], vdd if q else 0.0)


def _high_side(sim, ref, n):
    vs, on = sim.volts(n[8]), sim.volts(n[1]) > 1.8
    # current limit as set by the resistor actually fitted on CL
    out = sim.volts(n[7])
    load = (vs - out) / 0.2
    sim.push(ref, n[7], vs if on and vs > 4 else 0.0, 0.2 if on else 20e3)
    sim.push(ref, n[1], 0.0, 175e3)
    sim.push(ref, n[3], 0.0 if on and load < 0.004 else None, 100.0)


def _nmos(sim, ref, n):
    sim.push(ref, n[3], 0.0 if sim.volts(n[1]) - sim.volts(n[2]) > 2.0 else None, 5.0)


_LVC1G14 = {5: "vcc"}


def _lvc1g14(sim, ref, n):
    vcc = sim.volts(n[5])
    volts = sim.volts(n[2])
    was = sim.state.get(ref, True)
    now = volts > (0.3 if was else 0.6) * vcc
    sim.state[ref] = now
    sim.push(ref, n[4], vcc if vcc > 1.65 and not now else 0.0)


_QUAD = [(1, 2, 3), (4, 5, 6), (9, 10, 8), (12, 13, 11)]
MODELS = {
    "74HC00": _gate(_QUAD, _nand),
    "74HC86": _gate(_QUAD, lambda b: b[0] != b[1]),
    "74HC14": _gate([(1, 2), (3, 4), (5, 6), (9, 8), (11, 10), (13, 12)], _nand, schmitt=True),
    "74HC20": _gate([(1, 2, 4, 5, 6), (9, 10, 12, 13, 8)], _nand),
    "74HC30": _gate([(1, 2, 3, 4, 5, 6, 11, 12, 8)], _nand),
    "LM2901": _comparator,
    "TLV3012": _tlv3012,
    "TPS7B6950": _ldo,
    "TLV809I50": _supervisor,
    "TLC555": _tlc555,
    "TPS1H200A": _high_side,
    "2N7002": _nmos,
    "74LVC1G14": _lvc1g14,
}
