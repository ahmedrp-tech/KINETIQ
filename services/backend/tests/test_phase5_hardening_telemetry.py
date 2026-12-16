import threading
import time
from app.robot_runtime import SimulationWorker, Safety


def test_snapshot_age_is_separate_from_freshness_token():
    # No MuJoCo thread needed for this telemetry contract.
    worker = SimulationWorker.__new__(SimulationWorker)
    worker.lock = threading.RLock()
    worker.safety = Safety([-2]*6, [2]*6, [.6]*6)
    worker.snapshot = {'ik_solve_ms': 3.2}
    worker.published_at_ms = time.perf_counter()*1000 - 100
    sample = worker.get()
    assert sample['ik_solve_ms'] == 3.2
    assert sample['state_age_ms'] >= 95
    assert sample['snapshot_ms'] > worker.published_at_ms
    assert sample['mode'] == 'READY'
