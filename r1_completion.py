"""Read-only consolidated evidence; no certification from self-reported data."""
from copy import deepcopy
from r1_reconciliation import live_gates
ARCHIVE = {'archive_sha256': 'dfd933530d6b1c70c0e5429e47043b2a6dd47860d124bb6e84c6d7160d61da3b',
 'build': 'R1-20261129-coverage1',
 'capture_count': 102,
 'strict_pass_count': 99,
 'aggregation_comparisons': 1300,
 'aggregation_mismatches': 0,
 'coverage': [{'day': '2026-11-24',
               'captures': 0,
               'collection_status': 'REPEAT_MATCH'},
              {'day': '2026-11-25',
               'captures': 34,
               'collection_status': 'MATCH'},
              {'day': '2026-11-26',
               'captures': 33,
               'collection_status': 'MATCH'},
              {'day': '2026-11-27',
               'captures': 35,
               'collection_status': 'MATCH'}],
 'blockers': ['INDEPENDENT_SOURCE_NOT_VERIFIED',
              'HISTORICAL_LISTING_NOT_VERIFIED',
              'INSUFFICIENT_SAMPLE',
              'RAW_COVERAGE_INCOMPLETE',
              'CANDLE_QUALITY_NOT_CLEARED'],
 'independent_source_verified': False,
 'holdout_eligible': False}

def evidence(d,j):
    archive = deepcopy(ARCHIVE)
    f=d.get('frozen_trigger_observation') or {}
    q=d.get('quote_diagnostics') or {}
    return {'build':'R1-build35-validation-batch','historical_archive':archive,
        'external_execution':{'verified':False,'required':'Independent broker fill and order reconciliation; no real order required for diagnostics','paper_journal_available':j.get('mode')=='manual_paper_journal'},
        'validation_modules':{'candle_comparison':'available','broker_fill_comparison':'available','independent_inputs_received':False,'calendar_listing_performance_audit':'available','stateless_import_endpoint':'/api/r1-evidence/compare','authenticated_persistence_endpoint':'/api/r1-evidence/compare?persist=1','readback_endpoint':'/api/r1-evidence/record/{digest}'},
        'live':{'verified':False,'gate_observations':live_gates(d),'observation_id':d.get('observation_id'),'failure_category':d.get('failure_category'),'candle_freshness':d.get('candle_freshness'),'anchor_match':f.get('anchor_match_observed') is True,'contract_minute_match':f.get('contract_and_minute_match') is True,'quote_reasons':q.get('reasons',[]),'daily_limit':f.get('daily_limit'),'blockers':sorted(set((d.get('blockers') or [])+(f.get('blockers') or [])))},
        'research_only':True,'automatic_trading':False}
