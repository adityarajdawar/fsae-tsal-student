# Bench test

**Above 60 V you need a trained person next to you, HV gloves, and your team's HV procedure.** Limit the HV supply to
20 mA. After switching off, measure before you touch. The whole area above the slot is live, the "4 V" parts too.

Write numbers, not ticks.

## 1. Without power

- [ ] Resistance TS+ to LV ground, TS- to LV ground: open circuit
- [ ] Insulation test at 500 V, both TS pins against all LV pins: ______ Mohm
- [ ] Slot clean, no solder in the gap

## 2. LV only, 12 V, limit 200 mA

- [ ] 5 V rail: ______ V (4.8 to 5.2)
- [ ] Red board: lamp off, not even a blink at switch-on
- [ ] Green board, relays plugged in and off: green and cockpit light on. Not even a blink if a relay is already closed at switch-on
- [ ] Battery wires swapped: nothing happens, works again when swapped back

## 3. Threshold, both boards

| | Red | Green | Allowed |
|---|---|---|---|
| Trips going up | ____ V | ____ V | 51 to 57 V |
| Releases going down | ____ V | ____ V | 48 to 54 V |

- [ ] Flash rate at TP2 on the red board: ______ Hz (2 to 5)
- [ ] After coating: maximum TS voltage for 10 minutes, 2512 resistors below 100 degC

## 4. Relays

- [ ] Aux contact against coil on a scope. Slowest close: ______ ms, slowest open: ______ ms. **Both must be under 88 ms.**
- [ ] 20 normal starts and stops: green comes back every time, FAULT never lights

## 5. Faults

After each one: repair it, green must **stay off**, then switch the LV off for 5 seconds and on again, green must come back.

| Fault | Green off | Stays off | Comes back |
|---|---|---|---|
| Contact closed by hand, coil off (each relay) | | | |
| Coil on, contact stays open (each relay) | | | |
| Contact wire to ground (each relay) | | | |
| Contact wire open, then switch the relay on (each relay) | | | |
| Coil sense wire open, then switch the relay on | | | |
| J201 unplugged (**HV off first**), then a normal start | | | |

## 6. Lamp outputs

- [ ] Lamp output to ground for 10 s: MOSFET not damaged, lamp works again afterwards
- [ ] Cockpit output to ground: TSAL green still on

Tested by ______________  Date ____________  Board no. ______
