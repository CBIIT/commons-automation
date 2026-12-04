"""Entity schemas, real pagination, mobile categories and accessibility failure evidence."""

from pathlib import Path
from types import SimpleNamespace

import openpyxl
import pytest

from Commons.apps.ccdi.global_search import CCDIGlobalSearch
from Commons.global_search import GlobalSearch, resolve_abbreviated_search_identity
from Commons.excel_testcase.registry import profile_for_case_path
from Commons.query_reader import read_query_file
from Commons.suite_config import suite_markers_for_excel_case

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize('tab,heading,fields,expected', [
    ('Studies','<h3>phs001</h3>','<h6>Study Name:</h6><p>Reviewed study</p><h6>Study Status:</h6><p>Active</p>',
     {'id':'phs001','title':'Reviewed study','status':'Active'}),
    ('Samples','<h3>S001</h3>','<h6>Participant ID:</h6><p>P001</p><h6>Study ID:</h6><p>phs001</p><h6>Sample Tumor Status:</h6><p>Tumor</p>',
     {'id':'S001','participant_id':'P001','study_id':'phs001','status':'Tumor'}),
    ('Files','<a role="button">CaseSensitive.fastq.gz</a>','<h6>File Type:</h6><p>fastq</p>',
     {'id':'CaseSensitive.fastq.gz','file_type':'fastq'}),
])
def test_entity_reader_keeps_source_metadata_and_file_name_case(page, tab, heading, fields, expected):
    page.set_content(f'<div role="tabpanel"><article><div>{heading}</div><div>{fields}</div></article></div>')
    search = CCDIGlobalSearch(SimpleNamespace(page=page))
    search._expected_file_records = [expected]
    assert search.read_current_results(tab) == [expected]


def test_file_abbreviations_require_a_unique_source_identity():
    assert resolve_abbreviated_search_identity('Case...fastq.gz',['CaseSensitive.fastq.gz']) == 'CaseSensitive.fastq.gz'
    assert resolve_abbreviated_search_identity('wrong.fastq.gz',['CaseSensitive.fastq.gz']) == 'wrong.fastq.gz'
    with pytest.raises(AssertionError,match='Ambiguous'):
        resolve_abbreviated_search_identity('Case...fastq.gz',['CaseA.fastq.gz','CaseB.fastq.gz'])


def test_mobile_category_uses_labelled_native_select(page):
    page.set_content('''<label for="global-search-category">Search result category</label>
        <select id="global-search-category"><option value="1">All (3)</option>
        <option value="4">Samples (3)</option></select>''')
    search = CCDIGlobalSearch(SimpleNamespace(page=page))
    search.select_category('Samples')
    assert page.get_by_label('Search result category').input_value() == '4'


@pytest.mark.parametrize('mode,query_tab,size', [
    ('prefix','GlobalSearchParticipantPrefix',None),
    ('keyword','GlobalSearchParticipantKeyword',100),
])
def test_broader_search_uses_explicit_query_scope_and_restores_it(mode, query_tab, size):
    search = CCDIGlobalSearch(SimpleNamespace(page=None))
    def fail(*args, **kwargs):
        assert search.PARTICIPANT_QUERY_TAB == query_tab
        assert kwargs['page_size'] == size
        raise RuntimeError('Collection failed')
    search.verify_results = fail
    with pytest.raises(RuntimeError,match='Collection failed'):
        search.verify_broader_participant_search('query',mode)
    assert search.PARTICIPANT_QUERY_TAB == 'GlobalSearchParticipants'


@pytest.mark.parametrize('names,failures_expected', [(True,0),(False,2)])
def test_accessibility_records_missing_names_without_stopping_the_next_check(page, names, failures_expected):
    label = 'aria-label="Search CCDI Hub"' if names else ''
    page.set_content(f'<input id="search_desktop" type="search" {label}><input id="global_search_input" {label}>')
    failures = []
    search = CCDIGlobalSearch(SimpleNamespace(page=page,_fail=failures.append))
    search.verify_search_accessible_names()
    assert len(failures) == failures_expected
    assert len(search.checks) == 2
    assert all('actual' in check for check in search.checks)


class CardReader(GlobalSearch):
    def read_current_results(self, tab):
        return [{'id':text} for text in self.panel().locator('h3').all_text_contents()]


@pytest.mark.parametrize('repeat', [False, True])
def test_real_pagination_waits_for_delayed_rows_and_rejects_repeated_membership(page, repeat):
    first = ''.join(f'<h3>P{i}</h3>' for i in range(10))
    last_id = 'P0' if repeat else 'P10'
    page.set_content(f'''<div role="tabpanel"><span id="count">11</span><span id="size">10</span>
        <div id="cards">{first}</div><button aria-label="Go to page 2" onclick="this.setAttribute('aria-current','true');
        setTimeout(()=>document.getElementById('cards').innerHTML='<h3>{last_id}</h3>',30)">2</button></div>''')
    search = CardReader(SimpleNamespace(page=page))
    search.CONTROLS = CCDIGlobalSearch.CONTROLS.__class__(
        '#header','#input','#count','#size',timeout_ms=500)
    if repeat:
        with pytest.raises(AssertionError,match='Search repeats|to_have_text'):
            search.collect_results('Participants')
    else:
        assert [row['id'] for row in search.collect_results('Participants')] == [f'P{i}' for i in range(11)]
        assert search.last_collection == {'total':11,'page_size':10,'pages':2}


def test_data_model_positive_search_requires_a_reviewed_source():
    search = CCDIGlobalSearch(SimpleNamespace(page=None))
    assert search.expected_records('Data Model','ZZQX987654321QXZZ') == []
    with pytest.raises(AssertionError,match='reviewed positive model source'):
        search.expected_records('Data Model','participant')


def test_sample_handoff_accepts_a_visible_samples_table_when_buttons_are_in_more(page):
    source_html = '''<div role="tabpanel"><h3>S001</h3>
      <button onclick="window.open('https://c3dc.test/exploreParticipants?p_id=P001','_blank')">VIEW IN EXPLORE</button></div>'''
    target_html = '<button>More (4)</button><table id="sample_tab_table"><tbody><tr><td>S001</td></tr></tbody></table>'
    page.context.route('https://**/*', lambda route: route.fulfill(content_type='text/html',
        body=source_html if 'hub.test' in route.request.url else target_html))
    page.goto('https://hub.test/sitesearch?keyword=S001')
    failures = []
    search = CCDIGlobalSearch(SimpleNamespace(page=page,_fail=failures.append))
    search._first_verified_record = lambda tab: {'id':'S001','participant_id':'P001'}
    search.destination_url = lambda: 'https://c3dc.test/'
    search.prepare_destination = lambda destination: None
    search.verify_entity_navigation('Samples')
    assert failures == []
    assert search.checks[-1]['status'] == 'PASSED'
    assert page.context.pages == [page]


def test_all_new_excel_cases_resolve_actions_inputs_and_regression_membership():
    paths = [path for path in (ROOT/'Testcases/CCDI/functional').glob('TC*.xlsx')
             if 16 <= int(path.name[2:4]) <= 25]
    assert len(paths) == 10
    for path in paths:
        profile = profile_for_case_path(path)
        book = openpyxl.load_workbook(path)
        rows = list(book['Steps'].values)
        assert book['Steps'].sheet_view.showGridLines
        book.close()
        assert read_query_file('CCDI',rows[1][0]).query_for_tab('GlobalSearchStudies')
        assert [row[1] for row in rows[-2:]] == ['write_global_search_results','assert_no_failures']
        assert all(row[1] in profile.excel_actions for row in rows[2:])
        assert 'regression' in suite_markers_for_excel_case(path)
