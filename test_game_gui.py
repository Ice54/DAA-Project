"""test_game_gui.py ? headless GUI tests for BachetGame."""
import tkinter as tk
import unittest
from game import BachetGame, LEVELS
from bachet_core import solve_placement


class TestBachetGameGUI(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.after = lambda ms, func=None, *a: "stub"
        self.game = BachetGame(self.root)

    def tearDown(self):
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    def _solve(self):
        opt_l, opt_r = solve_placement(self.game.target, self.game.weights)
        for t in self.game.tokens:
            if t.value in opt_l:
                t.zone = "left"
            elif t.value in opt_r:
                t.zone = "right"

    def test_every_level_loads(self):
        for i in range(len(LEVELS)):
            self.game.load_level(i)
            self.assertEqual(self.game.level_idx, i)
            self.assertEqual(self.game.target, LEVELS[i][0])
            self.assertEqual(self.game.hide_target, LEVELS[i][2])
            self.assertEqual(self.game.moves, 0)
            self.assertEqual(self.game.hints_used, 0)
            self.assertFalse(self.game.solved)
            self.assertTrue(all(t.zone == "tray" for t in self.game.tokens))

    def test_weights_are_powers_of_three(self):
        for i in range(len(LEVELS)):
            self.game.load_level(i)
            for w in self.game.weights:
                self.assertIn(w, (1, 3, 9, 27))

    def test_auto_solve_wins_every_level(self):
        for i in range(len(LEVELS)):
            self.game.load_level(i)
            self._solve()
            self.game.check_win()
            self.assertTrue(self.game.solved,
                            f"Level {i+1} (target={self.game.target}) not solvable")

    def test_hint_increments_counter(self):
        for i in range(len(LEVELS)):
            self.game.load_level(i)
            self.game.on_hint()
            self.assertEqual(self.game.hints_used, 1, f"Level {i+1}")

    def test_hint_ignored_when_solved(self):
        self.game.load_level(0)
        self.game.solved = True
        before = self.game.hints_used
        self.game.on_hint()
        self.assertEqual(self.game.hints_used, before)

    def test_reset_returns_tokens(self):
        for i in range(len(LEVELS)):
            self.game.load_level(i)
            for t in self.game.tokens:
                t.zone = "right"
            self.game.moves = 7
            self.game.on_reset()
            self.assertEqual(self.game.moves, 0)
            self.assertTrue(all(t.zone == "tray" for t in self.game.tokens))

    def test_next_disabled_until_solved(self):
        self.game.load_level(0)
        self.assertEqual(str(self.game.buttons["Next Level"].cget("state")),
                         "disabled")
        self._solve(); self.game.check_win()
        self.assertEqual(str(self.game.buttons["Next Level"].cget("state")),
                         "normal")

    def test_next_before_solve_does_nothing(self):
        self.game.load_level(0)
        before = self.game.level_idx
        self.game.on_next()
        self.assertEqual(self.game.level_idx, before)

    def test_victory_creates_one_button(self):
        self.game.load_level(len(LEVELS) - 1)
        self.game.solved = True
        self.game.on_next()
        self.assertIsNotNone(self.game._play_again_btn)
        self.assertTrue(self.game._play_again_btn.winfo_exists())

    def test_restart_destroys_play_again(self):
        self.game.load_level(len(LEVELS) - 1)
        self.game.solved = True
        self.game.on_next()
        btn = self.game._play_again_btn
        self.game._restart()
        self.assertIsNone(self.game._play_again_btn)
        self.assertFalse(btn.winfo_exists())
        self.assertEqual(self.game.score, 0)
        self.assertEqual(self.game.level_idx, 0)

    def test_double_victory_then_restart(self):
        self.game.load_level(len(LEVELS) - 1)
        self.game.solved = True
        self.game.on_next()
        first_btn = self.game._play_again_btn
        self.game.on_next(); self.game.on_next()
        self.game._restart()
        self.assertFalse(first_btn.winfo_exists(),
                         "First Play Again orphaned ? Bug 1 regressed")
        self.assertIsNone(self.game._play_again_btn)

    def test_victory_survives_draw(self):
        self.game.load_level(len(LEVELS) - 1)
        self.game.solved = True
        self.game.on_next()
        before = len(self.game.canvas.find_all())
        for _ in range(5):
            self.game.draw()
        self.assertEqual(before, len(self.game.canvas.find_all()),
                         "Victory panel erased by draw() ? Bug 2 regressed")

    def test_mystery_levels_show_question_mark(self):
        for i, (target, _limit, hide) in enumerate(LEVELS):
            self.game.load_level(i)
            hud = self.game.hud_stats.cget("text")
            if hide:
                self.assertIn("?", hud, f"Level {i+1} should hide target")
            else:
                self.assertIn(str(target), hud, f"Level {i+1} should show {target}")

    def test_level_9_is_intentionally_mystery(self):
        self.game.load_level(8)
        self.assertTrue(self.game.hide_target)
        self.assertEqual(self.game.target, 30)

    def test_canvas_mouse_bindings_are_on_widget(self):
        for seq in ("<ButtonPress-1>", "<B1-Motion>", "<ButtonRelease-1>"):
            self.assertNotEqual(self.game.canvas.bind(seq), "",
                                f"{seq} not bound on canvas widget")


if __name__ == "__main__":
    unittest.main(verbosity=2)
