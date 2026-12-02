"""Read-only release evidence, never a trading authorization."""
from r1_completion import evidence

def summarize(diagnostic, journal):
    d=diagnostic or {}; j=journal or {}; f=d.get('frozen_trigger_observation') or {}
    postgres_persistence = j.get('storage') == 'supabase_postgresql' and j.get('postgres_restart_readback_verified') is True and j.get('restart_persistence_verified') is True and j.get('probe_armed') is True
    backup = j.get('backup_restore_verified') is True
    storage = postgres_persistence and backup and j.get('durable_storage_verified') is True
    return {'completion_evidence':evidence(d,j),'research_only':True,'automatic_trading':False,'decision':'NO_TRADE','signal_ready':False,
            'diagnostic_evidence':{'observation_id':d.get('observation_id'),'premium_preview_error':d.get('premium_preview_error'),'premium_preview_error_code':d.get('premium_preview_error_code'),'failure_category':d.get('failure_category'),'http_status':d.get('http_status'),'upstream_http_status':d.get('upstream_http_status'),'retry_after_seconds':d.get('retry_after_seconds'),'storage_mode':j.get('storage'),'database_path_configured':j.get('database_path_configured',False),'storage_failure':j.get('failure_category'),'storage_error_type':j.get('storage_error_type'),'dedicated_disk_mount_observed':j.get('dedicated_disk_mount_observed',False),'restart_persistence_verified':j.get('restart_persistence_verified',False),'probe_armed':j.get('probe_armed',False),'postgres_restart_readback_verified':postgres_persistence,'backup_restore_verified':backup},
            'candidate':{'side':d.get('candidate_side'),'strike':d.get('strike'),'expiry':d.get('expiry')},
            'checks':{'candle_freshness_observed':(d.get('candle_freshness') or {}).get('gate_passed') is True,
                      'event_anchor_observed':f.get('anchor_match_observed') is True,
                      'contract_minute_match':f.get('contract_and_minute_match') is True,
                      'paper_journal_available':j.get('mode')=='manual_paper_journal',
                      'paper_restart_persistence_verified':postgres_persistence,'paper_backup_restore_verified':backup,'paper_storage_verified':storage,'external_execution_verified':False,
                      'independent_backtest_verified':False,'live_certified':False},
            'blockers':sorted(set((d.get('blockers') or [])+(f.get('blockers') or [])+['LIVE_CERTIFICATION_PENDING','INDEPENDENT_BACKTEST_PENDING','EXTERNAL_EXECUTION_UNVERIFIED']+([] if storage else ['PAPER_STORAGE_UNVERIFIED'])))}
