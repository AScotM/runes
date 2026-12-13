import unittest
from main import RuneField

def field():
    return RuneField(30, 12, 14, 42, .075, .1, .07, .56, .018, .94, .9, .55)

class FieldTests(unittest.TestCase):
    def test_render_independence(self):
        a, b = field(), field()
        for _ in range(10):
            a.render(); a.step(); b.step()
        self.assertEqual(a.grid, b.grid)
    def test_replay(self):
        a = field()
        for _ in range(10): a.step()
        expected = a.render()
        a.reset_to_initial()
        for _ in range(10): a.step()
        self.assertEqual(a.render(), expected)
    def test_bounds(self):
        a = field()
        for _ in range(100): a.step()
        self.assertTrue(all(0 <= c.energy <= 1.6 and 0 <= c.memory <= 1.8 for row in a.grid for c in row))

if __name__ == '__main__': unittest.main()
