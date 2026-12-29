# How it works

Read this with the schematic PDFs open. Do the calculations yourself, a scrutineer will ask for them.
Red board numbers are used (R111). The green board has the same detector with 2xx numbers.

## 1. TS detector (both boards)

**Question it answers:** is there more than about 54 V?

The divider is 6 x 249k = 1494k on top and R117 = 35.7k at the bottom. The comparator compares the tap with 1.242 V.
R119 (2.05M) from the output back to the tap adds hysteresis.

```
rising:   I = 1.242/35.7k + 1.242/2.05M          = 35.4 uA
          V = 1.242 + 1494k x 35.4 uA            = 54.1 V
falling:  I = 1.242/35.7k - (4.1 - 1.242)/2.05M  = 33.4 uA
          V = 1.242 + 1494k x 33.4 uA            = 51.1 V
```

* **Why not 60 V?** Resistors, reference and comparator all have errors. With everything wrong in the bad direction this one
  trips at 57.0 V, still under 60.
* **Why six resistors?** A 1206 may see 200 V. Six share 600 V, so 100 V each. If one shorts, the board trips early (45.5 V)
  and not late.
* **Why hysteresis?** Without it the light would flicker while the voltage creeps through 54 V.

**Its supply** also comes from the TS: 8 x 15k into a 4.1 V shunt (U101). So whenever there's dangerous voltage the detector
is powered. At 600 V: (600 - 4.8)/120k = 5 mA, and 0.37 W in each 1 W resistor.

**The opto** U103 carries the signal across the gap. `HV_RAW_N` is **low** when there's voltage.

## 2. LV supply

Fuse, then surge diode, then reverse polarity diode, then a 7805. The surge diode comes after the fuse, so if it fails
short the fuse blows. Swap the battery wires and nothing happens.

## 3. Red board: flasher

U104 turns `HV_RAW_N` into `HV_PRESENT`, which releases the reset of the 555. The capacitor charges and discharges through the
same resistor, so on and off times are equal:

```
f = 1 / (2 x ln2 x 205k x 1u) = 3.5 Hz        rule: 2 to 5 Hz
```

This only works with a CMOS 555. If the sense signal breaks or is stuck at 5 V, the light is off, which is the safe state the
rules ask for (EV4.10.11).

## 4. Green board: is a relay closed?

Two questions for each relay:

| Signal | From | High means |
|---|---|---|
| `x_CLOSED` | aux contact | the relay **is** closed |
| `x_DRIVEN` | opto across the coil | the relay **should be** closed |

The contact switches to ground. Current when closed: (5 - 0.6)/1k = 4.4 mA.

* Wire shorted to ground reads as "closed", so green goes off. Good.
* Wire broken reads as "open". You only notice when the relay closes the next time, then it latches. FS EV4.10.13 allows
  exactly that. This is the biggest thing this version gives up compared to the big one.

An XOR gate compares the two: `x_WRONG = x_CLOSED xor x_DRIVEN`.

## 5. Fault timer and latch

`BAD` is high if any relay is wrong, or if both AIRs are driven but there's no TS voltage (`NO_HV`). By EV5.7.1 the second AIR
closes at 95 % pre-charge, so no voltage there means a broken sense wire.

A relay needs some milliseconds to move, so for a moment "driven" and "closed" always disagree. R401 and C401 wait that out:

```
t = 270k x 1u x ln(5 / (5 - 2.7)) = 210 ms
```

The gate threshold and the capacitor both vary, so a real board is between 88 and 413 ms. Your relays, with their flyback
diodes, have to open and close faster than 88 ms. **Measure that.**

After the delay the latch (two NAND gates, U305) sets and stays set. Only `POR_N` clears it, and that happens only when the LV is
switched on. No button, because EV4.10.15 says power cycle only.

## 6. Green gate

```
GREEN = all relays open  AND  no TS voltage  AND  latch not set
```

The contacts go straight into this gate, so a welded relay turns green off within milliseconds. The timer only decides whether
it **stays** off.

## 7. Lamp switches

A small NPN pulls the gate of a P-channel MOSFET down, and the MOSFET connects the lamp to 12 V.

```
gate voltage = 12 x 10k / (10k + 6.8k) = 7.1 V      MOSFET limit: 20 V
```

Why switch the plus side? If you switched the minus side and the lamp wire touched the chassis, the lamp would turn **on**. A green
light that's on by accident is the worst thing this circuit could do. So the lamps need a common minus.

## Questions to practise

1. What happens to both lights if the LV fuse blows?
2. AIR+ welds shut and the DC-link discharges. Which lights are on?
3. The green sense wire breaks while parked. When do you find out?
4. Can both lights be on at once? Are you allowed to prevent it? (EV4.10.6)
5. What would change if R117 were 5 % too low?

Answers: 1. Both off. 2. None, and the fault is latched. 3. At the next start, just after the second AIR closes. 4. Yes, with a
charged DC-link behind open AIRs, and no. 5. The threshold goes up about 5 %, to 57 V nominal. The worst case then
gets to about 60 V, which is too much.
