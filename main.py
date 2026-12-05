"""main.py — Entry point for "Bachet's Balance — Two-Pan Weighing".

Run with (no arguments required):

    python main.py

Assignment #4 (Project Part II) — Bahria University, Islamabad.
Author: Raahim Naveed Butt · 01-134242-107 · BSCS-5C.

All game logic lives in bachet_core.py (pure, testable) and all presentation
in game.py; this file only boots the Tkinter root window.
"""

from game import run


def main() -> None:
    """Start the application. Kept as a function so tests could import it."""
    run()


if __name__ == "__main__":
    main()
