"""Deterministic, isolated reconnect/replay safety simulation; no broker access."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Frame:
    contract: str
    generation: int
    sequence: int
    received_ms: int
    bid: float
    ask: float

class Gate:
    def __init__(self, max_age_ms=10000):
        self.contract = None
        self.generation = None
        self.connected = False
        self.subscribed = False
        self.last_sequence = -1
        self.last_received_ms = -1
        self.accepted = None
        self.max_age_ms = max_age_ms

    def disconnect(self):
        self.connected = False
        self.subscribed = False
        self.accepted = None

    def connect(self, generation):
        if not isinstance(generation, int) or isinstance(generation, bool) or generation < 1:
            raise ValueError('invalid generation')
        if self.generation is not None and generation <= self.generation:
            raise ValueError('generation must advance')
        self.generation = generation
        self.connected = True
        self.subscribed = False
        self.accepted = None
        self.last_sequence = -1
        self.last_received_ms = -1

    def subscribe(self, contract):
        if not self.connected or not isinstance(contract, str) or not contract.strip():
            raise ValueError('not connected or invalid contract')
        self.contract = contract
        self.subscribed = True
        self.accepted = None
        self.last_sequence = -1
        self.last_received_ms = -1

    def receive(self, frame, now_ms):
        if not self.connected or not self.subscribed:
            return 'NOT_SUBSCRIBED'
        if frame.contract != self.contract:
            return 'CONTRACT_MISMATCH'
        if frame.generation != self.generation:
            return 'OLD_OR_WRONG_GENERATION'
        if (not isinstance(frame.sequence, int) or isinstance(frame.sequence, bool)
                or frame.sequence <= self.last_sequence):
            return 'REPLAY_OR_OUT_OF_ORDER'
        if (not isinstance(frame.received_ms, int) or isinstance(frame.received_ms, bool)
                or not isinstance(now_ms, int) or isinstance(now_ms, bool)
                or frame.received_ms <= self.last_received_ms or frame.received_ms > now_ms
                or now_ms - frame.received_ms > self.max_age_ms):
            return 'STALE_OR_INVALID_RECEIPT'
        if (not isinstance(frame.bid, (int, float)) or isinstance(frame.bid, bool)
                or not isinstance(frame.ask, (int, float)) or isinstance(frame.ask, bool)):
            return 'INVALID_BOOK'
        import math
        if not (math.isfinite(frame.bid) and math.isfinite(frame.ask) and 0 < frame.bid <= frame.ask):
            return 'INVALID_BOOK'
        self.last_sequence = frame.sequence
        self.last_received_ms = frame.received_ms
        self.accepted = frame
        return 'ACCEPTED_OBSERVATION_ONLY'


def run_isolated_scenarios():
    """Simulate disconnect/reconnect/resubscribe and replay; no live mutation."""
    g = Gate()
    checks = {}
    g.connect(1)
    g.subscribe('NSE_FO|TEST_A')
    checks['initial_fresh_frame'] = g.receive(Frame('NSE_FO|TEST_A', 1, 1, 1000, 10, 10.1), 1001) == 'ACCEPTED_OBSERVATION_ONLY'
    g.disconnect()
    checks['disconnect_invalidates_depth'] = g.accepted is None and g.receive(Frame('NSE_FO|TEST_A', 1, 2, 1010, 10, 10.1), 1011) == 'NOT_SUBSCRIBED'
    g.connect(2)
    checks['reconnect_requires_resubscription'] = g.receive(Frame('NSE_FO|TEST_A', 2, 1, 1020, 10, 10.1), 1021) == 'NOT_SUBSCRIBED'
    g.subscribe('NSE_FO|TEST_B')
    checks['old_contract_rejected'] = g.receive(Frame('NSE_FO|TEST_A', 2, 1, 1030, 10, 10.1), 1031) == 'CONTRACT_MISMATCH'
    checks['old_generation_rejected'] = g.receive(Frame('NSE_FO|TEST_B', 1, 1, 1030, 10, 10.1), 1031) == 'OLD_OR_WRONG_GENERATION'
    checks['stale_frame_rejected'] = g.receive(Frame('NSE_FO|TEST_B', 2, 1, 1030, 10, 10.1), 20000) == 'STALE_OR_INVALID_RECEIPT'
    checks['new_generation_fresh_frame'] = g.receive(Frame('NSE_FO|TEST_B', 2, 1, 20000, 10, 10.1), 20001) == 'ACCEPTED_OBSERVATION_ONLY'
    checks['duplicate_replay_rejected'] = g.receive(Frame('NSE_FO|TEST_B', 2, 1, 20002, 10, 10.1), 20003) == 'REPLAY_OR_OUT_OF_ORDER'
    checks['out_of_order_rejected'] = g.receive(Frame('NSE_FO|TEST_B', 2, 0, 20003, 10, 10.1), 20004) == 'REPLAY_OR_OUT_OF_ORDER'
    checks['crossed_book_rejected'] = g.receive(Frame('NSE_FO|TEST_B', 2, 2, 20005, 11, 10), 20006) == 'INVALID_BOOK'
    checks['fresh_recovery'] = g.receive(Frame('NSE_FO|TEST_B', 2, 2, 20007, 10, 10.1), 20008) == 'ACCEPTED_OBSERVATION_ONLY'
    return {
        'research_only': True, 'automatic_trading': False, 'decision': 'NO_TRADE',
        'simulation_only': True, 'live_reconnect_certified': False,
        'live_replay_certified': False, 'exchange_bid_ask_timestamp_verified': False,
        'simulated_scenarios': checks,
        'simulated_pass_count': sum(checks.values()),
        'simulated_total_count': len(checks),
        'status': 'ISOLATED_SIMULATION_PASSED' if all(checks.values()) else 'ISOLATED_SIMULATION_FAILED',
        'warning': 'Synthetic frames and synthetic sequence IDs. Real Upstox stream may not expose comparable sequence IDs; no production feed gating or live certification.'
    }
