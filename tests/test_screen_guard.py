import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from screen_guard import interpret

class ScreenGuardTests(unittest.TestCase):
    def test_locked_disallows_ui(self):
        self.assertEqual(interpret({'IOConsoleLocked': True})['allow_ui'], False)
    def test_explicit_unlocked_allows_ui(self):
        self.assertEqual(interpret({'IOConsoleLocked': False})['allow_ui'], True)
    def test_array_and_conflicting_roots_fail_closed(self):
        self.assertFalse(interpret([{'IOConsoleLocked': False}, {'IOConsoleLocked': True}])['allow_ui'])
    def test_missing_or_non_boolean_is_unknown(self):
        for value in [{}, {'IOConsoleLocked': 0}, {'IOConsoleLocked': 'false'}, None, []]:
            self.assertEqual(interpret(value)['status'], 'unknown')
            self.assertFalse(interpret(value)['allow_ui'])
    def test_windows_session_locked_flag(self):
        self.assertFalse(interpret({'SessionLocked': True})['allow_ui'])
        self.assertTrue(interpret({'SessionLocked': False})['allow_ui'])
        self.assertEqual(interpret({'SessionLocked': 0})['status'], 'unknown')
    def test_windows_session_flags(self):
        self.assertEqual(interpret({'SessionFlags': 0})['status'], 'locked')
        self.assertEqual(interpret({'SessionFlags': 1})['status'], 'unlocked')
        self.assertTrue(interpret({'SessionFlags': 1})['allow_ui'])
        self.assertEqual(interpret({'SessionFlags': 0xFFFFFFFF})['status'], 'unknown')
        self.assertFalse(interpret({'SessionFlags': 0xFFFFFFFF})['allow_ui'])
