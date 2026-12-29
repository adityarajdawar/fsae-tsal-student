# Simulation results

From `simulate.py`, simple models, not a bench test. 60 of 60 passed.

| Check | Result | |
|---|---|---|
| red: 0 V, lamp stays off | max 0.0 V | pass |
| red: 60 V, LV 9.0 V, flash rate and duty | 3.45 Hz, 51 % | pass |
| red: 60 V, LV 12.0 V, flash rate and duty | 3.45 Hz, 51 % | pass |
| red: 60 V, LV 14.6 V, flash rate and duty | 3.45 Hz, 51 % | pass |
| red: flash rate with C131 = 0.77u | 4.47 Hz | pass |
| red: flash rate with C131 = 1.27u | 2.72 Hz | pass |
| red: sense signal shorted to 5 V, lamp off (FB EV4.10.12) | 0.0 Hz | pass |
| red: trips at, nominal | 54.3 V, releases at 51.0 V | pass |
| red: trips at, resistors all 1 % wrong, plus reference and offset | 57.0 V | pass |
| red: trips at, one 249k shorted | 45.5 V | pass |
| green: trips at, nominal | 54.3 V, releases at 51.0 V | pass |
| green: trips at, resistors all 1 % wrong, plus reference and offset | 57.0 V | pass |
| green: trips at, one 249k shorted | 45.5 V | pass |
| green: closed none, TS 0 V | ON | pass |
| green: closed none, TS 400 V | off | pass |
| green: closed AIRP, TS 0 V | off | pass |
| green: closed AIRP, TS 400 V | off | pass |
| green: closed AIRN, TS 0 V | off | pass |
| green: closed AIRN, TS 400 V | off | pass |
| green: closed AIRP+AIRN, TS 0 V | off | pass |
| green: closed AIRP+AIRN, TS 400 V | off | pass |
| green: closed PRE, TS 0 V | off | pass |
| green: closed PRE, TS 400 V | off | pass |
| green: closed AIRP+PRE, TS 0 V | off | pass |
| green: closed AIRP+PRE, TS 400 V | off | pass |
| green: closed AIRN+PRE, TS 0 V | off | pass |
| green: closed AIRN+PRE, TS 400 V | off | pass |
| green: closed AIRP+AIRN+PRE, TS 0 V | off | pass |
| green: closed AIRP+AIRN+PRE, TS 400 V | off | pass |
| normal drive, LV 9.0 V, nominal: before / during / after | True False True | pass |
| normal drive, LV 12.0 V, nominal: before / during / after | True False True | pass |
| normal drive, LV 14.6 V, nominal: before / during / after | True False True | pass |
| normal drive, LV 9.0 V, fault timer at its shortest, 88 ms: before / during / after | True False True | pass |
| normal drive, LV 12.0 V, fault timer at its shortest, 88 ms: before / during / after | True False True | pass |
| normal drive, LV 14.6 V, fault timer at its shortest, 88 ms: before / during / after | True False True | pass |
| car pushed, 200 V back-EMF for 10 s: no latch, green comes back | False True | pass |
| AIRP welded: green off within 30 ms | True | pass |
| AIRP welded: latches / stays / clears by LVS cycle | True True True | pass |
| AIRP doesn't close: latches / stays / clears by LVS cycle | True True True | pass |
| AIRP contact wire to ground: latches / stays / clears by LVS cycle | True True True | pass |
| AIRP contact wire open, next time it closes (green before that: True): latches / stays / clears by LVS cycle | True True True | pass |
| AIRP contact wire to 12 V: 5 V rail, latch at next close | 5.00 V True | pass |
| AIRP coil sense wire open: latches / stays / clears by LVS cycle | True True True | pass |
| AIRN welded: green off within 30 ms | True | pass |
| AIRN welded: latches / stays / clears by LVS cycle | True True True | pass |
| AIRN doesn't close: latches / stays / clears by LVS cycle | True True True | pass |
| AIRN contact wire to ground: latches / stays / clears by LVS cycle | True True True | pass |
| AIRN contact wire open, next time it closes (green before that: True): latches / stays / clears by LVS cycle | True True True | pass |
| AIRN contact wire to 12 V: 5 V rail, latch at next close | 5.00 V True | pass |
| AIRN coil sense wire open: latches / stays / clears by LVS cycle | True True True | pass |
| PRE welded: green off within 30 ms | True | pass |
| PRE welded: latches / stays / clears by LVS cycle | True True True | pass |
| PRE doesn't close: latches / stays / clears by LVS cycle | True True True | pass |
| PRE contact wire to ground: latches / stays / clears by LVS cycle | True True True | pass |
| PRE contact wire open, next time it closes (green before that: True): latches / stays / clears by LVS cycle | True True True | pass |
| PRE contact wire to 12 V: 5 V rail, latch at next close | 5.00 V True | pass |
| PRE coil sense wire open: latches / stays / clears by LVS cycle | True True True | pass |
| TS sense wire open, normal start: latches / stays / clears by LVS cycle | True True True | pass |
| HV signal stuck at 5 V, normal start: latches / stays / clears by LVS cycle | True True True | pass |
| switch-on with AIR+ already welded: green never on | 20 us, then max 0.0 V | pass |
