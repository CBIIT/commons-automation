"""Shared search behavior, independent expectations and C3DC Excel wiring."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import openpyxl
import pytest

from Commons.apps.c3dc.global_search import C3DCGlobalSearch
from Commons.db_source import Table
from Commons.excel_testcase.registry import profile_for_case_path
from Commons.global_search import GlobalSearch, GlobalSearchControls, compare_search_records
from Commons.query_reader import QueryFile, read_query_file
from Commons.suite_config import suite_markers_for_excel_case

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[2]
CASE = ROOT / 'Testcases/C3DC/global_search/TC01_C3DC_Verify_Global_Search_Participants.xlsx'


@pytest.mark.parametrize('actual', [
    [{'id': 'wrong', 'sex': 'Male'}],
    [{'id': 'P1', 'sex': 'Female'}],
    [{'id': 'P1', 'sex': 'Male'}, {'id': 'P1', 'sex': 'Male'}],
    [{'id': 'P1', 'sex': 'Male', 'unexpected': True}],
    [],
])
def test_changed_missing_extra_and_duplicate_results_fail(actual):
    with pytest.raises(AssertionError):
        compare_search_records([{'id': 'P1', 'sex': 'Male'}], actual)


def test_result_order_does_not_change_exact_membership():
    records = [{'id': 'P1'}, {'id': 'P2'}]
    compare_search_records(records, records[::-1])


def test_c3dc_expectations_use_the_workbook_source_without_mutating_parameters():
    query_file = QueryFile(Path('source.xlsx'), parameters={'existing': 7})
    source = Mock()
    source.fetch_tab_table.return_value = Table(
        ['participant_id', 'sex_at_birth', 'study_ids'], [['P001', 'Male', '["phs001"]']])
    app = SimpleNamespace(page=None, source=source, query_file=query_file)
    search = C3DCGlobalSearch(app)
    assert search.expected_records('Participants', 'p001') == [
        {'id': 'P001', 'sex_at_birth': 'Male', 'study_ids': ['phs001']}]
    loaded = source.fetch_tab_table.call_args.args[0]
    assert loaded.parameters == {'existing': 7, 'participant_id': 'P001'}
    assert query_file.parameters == {'existing': 7}
    assert source.fetch_tab_table.call_args.kwargs == {'apply_row_limit': False}


@pytest.mark.parametrize('query,operation,selection,expected', [
    ('P001', 'globalSearch', 'participants { id }', True),
    ('old', 'globalSearch', 'participants { id }', False),
    ('P001', 'search', 'participants { id }', False),
    ('P001', 'globalSearch', 'participant_count', False),
    ('P001', 'globalSearch', 'files { id }', False),
])
def test_readiness_ignores_stale_and_unrelated_responses(query, operation, selection, expected):
    search = C3DCGlobalSearch(SimpleNamespace(page=None))
    response = SimpleNamespace(request=SimpleNamespace(method='POST', post_data_json={
        'operationName': operation, 'variables': {'input': query}, 'query': selection}))
    assert search.matches_search_response(response, 'P001', 'Participants') is expected


# ---------------------------------------------------------------------------
# Real browser submission with independent portal configurations
# ---------------------------------------------------------------------------

class FixtureSearch(GlobalSearch):
    def expected_records(self, tab, query):
        return [{'id': 'P001'}] if query.casefold() == 'p001' else []

    def read_current_results(self, tab):
        return [{'id': value} for value in self.panel().locator('h3').all_text_contents()]

    def matches_search_response(self, response, query, tab):
        return response.url.endswith('/api') and response.request.post_data_json.get('query') == query


@pytest.mark.parametrize('controls', [
    GlobalSearchControls('#header-one', '#result-one', '#count-one', '#size-one', timeout_ms=2000),
    GlobalSearchControls('#other-header', '#other-result', '#other-count', '#other-size',
                         results_path='/search', query_parameter='q', timeout_ms=2000),
    GlobalSearchControls('#hash-header', '#hash-result', '#hash-count', '#hash-size',
                         results_path='/search', query_parameter='q', hash_routing=True, timeout_ms=2000),
])
def test_shared_workflow_handles_case_no_match_and_recovery_for_different_portals(page, tmp_path, controls):
    ids = [selector[1:] for selector in (controls.header_input, controls.results_input,
                                       controls.result_count, controls.page_size)]
    html = '''<input id="HEADER"><input id="RESULT" hidden>
        <section id="results" hidden><button role="tab" aria-selected="true">Participants</button>
        <div role="tabpanel"></div></section>
        <script>document.addEventListener('keydown',async event=>{
          if(event.key!=='Enter')return;
          const query=event.target.value;
          const response=await fetch('/api',{method:'POST',body:JSON.stringify({query})});
          const data=await response.json();
          document.getElementById('HEADER').hidden=true;
          document.getElementById('RESULT').hidden=false;
          document.getElementById('RESULT').value=query;
          document.getElementById('results').hidden=false;
          document.querySelector('[role="tabpanel"]').innerHTML=data.records.length
            ? '<span id="COUNT">'+data.records.length+'</span><span id="SIZE">10</span>'+data.records.map(id=>'<h3>'+id+'</h3>').join('')
            : '<div>No data</div>';
          history.pushState({},'',ROUTE+'?'+PARAM+'='+encodeURIComponent(query));
        });</script>'''
    for token, value in zip(('HEADER', 'RESULT', 'COUNT', 'SIZE'), ids):
        html = html.replace(token, value)
    route_path = ('/#' if controls.hash_routing else '') + controls.results_path
    html = html.replace('ROUTE', json.dumps(route_path)).replace('PARAM', json.dumps(controls.query_parameter))

    def respond(route):
        if route.request.url.endswith('/api'):
            query = route.request.post_data_json['query']
            records = ['P001'] if query.casefold() == 'p001' else []
            route.fulfill(json={'records': records})
        else:
            route.fulfill(content_type='text/html', body=html)

    page.route('https://search-fixture.test/**', respond)
    page.goto('https://search-fixture.test/')
    failures = []
    app = SimpleNamespace(page=page, _fail=failures.append, NAME='Fixture',
                          settings=SimpleNamespace(env='qa'), output_dir=tmp_path, query_file=None)
    search = FixtureSearch(app)
    search.CONTROLS = controls
    for query, state in [('P001', 'found'), ('p001', 'found'), ('unmatched', 'empty'), ('P001', 'found')]:
        search.verify_results('Participants', query, state)
    search.write_results('fixture.xlsx')
    assert failures == []
    assert [check['status'] for check in search.checks] == ['PASSED'] * 4
    evidence = json.loads((tmp_path / 'Output_fixture.json').read_text())
    assert evidence['checks'][2]['actual'] == []
    assert search.last_verified['query'] == 'P001'


def test_c3dc_case_input_actions_and_regression_membership_resolve():
    profile = profile_for_case_path(CASE)
    assert profile.app_key == 'C3DC'
    book = openpyxl.load_workbook(CASE)
    rows = list(book['Steps'].values)
    assert book['Steps'].sheet_view.showGridLines
    book.close()
    query = read_query_file('C3DC', rows[1][0])
    assert '$participant_id' in query.query_for_tab('GlobalSearchParticipants')
    assert 'LIMIT 2' in query.query_for_tab('GlobalSearchParticipants')
    actions = [row[1] for row in rows[2:]]
    assert actions[-2:] == ['write_global_search_results', 'assert_no_failures']
    assert {'verify_global_search_results', 'verify_global_search_participant_navigation',
            'write_global_search_results'} <= set(profile.extra_handlers)
    assert 'regression' in suite_markers_for_excel_case(CASE)
