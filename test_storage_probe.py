import storage_probe
from storage_probe import arm_storage_probe, storage_probe_status


def test_probe_requires_separate_process_boot(monkeypatch, tmp_path):
    monkeypatch.setenv('NST_PAPER_DB_PATH', str(tmp_path / 'paper.sqlite3'))
    before = storage_probe_status()
    assert not before['sqlite_restart_readback_verified']
    assert not before['storage_durable']
    armed = arm_storage_probe()
    assert armed['probe_armed']
    assert not armed['sqlite_restart_readback_verified']
    assert not armed['automatic_trading']
    original_boot_id = storage_probe._BOOT_ID
    storage_probe._BOOT_ID = 'different-boot-for-test'
    try:
        after = storage_probe_status()
        assert after['sqlite_restart_readback_verified']
        assert not after['storage_durable']
        assert after['decision'] == 'NO_TRADE'
    finally:
        storage_probe._BOOT_ID = original_boot_id


def test_probe_no_false_success_for_unconfigured_path(monkeypatch, tmp_path):
    monkeypatch.setenv('NST_PAPER_DB_PATH', str(tmp_path / 'paper.sqlite3'))
    result = storage_probe_status()
    assert not result['probe_armed']
    assert not result['storage_durable']
