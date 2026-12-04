"""Independent resource-section and search-corpus expectations and negative cases."""

from pathlib import Path

import openpyxl
import pytest

from Commons.apps.ccdi.content_sources import (
    about_search_snippet_fragments, expected_about_search_paths,
    parse_about_search_corpus, resource_navigation_titles,
)
from Commons.excel_testcase.apps.ccdi import CCDI_EXCEL_ACTIONS
from Commons.apps.ccdi.search_controls import GlobalSearchControls
from Commons.suite_config import suite_markers_for_excel_case

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[2]


def test_navigation_uses_configured_order_and_normalized_heading_text():
    source = '''---
navTitles: [Second section, First section]
---
## First section
Text.
## Second section
More text.
### Nested question outside the menu
Answer.
'''
    assert resource_navigation_titles(source) == ['Second section', 'First section']


def test_navigation_without_configuration_uses_top_level_sections():
    assert resource_navigation_titles('# First\nText.\n## Subheading\nMore.\n# Second\nEnd.') == ['First', 'Second']


@pytest.mark.parametrize('source', [
    'No headings.',
    '---\nnavTitles: [Missing]\n---\n# Present\nText.',
    '---\nnavTitles: [Present, Present]\n---\n# Present\nText.',
])
def test_missing_duplicate_and_orphan_navigation_fails(source):
    with pytest.raises(ValueError):
        resource_navigation_titles(source)


def search_source():
    return '''---
pages:
  - page: /tools
    title: Tools
    content:
      - paragraph: BARDI processes clinical records and pathology reports.
  - page: /MCI
    title: MCI
    content:
      - paragraph: Molecular Characterization Initiative enrollment information.
---
'''


def test_positive_search_expectations_come_from_source_without_rank_assumptions():
    corpus = parse_about_search_corpus(search_source())
    assert expected_about_search_paths(corpus, 'BARDI') == {'/tools'}
    assert expected_about_search_paths(corpus, 'bardi') == {'/tools'}
    assert expected_about_search_paths(corpus, 'Molecular Characterization') == {'/MCI'}
    assert expected_about_search_paths(corpus, 'zz_no_source_match_731') == set()
    with pytest.raises(ValueError, match='empty'):
        expected_about_search_paths(corpus, ' ')


@pytest.mark.parametrize('source', [
    '---\npages: []\n---\n',
    search_source().replace('page: /tools', 'page: https://wrong.example/tools'),
    search_source().replace('page: /MCI', 'page: /tools'),
    search_source().replace('paragraph: BARDI processes clinical records and pathology reports.', 'missing: text'),
])
def test_search_corpus_rejects_missing_ambiguous_and_external_destinations(source):
    with pytest.raises(ValueError):
        parse_about_search_corpus(source)


def test_excerpt_truncation_is_allowed_but_wrong_words_are_reported():
    source = parse_about_search_corpus(search_source())[0]
    fragments, unsupported = about_search_snippet_fragments(source, 'BARDI ... processes clinical records.. ... pathology reports.')
    assert fragments == ['BARDI', 'processes clinical records', 'pathology reports.']
    assert unsupported == []
    _, unsupported = about_search_snippet_fragments(source, 'BARDI processes genomic records...')
    assert unsupported == ['BARDI processes genomic records']


def test_no_match_panel_without_a_counter_is_verified_as_empty(page):
    page.set_content('<section role="tabpanel"><div>No data</div></section>')
    app = GlobalSearchControls()
    app._content_observed = {}
    panel = page.get_by_role('tabpanel')
    assert app._collect_about_search_results(panel, 'no-match') == []
    assert app._content_observed == {'no-match': []}


@pytest.mark.parametrize('markup', [
    '<section role="tabpanel"><span id="global_search_results_count">4</span> Results<div>ABOUT Tools</div></section>',
    '<section role="tabpanel"><div>No data</div></section>',
])
def test_search_readiness_uses_the_counter_or_empty_state_instead_of_merged_panel_text(page, markup):
    page.set_content(markup)
    GlobalSearchControls()._wait_for_about_search_results(page.get_by_role('tabpanel'))


def test_navigation_and_search_workbooks_use_registered_actions_and_evidence():
    cases = [ROOT/'Testcases/CCDI/functional'/name for name in (
        'TC12_CCDI_Verify_Resource_Section_Navigation.xlsx',
        'TC13_CCDI_Verify_Global_Search_About_Results.xlsx')]
    for case in cases:
        assert 'regression' in suite_markers_for_excel_case(case)
        wb = openpyxl.load_workbook(case, read_only=False)
        try:
            rows = list(wb['Steps'].values)
            assert wb['Steps'].sheet_view.showGridLines
            assert rows[1][0] is None
            assert all(row[1] in CCDI_EXCEL_ACTIONS for row in rows[2:])
            assert rows[-2][1] == 'write_page_content_results'
            assert rows[-1][1] == 'assert_no_failures'
        finally:
            wb.close()
