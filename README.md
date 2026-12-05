# Bachet's Balance — Two-Pan Weighing

**Assignment #4 (Project Part II)** · Bahria University, Islamabad
**Author:** Raahim Naveed Butt · **Reg:** 01-134242-107 · **Class:** BSCS-5C

An interactive GUI game built on **Bachet's Weights**: find the fewest weights
that can measure any whole amount from 1 to *n* grams on a two-pan balance.
The answer is powers of three — `{1, 3, 9, 27}` for *n = 40* — and the game
makes you *feel* why.

---

## Prerequisites

* **Python 3.10+** (tested on 3.10–3.12) — nothing else.
* Standard library only: `tkinter`, `math`, `random`, `time`, `dataclasses`,
  `typing`, `unittest`. **No pip installs.** Tkinter ships with the official
  Windows installer of Python (tick "tcl/tk" during install).
* No external images, sounds or fonts — every graphic is drawn with Canvas
  primitives (lines, polygons, ovals, arcs, text).

## How to run

```bash
python main.py            # start the game (no arguments needed)
```

Run the test suite (14 tests, all must pass):

```bash
python -m unittest tests -v
```

## Controls

| Action                | How                                                        |
|-----------------------|------------------------------------------------------------|
| Move a weight         | **Drag** it onto the left pan, right pan, or back to tray  |
| …or cycle it          | **Click** a token: Tray → Left pan → Right pan → Tray      |
| Drop outside a zone   | Token snaps back to the tray (never lost/crashes)          |
| Hint                  | Flashes the next optimal weight + toast (−25 score)        |
| Reset                 | Returns all weights to the tray, resets the move counter   |
| Auto-Solve            | Replays the balanced-ternary solution one weight per 500 ms|
| Next Level            | Enabled only after the current level is balanced           |
| Help                  | Rules + author + viva facts                                |

## Levels

Available weights each level = `greedy_bachet(weight_limit)` — the set grows
exactly as the algorithm proves it should.

| # | Target (g) | Weight limit | Mystery? | Weights available |
|---|-----------|--------------|----------|--------------------|
| 1 | 1  | 1  | – | [1] |
| 2 | 2  | 3  | – | [1, 3] |
| 3 | 4  | 3  | – | [1, 3] |
| 4 | 5  | 9  | – | [1, 3, 9] |
| 5 | 8  | 9  | – | [1, 3, 9] |
| 6 | 13 | 9  | – | [1, 3, 9] |
| 7 | 14 | 27 | **?** | [1, 3, 9, 27] |
| 8 | 20 | 27 | – | [1, 3, 9, 27] |
| 9 | 30 | 27 | **?** | [1, 3, 9, 27] |
|10 | 40 | 27 | – | [1, 3, 9, 27] |

**Scoring per level:** `max(0, 100 − 10·max(0, moves − par) − 25·hints)`,
where `par` = number of non-zero digits of the target in balanced ternary.
Mystery levels hide the object's mass; the status line tells you only which
pan is lower — that is the puzzle.

## Game rules

1. The mystery object always sits on the **left** pan.
2. A weight may go on **either** pan: far pan adds, object pan subtracts.
3. You win when `target + sum(left) == sum(right)`.
4. Each placement that changes a token's zone counts as one move.

## How the algorithms are used in the game

| Core function (bachet_core.py) | Where the game calls it |
|--------------------------------|--------------------------|
| `greedy_bachet(n)`             | Builds each level's inventory (`weight_limit`) and the live info-panel line `GreedyBachet(40) = [1, 3, 9, 27] (4 iterations)` |
| `dc_bachet(n, p)`              | Info-panel line `DCBachet(40, 1) = [1, 3, 9, 27] (5 calls)` — computed by real recursion, never hardcoded |
| `balanced_ternary(n)`          | Turns the target into signed base-3 digits: digit +1 → right pan, −1 → left pan, 0 → tray |
| `solve_placement(target, W)`   | Powers both **Hint** (first misplaced optimal weight) and **Auto-Solve** (step-by-step replay) |
| `check_solution(...)`          | Win detection after every settled placement |
| `par(target, W)`               | HUD "Par" value and the scoring formula |
| `format_equation(...)`         | Victory banner, e.g. `Balanced!  40 + 0 = 27 + 9 + 3 + 1` |

### Physics / animation

`diff = R − (X + L)`; equilibrium angle `= 10·tanh(diff/8)` degrees; the beam
eases toward it every frame (`angle += (target − angle) × 0.22`, 16 ms ticks),
so the scale visibly tilts and settles smoothly.

## Viva cheat-sheet

* Each weight has **3 states** (left / off / right) → k weights weigh at most
  **(3^k − 1)/2** amounts. For n = 40: (3^k − 1)/2 ≥ 40 → **k = 4**.
* One-pan-only weighing would need 1, 2, 4, 8, 16, 32 → **6 weights** instead
  of 4 (binary vs balanced ternary).
* Greedy: `S←0; while S<n: w←2S+1; add w; S←S+w` — Θ(log n) time, Θ(1) space.
* Decrease & Conquer: `DCBachet(n,p) = [p] + DCBachet(⌈(n−1)/3⌉, 3p)` —
  Θ(log n) time, Θ(log n) stack frames.
* Both return `[1, 3, 9, 27]` for n = 40; the game verifies this via
  `python -m unittest tests -v`.

## File map

```
bachet_core.py   pure logic, zero Tkinter imports (the "brain")
game.py          Tkinter GUI: HUD, canvas scale, drag/click input, dialogs
main.py          entry point — python main.py
tests.py         unittest suite for bachet_core
README.md        this file
```
