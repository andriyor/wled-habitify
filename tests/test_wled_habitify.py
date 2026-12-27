import datetime as dt
import unittest

from wled_habitify.days import DONE, FUTURE, MISSED, OFF, TODAY, colors, pulse
from wled_habitify.app import action, in_hours


class Test(unittest.TestCase):
    def test_colors(self) -> None:
        c = colors(dt.date(2026, 2, 10), {"2026-02-03", "2026-02-10"}, 30)
        self.assertEqual([c[0], c[2], c[9], c[10]], [MISSED, DONE, DONE, FUTURE])
        self.assertEqual(c[28:], [OFF, OFF])  # Feb has 28 days
        self.assertEqual(len(c), 30)

    def test_today_not_done(self) -> None:
        self.assertEqual(colors(dt.date(2026, 2, 10), set(), 30)[9], TODAY)

    def test_in_hours(self) -> None:
        self.assertTrue(in_hours("", 3))
        self.assertTrue(in_hours("10-23", 10))
        self.assertFalse(in_hours("10-23", 23))
        self.assertTrue(in_hours("22-7", 23) and in_hours("22-7", 6))
        self.assertFalse(in_hours("22-7", 12))

    def test_off_once(self) -> None:
        self.assertEqual(action(True, True), "show")
        self.assertEqual(action(False, False), "off")
        self.assertIsNone(action(False, True))

    def test_pulse(self) -> None:
        self.assertEqual(pulse(TODAY, 0, 12), "0F0A00")  # dim by day
        self.assertEqual(pulse(TODAY, 1, 12), "664000")  # 40% peak by day
        self.assertEqual(pulse(TODAY, 1, 22), TODAY)  # full in the evening


if __name__ == "__main__":
    unittest.main()
