import unittest
from reconnect_replay_safety_r1 import Gate, Frame, run_isolated_scenarios

class ReconnectReplayTests(unittest.TestCase):
    def test_scenario_suite(self):
        result = run_isolated_scenarios()
        self.assertEqual(result['simulated_pass_count'], 11)
        self.assertEqual(result['status'], 'ISOLATED_SIMULATION_PASSED')
        self.assertFalse(result['live_reconnect_certified'])
        self.assertEqual(result['decision'], 'NO_TRADE')

    def test_reused_generation_fails(self):
        gate = Gate(); gate.connect(1); gate.disconnect()
        with self.assertRaises(ValueError): gate.connect(1)

    def test_unsubscribed_fails(self):
        gate = Gate(); gate.connect(1)
        self.assertEqual(gate.receive(Frame('A',1,1,100,1,2),100), 'NOT_SUBSCRIBED')

    def test_future_receipt_rejected(self):
        gate = Gate(); gate.connect(1); gate.subscribe('A')
        self.assertEqual(gate.receive(Frame('A',1,1,200,1,2),100), 'STALE_OR_INVALID_RECEIPT')

    def test_non_finite_book_rejected(self):
        gate = Gate(); gate.connect(1); gate.subscribe('A')
        self.assertEqual(gate.receive(Frame('A',1,1,100,float('nan'),2),100), 'INVALID_BOOK')

    def test_disconnect_clears_last_book(self):
        gate = Gate(); gate.connect(1); gate.subscribe('A')
        gate.receive(Frame('A',1,1,100,1,2),100)
        self.assertIsNotNone(gate.accepted)
        gate.disconnect()
        self.assertIsNone(gate.accepted)

if __name__ == '__main__': unittest.main()
