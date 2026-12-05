"""bachet_core.py — Pure logic for Bachet's Weights (Two-Pan Balance).

This module contains ZERO Tkinter imports: it is the testable "brain" of the
game and implements exactly the two algorithms analysed in Assignment #3
(Project Part I):

    Algorithm 1 - Greedy:            greedy_bachet(n)   -> [1, 3, 9, 27, ...]
    Algorithm 2 - Decrease & Conquer: dc_bachet(n, p)    -> [1, 3, 9, 27, ...]

plus the balanced-ternary solver that turns a target mass into a concrete
two-pan placement.

Mathematical facts used throughout (these are the likely viva answers):

    * With k weights on a TWO-PAN balance each weight has 3 states
      (left pan / off / right pan), so k weights can weigh at most
      (3^k - 1) / 2 distinct positive amounts.
    * Therefore the minimum number of weights for n grams is the smallest k
      with (3^k - 1) / 2 >= n.  For n = 40:  k = 4  ->  {1, 3, 9, 27}.
    * Every placement corresponds to writing the target in BALANCED TERNARY,
      i.e. as a sum of signed powers of 3: digits in {-1, 0, +1}.
    * Both algorithms run in Theta(log n) time; greedy uses Theta(1) extra
      space, D&C uses Theta(log n) stack frames.
"""

from math import ceil
from typing import List, Tuple

__all__ = [
    "greedy_bachet",
    "dc_bachet",
    "balanced_ternary",
    "solve_placement",
    "is_solvable",
    "check_solution",
    "par",
    "format_equation",
    "max_reachable",
]


def greedy_bachet(n: int) -> List[int]:
    """Part I Algorithm 1 (Greedy). Returns the minimal weight set for
    measuring every whole amount from 1 up to n grams on a two-pan balance.

    Pseudocode (as submitted in Assignment #3):
        S <- 0 ; W <- []
        while S < n:
            w <- 2*S + 1        # largest weight that keeps the range contiguous
            append w to W
            S <- S + w          # new reachable range is 1..S
        return W

    The chosen weights are always 1, 3, 9, 27, ... = 3^i because
    2*(1+3+...+3^(i-1)) + 1 = 3^i.

    :param n: maximum amount to be measurable (grams). n <= 0 gives [].
    :return: ascending list of powers of 3 covering 1..n.
    """
    s: int = 0                 # S: everything in 1..S is currently weighable
    weights: List[int] = []    # W: the weight set under construction
    while s < n:               # stop once the range covers the demand n
        w: int = 2 * s + 1     # greedy choice: biggest safe next weight
        weights.append(w)
        s += w                 # range extends to S' = S + w = (3^(k)-1)/2
    return weights


def dc_bachet(n: int, p: int = 1) -> List[int]:
    """Part I Algorithm 2 (Decrease-and-Conquer, factor 3).

    Pseudocode (as submitted in Assignment #3):
        DCBachet(n, p):
            if n <= 0: return []
            m <- ceil((n - 1) / 3)          # decrease the problem by factor 3
            return [p] + DCBachet(m, 3*p)   # conquer: scale the next weight x3

    Call as DCBachet(n, 1). Each recursive call shrinks the remaining
    "demand" by a factor of three, which is why the depth is ceil(log_3 n).

    :param n: maximum amount to be measurable (grams). n <= 0 gives [].
    :param p: current power-of-three weight (starts at 1 = 3^0).
    :return: ascending list of powers of 3 covering 1..n (same as greedy).
    """
    if n <= 0:                       # base case: nothing left to cover
        return []
    m: int = ceil((n - 1) / 3)       # decrease step: divide the problem by 3
    return [p] + dc_bachet(m, 3 * p) # conquer step: recurse with weight x3


def balanced_ternary(n: int) -> List[int]:
    """Digits of n in balanced ternary, LEAST-significant first.

    Each digit is in {-1, 0, +1} and digit i multiplies the weight 3**i, so

        n == sum(digits[i] * 3**i for i in range(len(digits)))

    Exact conversion algorithm (do not approximate this):
        while n != 0:
            r = n % 3
            r == 0 -> digit 0, n //= 3
            r == 1 -> digit 1, n  = (n - 1) // 3   (no carry)
            r == 2 -> digit -1, n = (n + 1) // 3   (carry 1 to the next place)

    :param n: integer to convert. n == 0 yields the empty digit list.
    :return: list of digits in {-1, 0, +1}, least significant first.
    """
    digits: List[int] = []
    while n != 0:
        r: int = n % 3                # Python's % keeps r in {0,1,2} for n>=0
        if r == 0:                    # exact multiple of 3 -> digit 0
            digits.append(0)
            n //= 3
        elif r == 1:                  # remainder 1 -> digit +1, subtract it
            digits.append(1)
            n = (n - 1) // 3
        else:                         # remainder 2 -> digit -1, carry +1 up
            digits.append(-1)         # because 2 = (-1) + 1*3
            n = (n + 1) // 3
    return digits


def solve_placement(target: int, weights: List[int]) -> Tuple[List[int], List[int]]:
    """Return (left_pan_weights, right_pan_weights) such that

        target + sum(left) == sum(right)

    using the balanced-ternary expansion of ``target`` over ``weights``.
    Digit +1 means the weight goes on the RIGHT (far) pan, digit -1 means it
    goes on the LEFT (object) pan, digit 0 means it stays in the tray.

    :param target: mass of the object to weigh (grams).
    :param weights: available weight set, e.g. [1, 3, 9, 27].
    :return: (left, right) lists of weight values. ([], []) if impossible.
    """
    if not is_solvable(target, weights):
        return ([], [])               # cannot be done with this set
    left: List[int] = []
    right: List[int] = []
    # Map each available weight to its exponent i (weight == 3**i).
    exponents = {w: _exponent_of_power_of_three(w) for w in weights}
    digits = balanced_ternary(target)
    for i, d in enumerate(digits):    # digit i corresponds to weight 3**i
        w = 3 ** i
        if w not in exponents:
            continue                  # digit beyond the available set (guarded
                                      # by is_solvable, kept for safety)
        if d == 1:                    # +1 -> far/right pan
            right.append(w)
        elif d == -1:                 # -1 -> same side as the object
            left.append(w)
        # d == 0 -> leave the weight in the tray
    # Ordering convention: right pan heaviest-first (reads like a descending
    # sum), left pan ascending so that solve_placement(5, ...) == ([1, 3], [9]).
    right.sort(reverse=True)
    left.sort()
    return (left, right)


def is_solvable(target: int, weights: List[int]) -> bool:
    """True iff ``target`` can be balanced using only ``weights``.

    A set of powers of three starting at 1 covers exactly the amounts
    1..sum(weights); anything outside that (or non-positive) is unsolvable.

    :param target: mass to weigh (grams).
    :param weights: available weight set.
    :return: boolean solvability.
    """
    if target <= 0:
        return False
    total: int = sum(weights)         # reachable range is 1..total
    if target > total:
        return False
    # Require the set to be the canonical powers 1,3,9,... up to total,
    # otherwise gaps could exist (e.g. {3,9} cannot make 1 or 2).
    expected = greedy_bachet(total)
    return sorted(weights) == expected


def check_solution(target: int, left: List[int], right: List[int]) -> bool:
    """Verify a placement obeys the physics of the balance:
    object + left pan must equal right pan.

    :param target: mass of the object (grams).
    :param left: weights placed on the same pan as the object.
    :param right: weights placed on the opposite pan.
    :return: True iff target + sum(left) == sum(right).
    """
    return target + sum(left) == sum(right)


def par(target: int, weights: List[int]) -> int:
    """Optimal number of weights for ``target`` = number of non-zero digits
    in its balanced-ternary form (the popcount of balanced ternary).

    :param target: mass to weigh (grams).
    :param weights: available weight set (unused except for symmetry of the
        API; optimality holds whenever the target is solvable).
    :return: minimum number of weights any solution must use.
    """
    if target <= 0:
        return 0
    return sum(1 for d in balanced_ternary(target) if d != 0)


def format_equation(target: int, left: List[int], right: List[int]) -> str:
    """Render a placement as the human-readable balance equation, e.g.
    ``"40 + 0 = 27 + 9 + 3 + 1"`` (empty pans print as 0).

    :param target: mass of the object (grams).
    :param left: weights on the object's pan.
    :param right: weights on the opposite pan.
    :return: equation string.
    """
    lhs: str = f"{target} + {' + '.join(str(w) for w in left) if left else '0'}"
    rhs: str = " + ".join(str(w) for w in right) if right else "0"
    return f"{lhs} = {rhs}"


def max_reachable(k: int) -> int:
    """Largest whole amount measurable with k two-pan weights: (3^k - 1) / 2.
    Handy for the Help dialog and for tests.

    :param k: number of weights.
    :return: (3**k - 1) // 2.
    """
    return (3 ** k - 1) // 2


def _exponent_of_power_of_three(w: int) -> int:
    """Internal helper: return i where 3**i == w (assumes w is a power of 3).

    :param w: a power-of-three weight value.
    :return: the exponent i; -1 if w is not a power of three.
    """
    i: int = 0
    p: int = 1
    while p < w:
        p *= 3
        i += 1
    return i if p == w else -1
