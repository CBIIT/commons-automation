"""Federated-source ownership, Hub card parsing and cross-portal context validation."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import openpyxl
import pytest

from Commons.apps.ccdi.global_search import CCDIGlobalSearch
from Commons.db_source import Table
from Commons.excel_testcase.apps.ccdi import _verify_global_search_results_step
from Commons.excel_testcase.registry import profile_for_case_path
from Commons.query_reader import QueryFile, read_query_file
from Commons.suite_config import suite_markers_for_excel_case

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[2]
CASE = ROOT / 'Testcases/CCDI/functional/TC15_CCDI_Verify_Global_Search_Participants.xlsx'


def test_hub_card_reads_study_buttons_without_treating_actions_as_studies(page):
    page.set_content('''<div role="tabpanel"><article><div><h3>P001</h3></div>
        <button>AVAILABLE ACTIONS</button><div><h6>Sex at Birth:</h6><p>Male</p>
        <h6>Study ID:</h6><button>phs001</button></div></article></div>''')
    search = CCDIGlobalSearch(SimpleNamespace(page=page))
    assert search.read_current_results('Participants') == [
        {'id': 'P001', 'sex_at_birth': 'Male', 'study_ids': ['phs001']}]


@pytest.mark.parametrize('fails', [False, True])
def test_expectations_use_matching_c3dc_environment_and_close_owned_connection(monkeypatch, fails):
    source = Mock()
    source.fetch_tab_table.return_value = Table(
        ['participant_id', 'sex_at_birth', 'study_ids'], [['P001', 'Male', '["phs001"]']])
    if fails:
        source.fetch_tab_table.side_effect = RuntimeError('Source unavailable')
    settings = SimpleNamespace(app='C3DC', env='stage')
    settings_loader = Mock(return_value=settings)
    factory = Mock(return_value=source)
    monkeypatch.setattr('Commons.apps.ccdi.global_search.get_app_settings', settings_loader)
    monkeypatch.setattr('Commons.apps.ccdi.global_search.create_expected_data_source', factory)
    hub_source = Mock()
    app = SimpleNamespace(page=None, settings=SimpleNamespace(env='stage'),
                          query_file=QueryFile(Path('input.xlsx')), source=hub_source)
    search = CCDIGlobalSearch(app)
    if fails:
        with pytest.raises(RuntimeError, match='Source unavailable'):
            search.expected_records('Participants', 'p001')
    else:
        assert search.expected_records('Participants', 'p001')[0]['id'] == 'P001'
    settings_loader.assert_called_once_with('C3DC', 'stage')
    factory.assert_called_once_with(settings)
    source.close.assert_called_once()
    hub_source.fetch_tab_table.assert_not_called()


@pytest.mark.parametrize('operation,query,origin,count,expected', [
    ('c3dcGlobalSearchParticipants', 'P001', 'https://c3dc.test', 1, True),
    ('globalSearch', 'P001', 'https://c3dc.test', 1, False),
    ('c3dcGlobalSearchParticipants', 'old', 'https://c3dc.test', 1, False),
    ('c3dcGlobalSearchParticipants', 'P001', 'https://wrong.test', 1, False),
    ('c3dcGlobalSearchCounts', 'P001', 'https://c3dc.test', 0, True),
    ('c3dcGlobalSearchCounts', 'old', 'https://c3dc.test', 0, False),
])
def test_request_readiness_matches_federated_origin_query_and_operation(operation, query, origin, count, expected):
    search = CCDIGlobalSearch(SimpleNamespace(page=None))
    search.destination_url = lambda: 'https://c3dc.test/'
    search.expected_count = count
    response = SimpleNamespace(url=origin + '/v1/graphql/', request=SimpleNamespace(
        method='POST', post_data_json={'operationName': operation,
        'variables': {'input': query}, 'query': 'participants { id }'}))
    assert search.matches_search_response(response, 'P001', 'Participants') is expected


@pytest.mark.parametrize('destination,passed', [
    ('https://c3dc.test/exploreParticipants?p_id=P001', True),
    ('https://wrong.test/exploreParticipants?p_id=P001', False),
    ('https://c3dc.test/exploreParticipants?p_id=wrong', False),
])
def test_real_popup_validates_origin_filter_and_participant_then_closes(page, destination, passed):
    source_html = f'''<div role="tabpanel"><h3>P001</h3><button>AVAILABLE ACTIONS</button>
        <a href="{destination}" target="_blank">VIEW IN EXPLORE DASHBOARD</a></div>'''
    destination_html = '''<button role="tab" aria-selected="true">Participants</button>
        <table><thead><tr><th></th><th>Participant ID</th></tr></thead>
        <tbody><tr><td><input type="checkbox"></td><td>P001</td></tr></tbody></table>'''
    page.context.route('https://**/*', lambda route: route.fulfill(content_type='text/html',
        body=source_html if 'hub.test' in route.request.url else destination_html))
    page.goto('https://hub.test/sitesearch?keyword=P001')
    failures = []
    search = CCDIGlobalSearch(SimpleNamespace(page=page, _fail=failures.append))
    search.destination_url = lambda: 'https://c3dc.test/'
    search.destination_table = lambda destination_page: destination_page.locator('table')
    search.prepare_destination = lambda destination_page: None
    search.last_verified = {'query': 'P001', 'expected': [{'id': 'P001'}]}
    search.verify_participant_navigation()
    assert search.checks[-1]['status'] == ('PASSED' if passed else 'FAILED')
    assert bool(failures) is not passed
    assert page.url == 'https://hub.test/sitesearch?keyword=P001'
    assert page.context.pages == [page]


def test_existing_about_action_and_entity_action_use_their_intended_helpers():
    app = Mock()
    _verify_global_search_results_step(app, '', 'BARDI', '/tools', 'about.xlsx')
    app.verify_global_search_results.assert_called_once_with('BARDI', '/tools')
    app.global_search.verify_results.assert_not_called()
    _verify_global_search_results_step(app, 'Participants', 'P001', 'found', 'participants.xlsx')
    app.global_search.verify_results.assert_called_once_with('Participants', 'P001', 'found')


def test_ccdi_participant_case_input_actions_and_suite_resolve():
    profile = profile_for_case_path(CASE)
    assert profile.app_key == 'CCDI'
    book = openpyxl.load_workbook(CASE)
    rows = list(book['Steps'].values)
    assert book['Steps'].sheet_view.showGridLines
    book.close()
    source = read_query_file('CCDI', rows[1][0])
    assert '$participant_id' in source.query_for_tab('GlobalSearchParticipants')
    assert [row[1] for row in rows[-2:]] == ['write_global_search_results', 'assert_no_failures']
    assert {'verify_global_search_results', 'verify_global_search_participant_navigation',
            'write_global_search_results'} <= set(profile.extra_handlers)
    assert 'regression' in suite_markers_for_excel_case(CASE)
