from paper_observations import _ensure_table, quote_provenance_status
import sqlite3

def test_migration_is_repeatable():
    con = sqlite3.connect(':memory:')
    _ensure_table(con)
    _ensure_table(con)
    columns = [r[1] for r in con.execute('PRAGMA table_info(quote_observations)')]
    assert 'observation_fingerprint' in columns

def test_provenance_never_enables_trading(monkeypatch, tmp_path):
    monkeypatch.setenv('PAPER_DB_PATH', str(tmp_path / 'paper.sqlite'))
    result = quote_provenance_status()
    assert result['quote_timestamp_provenance'] == 'NOT_INDEPENDENTLY_VERIFIED'
    assert result['decision'] == 'NO_TRADE'
    assert not result['automatic_paper_entry']
    assert not result['storage_durable']
