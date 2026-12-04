"""Source parsing, exact negative comparisons and content testcase contracts."""

from pathlib import Path

import openpyxl
import pytest

from Commons.apps.ccdi.content_sources import (
    parse_static_content, parse_faq_content, parse_publication_content,
)
from Commons.apps.ccdi.content_pages import StaticContentPages
from Commons.excel_testcase.apps.ccdi import CCDI_EXCEL_ACTIONS
from Commons.suite_config import suite_markers_for_excel_case

pytestmark=pytest.mark.unit
ROOT=Path(__file__).resolve().parents[2]


def test_static_parser_preserves_full_text_and_links_but_excludes_metadata():
    content='''---
title: Example page
Header: https://example.org/header.png
---
Intro text.

## Section

| Property | Value |
| --- | --- |
| id | hidden_identifier |

Keep **all four** words. [Details](https://example.org/details?study=one).

```responsive-img
wide: https://example.org/diagram.png
alt: Diagram
Caption: Figure one.
```
'''
    source=parse_static_content(content)
    assert source['body']=='Intro text. Section Keep all four words. Details . Figure one.'
    assert source['links']==[['Details','https://example.org/details?study=one']]
    assert set(source['images'])=={'https://example.org/header.png','https://example.org/diagram.png'}
    assert 'hidden_identifier' not in source['body']


@pytest.mark.parametrize('component',['unsupported-widget','mci-table\ninvalid'])
def test_unknown_or_invalid_custom_components_fail(component):
    with pytest.raises((ValueError,KeyError)):
        parse_static_content('Intro.\n\n```'+component+'\ntitle: Example\n```')


def test_mci_component_values_are_preserved_as_typed_source_data():
    source=parse_static_content('''Intro.

```mci-disease-table
title: Enrollment as of November 9
header: [Diagnosis, Count]
body:
  - name: CNS
    value: 0
```
''')
    assert source['body']=='Intro.'
    assert source['components']['mci-disease-table']['body']==[{'name':'CNS','value':0}]


def test_markdown_dialect_preserves_literal_placeholders_and_automatic_links():
    source=parse_static_content('Results <published or shown> at (https://example.org/study).')
    assert source['body']=='Results <published or shown> at ( https://example.org/study ).'
    assert source['links']==[['https://example.org/study','https://example.org/study']]


def test_custom_table_footnote_remains_part_of_expected_visible_text():
    source=parse_static_content('''Before.

```mci-table
title: Assays
header: [Sample, Result]
body: [DNA, ES]
footer: Abbreviations must also be checked.
```

After.
''')
    assert source['body']=='Before. Abbreviations must also be checked. After.'


def test_faq_parser_retains_category_and_entire_answer():
    source=parse_faq_content('''---
categories:
  - id: access
    name: Data Access
---
# How can I access data?

First paragraph. [Guide](https://example.org/guide).

Second paragraph must be checked.

| Property | Value |
| --- | --- |
| id | question-one |
| category | access |
''')
    record,=source['records']
    assert record['question']=='How can I access data?'
    assert record['body']=='First paragraph. Guide . Second paragraph must be checked.'
    assert record['category']=='access'
    assert record['links']==[['Guide','https://example.org/guide']]


def test_publication_parser_uses_visible_fields_not_tracking_workbook_status():
    source=parse_publication_content('''# A new paper
### December 2026 | Journal name | 12345

Complete abstract with **four** participants.

Tags: **CCDI-MCI**, **AI**

| Property | Value |
| --- | --- |
| id | paper-one |
| link | https://example.org/paper.pdf |
| summary | Primary |
''')
    record,=source
    assert record=={'id':'paper-one','title':'A new paper','date':'December 2026','venue':'Journal name',
        'pmid':'12345','category':'Primary','url':'https://example.org/paper.pdf','tags':['CCDI-MCI','AI'],
        'body':'Complete abstract with four participants.'}


@pytest.mark.parametrize('field,expected,actual',[
    ('Text','Exactly four participants.','Exactly five participants.'),
    ('State enrollment',{'WYOMING':0},{'WYOMING':1}),
    ('Gene list',['A1CF','ABCA4'],['A1CF']),
    ('Links',[['Guide','https://right.example']],[['Guide','https://wrong.example']]),
])
def test_content_comparison_retains_meaningful_failures(field,expected,actual):
    app=StaticContentPages()
    app._content_checks=[]
    failures=[]
    app._fail=failures.append
    app._compare_content_field('Example',field,expected,actual)
    assert len(failures)==1
    check,=app._content_checks
    assert check['status']=='FAILED' and check['expected']==expected and check['actual']==actual
    if field=='Text':
        assert check['differences'][0]['expected_words']=='four'
        assert check['differences'][0]['actual_words']=='five'


def test_all_new_content_workbooks_use_registered_steps_and_regression_suite():
    cases=[p for p in (ROOT/'Testcases/CCDI/static').glob('TC*.xlsx') if 7<=int(p.name[2:4])<=18]
    assert len(cases)==12
    for case in cases:
        assert 'regression' in suite_markers_for_excel_case(case)
        wb=openpyxl.load_workbook(case,read_only=False)
        try:
            sheet=wb['Steps'];rows=list(sheet.values)
            assert sheet.sheet_view.showGridLines
            assert rows[0]==('Input Excel','Action','Page','Params','Filter')
            assert rows[1][0] is None
            assert all(row[1] in CCDI_EXCEL_ACTIONS for row in rows[2:])
            assert rows[-2][1]=='write_page_content_results'
            assert rows[-1][1]=='assert_no_failures'
            assert (ROOT/'InputFiles/CCDI'/rows[3][3]).is_file()
        finally:
            wb.close()
