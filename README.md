# TSAL, student version

**Project by Adityaraj Dawar**

Two small boards for the Tractive System Active Light of a Formula Student electric car. No microcontroller, only gates,
comparators and a 555. Made for a 400 V pack (600 V maximum), 12 V LV and relays with a normally-open auxiliary contact.

| Board | Goes in | Does |
|---|---|---|
| `red-board` | inverter / DC-link enclosure | flashes red at 3.5 Hz above 54 V |
| `green-board` | accumulator container | green, and the cockpit "TS off" light, only when it's safe |

**Status:** schematics done and simulated, both PCBs placed and routed, DRC clean. **Nothing has been built or tested.**

![Green board](green-board/board-top.png)

This design was made with the help of an AI tool. Work through [HOW_IT_WORKS.md](HOW_IT_WORKS.md) with a calculator
before you use it, tell your team where it came from, and change what you don't agree with.

## Files

| | |
|---|---|
| `*/tsal-*.kicad_sch` and `.pdf` | the schematics |
| `*/tsal-*.kicad_pcb` | the boards, 2 layers. Red 80 x 112 mm, green 125 x 120 mm |
| `*/gerbers/` | what you send to the fab |
| `*/tsal-*.kicad_dru` | the 600 V spacing rules. KiCad checks them for you |
| `bom.csv` | parts for both boards |
| [HOW_IT_WORKS.md](HOW_IT_WORKS.md) | every block, with the math |
| [BENCH_TEST.md](BENCH_TEST.md) | what to measure before it goes in the car |
| `check/` | simulates the netlists: `pip install numpy`, then `python check/simulate.py` |

## The layout

Everything starting with `TS_` is above the upper dashed line, everything LV below the lower one, and only the opto crosses. The
TS side was laid out by hand, the LV tracks come from an autorouter. They work, but they aren't pretty. Good practice: move
a few of them yourself.

If you change something, keep to these:

1. The eight 15k and the six 249k stay in order. Fold a row back and you put 600 V next to 0 V.
2. Nothing between the dashed lines. No tracks, no ground pour, no text.
3. 100n capacitors stay next to their ICs.
4. Run the DRC until it shows zero. It knows the TS to LV rules: 9.5 mm through air, 20 mm over the surface around the slot.
   The 20 mm rule gets very slow with filled ground pours. Unfill all zones first (Ctrl+B), run it, then fill them again (B).

**Ordering:** zip each `gerbers` folder. 2 layers, 1.6 mm, 1 oz. Tell the fab that the long slot is milled and not plated, and check
it in their preview.

## Check before you order

* **Your relays.** The aux contact gets 4.3 mA at 5 V. Good for a Gigavac GX14 or GV200. **Not for a TE EV200**, which wants
  100 mA at 8 V. The contact has to be mechanically linked to the main contacts.
* **Your pack.** Under 120 V nominal the red limit is half the nominal voltage (EV4.10.2), so R117 has to change.
* **Your LV.** 12 V only. At 24 V the surge protection is wrong.
* **The lamp fuses** F140, F500 and F510: hold 0.5 A, 24 V or more. Short the lamp output on the bench and check that the
  MOSFET survives.
* **The TS tap** needs its own fuse, rated 600 V **DC**, at the tap.
* **Conformal coating** over the opto and the slot, both sides. At 600 V the opto body alone isn't enough.
* **TLP291 pinout.** Checked only against KiCad's symbol. Check it against the Toshiba datasheet.
* **Your rulebook.** Written against FS Rules 2026 v1.0 and Formula Bharat 2027 V1.4.
