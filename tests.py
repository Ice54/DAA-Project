"""tests.py — unittest suite for bachet_core (run: python -m unittest tests -v).

Covers every required assertion from the project specification:
    * greedy_bachet / dc_bachet on 40, 1, 4, 13 and n <= 0
    * balanced_ternary round-trip identity
    * solve_placement validity + optimality for EVERY target 1..40
    * explicit placements for targets 2, 5, 40; target 0 -> empty pans
    * is_solvable False when target > 40 with only 4 weights
    * par, check_solution, format_equation, max_reachable
"""

import unittest

from bachet_core import (
    balanced_ternary,
    check_solution,
    dc_bachet,
    format_equation,
    greedy_bachet,
    is_solvable,
    max_reachable,
    par,
    solve_placement,
)


class TestBachetCore(unittest.TestCase):
    """Test harness for the pure-logic module used by the game."""

    # ---------- Algorithm 1 (Greedy) & Algorithm 2 (Decrease & Conquer) ----

    def test_greedy_and_dc_match_for_40(self) -> None:
        """Both Part I algorithms must return [1, 3, 9, 27] for n = 40."""
        self.assertEqual(greedy_bachet(40), [1, 3, 9, 27])
        self.assertEqual(dc_bachet(40), [1, 3, 9, 27])

    def test_small_values(self) -> None:
        """Spot checks required by the spec."""
        self.assertEqual(greedy_bachet(1), [1])
        self.assertEqual(greedy_bachet(4), [1, 3])
        self.assertEqual(greedy_bachet(13), [1, 3, 9])
        self.assertEqual(dc_bachet(1), [1])
        self.assertEqual(dc_bachet(4), [1, 3])
        self.assertEqual(dc_bachet(13), [1, 3, 9])

    def test_nonpositive_returns_empty(self) -> None:
        """n <= 0 returns [] for both algorithms."""
        for n in (0, -1, -40):
            self.assertEqual(greedy_bachet(n), [])
            self.assertEqual(dc_bachet(n), [])

    def test_algorithms_agree_up_to_100(self) -> None:
        """Greedy and D&C produce identical sets across a wide range."""
        for n in range(1, 101):
            self.assertEqual(greedy_bachet(n), dc_bachet(n), msg=f"n={n}")

    def test_weights_are_powers_of_three(self) -> None:
        """Each returned weight is 3^i and covers 1..n minimally."""
        w = greedy_bachet(121)
        self.assertEqual(w, [1, 3, 9, 27, 81])
        self.assertGreaterEqual(sum(w), 121)          # covers the demand
        self.assertLess(sum(w[:-1]), 121)             # dropping last is short

    # ---------------- Balanced ternary -------------------------------------

    def test_balanced_ternary_known_values(self) -> None:
        """Hand-computed digit strings (least-significant first)."""
        self.assertEqual(balanced_ternary(0), [])
        self.assertEqual(balanced_ternary(1), [1])
        self.assertEqual(balanced_ternary(2), [-1, 1])      # 2 = -1 + 3
        self.assertEqual(balanced_ternary(3), [0, 1])
        self.assertEqual(balanced_ternary(5), [-1, -1, 1])  # 5 = -1 -3 +9
        self.assertEqual(balanced_ternary(40), [1, 1, 1, 1])  # 40 = 1+3+9+27

    def test_balanced_ternary_roundtrip(self) -> None:
        """sum(digits[i] * 3**i) must reconstruct n for 1..200."""
        for n in range(1, 201):
            digits = balanced_ternary(n)
            rebuilt = sum(d * 3 ** i for i, d in enumerate(digits))
            self.assertEqual(rebuilt, n, msg=f"n={n}, digits={digits}")
            self.assertTrue(all(d in (-1, 0, 1) for d in digits))

    # ---------------- Placement solver --------------------------------------

    def test_explicit_placements(self) -> None:
        """The exact placements demanded by the specification."""
        four = [1, 3, 9, 27]
        self.assertEqual(solve_placement(2, four), ([1], [3]))
        self.assertEqual(solve_placement(40, four), ([], [27, 9, 3, 1]))
        self.assertEqual(solve_placement(5, four), ([1, 3], [9]))

    def test_target_zero_empty_pans(self) -> None:
        """Target 0 -> both pans empty (nothing to weigh)."""
        left, right = solve_placement(0, [1, 3, 9, 27])
        self.assertEqual(left, [])
        self.assertEqual(right, [])

    def test_solve_all_targets_1_to_40(self) -> None:
        """For every target 1..40 the placement is valid AND optimal."""
        weights = greedy_bachet(40)                    # [1, 3, 9, 27]
        self.assertEqual(weights, [1, 3, 9, 27])
        for t in range(1, 41):
            left, right = solve_placement(t, weights)
            self.assertTrue(check_solution(t, left, right),
                            msg=f"invalid for target {t}: {left} | {right}")
            used = len(left) + len(right)
            self.assertEqual(used, par(t, weights),
                             msg=f"non-optimal for target {t}")
            # No weight may appear twice.
            pool = left + right
            self.assertEqual(len(pool), len(set(pool)))
            # Every used weight must actually be available.
            self.assertTrue(all(w in weights for w in pool))

    def test_is_solvable_boundaries(self) -> None:
        """Four weights cover 1..40; 41 is impossible, 0/negative invalid."""
        four = [1, 3, 9, 27]
        self.assertTrue(is_solvable(40, four))
        self.assertFalse(is_solvable(41, four))        # target > 40 -> False
        self.assertFalse(is_solvable(0, four))
        self.assertFalse(is_solvable(-5, four))
        self.assertFalse(is_solvable(2, [3, 9]))       # gap without 1 g

    # ---------------- Par / equation formatting -----------------------------

    def test_par_values(self) -> None:
        """Par equals the number of non-zero balanced-ternary digits."""
        four = [1, 3, 9, 27]
        self.assertEqual(par(40, four), 4)
        self.assertEqual(par(27, four), 1)
        self.assertEqual(par(26, four), 2)             # 26 = 27 - 1
        self.assertEqual(par(0, four), 0)

    def test_format_equation(self) -> None:
        """Equation strings render exactly as in the spec example."""
        self.assertEqual(format_equation(40, [], [27, 9, 3, 1]),
                         "40 + 0 = 27 + 9 + 3 + 1")
        self.assertEqual(format_equation(2, [1], [3]), "2 + 1 = 3")
        self.assertEqual(format_equation(5, [3, 1], [9]), "5 + 3 + 1 = 9")

    def test_max_reachable_formula(self) -> None:
        """k weights reach at most (3^k - 1)/2 amounts."""
        self.assertEqual(max_reachable(1), 1)
        self.assertEqual(max_reachable(2), 4)
        self.assertEqual(max_reachable(3), 13)
        self.assertEqual(max_reachable(4), 40)         # why k = 4 suffices
        # Minimality: 3 weights cannot cover 40 grams.
        self.assertLess(max_reachable(3), 40)


if __name__ == "__main__":
    unittest.main(verbosity=2)
