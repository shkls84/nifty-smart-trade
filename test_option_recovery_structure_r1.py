"""Offline regression checks for reconnect control flow; not live broker certification."""
import ast
import pathlib
import unittest

SOURCE = pathlib.Path(__file__).with_name('option_subscription.py').read_text()

class TestRecoveryControlFlow(unittest.TestCase):
    def test_timeout_invalidates_and_reconnects(self):
        tree = ast.parse(SOURCE)
        handlers = [n for n in ast.walk(tree) if isinstance(n, ast.ExceptHandler)
                    and isinstance(n.type, ast.Attribute) and n.type.attr == 'TimeoutError']
        self.assertEqual(len(handlers), 1)
        handler = handlers[0]
        calls = [n for n in ast.walk(handler) if isinstance(n, ast.Call)]
        self.assertTrue(any(isinstance(c.func, ast.Attribute) and c.func.attr == 'invalidate' for c in calls))
        self.assertTrue(any(isinstance(n, ast.Break) for n in ast.walk(handler)))
        self.assertFalse(any(isinstance(n, ast.Continue) for n in ast.walk(handler)))

    def test_guard_invalidation_forces_reconnect(self):
        self.assertIn("if not self.production_guard.snapshot()['subscribed']:", SOURCE)
        self.assertIn("self.last_error = 'DepthGuardInvalidated'", SOURCE)

    def test_trade_controls_unchanged(self):
        self.assertIn("'research_only': True, 'decision': 'NO_TRADE'", SOURCE)
        self.assertIn("'quote_verified': False", SOURCE)

if __name__ == '__main__': unittest.main()
