"""PDF failure detection, release-section comparisons and functional Excel wiring."""

from io import BytesIO
from pathlib import Path

import openpyxl
import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from Commons.apps.ccdi.pdf_controls import (
    inspect_downloaded_pdf, normalize_release_pdf_text, parse_release_pdf_sections,
)
from Commons.excel_testcase.apps.ccdi import CCDI_EXCEL_ACTIONS
from Commons.suite_config import suite_markers_for_excel_case

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[2]


def text_pdf(password=None):
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    font = DictionaryObject({NameObject('/Type'): NameObject('/Font'),
        NameObject('/Subtype'): NameObject('/Type1'), NameObject('/BaseFont'): NameObject('/Helvetica')})
    page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'):
        DictionaryObject({NameObject('/F1'): writer._add_object(font)})})
    stream = DecodedStreamObject()
    stream.set_data(b'BT /F1 12 Tf 72 720 Td (CONTACT FORM for a rare cancer study) Tj ET')
    page[NameObject('/Contents')] = writer._add_object(stream)
    if password is not None:
        writer.encrypt(password)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def test_pdf_reader_retains_actual_text_and_structure():
    data = text_pdf()
    result = inspect_downloaded_pdf(data)
    assert result['page_count'] == 1
    assert result['text'] == 'CONTACT FORM for a rare cancer study'
    assert result['fields'] == []
    assert result['byte_count'] == len(data)


@pytest.mark.parametrize('content', [b'', b'<html>404 Not Found</html>', b'%PDF-invalid file'])
def test_empty_html_and_corrupt_downloads_fail(content):
    with pytest.raises(ValueError):
        inspect_downloaded_pdf(content)


def test_blank_pdf_does_not_pass_as_a_readable_document():
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    stream = BytesIO()
    writer.write(stream)
    with pytest.raises(ValueError, match='no readable pages'):
        inspect_downloaded_pdf(stream.getvalue())


def test_permission_protected_pdf_with_empty_open_password_is_readable():
    assert inspect_downloaded_pdf(text_pdf(password=''))['page_count'] == 1


def test_pdf_that_requires_an_open_password_fails():
    with pytest.raises(ValueError, match='requires a password'):
        inspect_downloaded_pdf(text_pdf(password='required-password'))


def test_release_section_boundaries_preserve_continuations_and_exclude_page_furniture():
    pages = [
        'Table of Contents\nv1.0.0\nJanuary 3, 2026\n',
        'U.S. Department of Health and Human Services | National Institutes of Health\nPage 2 of 3\n'
        'CCDI Hub Release 2.0.0\nDATE OF RELEASE: JANUARY 3, 2026\nExactly 27 participants.\n',
        'U.S. Department of Health and Human Services | National Institutes of Health\nPage 3 of 3\n'
        '\x7f Continued paragraph.\nCCDI Hub Release 1.0.0\nDATE OF RELEASE: MAY 10, 2023\nOlder release.\n',
    ]
    records = parse_release_pdf_sections(pages)
    assert records == [
        {'title': 'CCDI Hub Release 2.0.0', 'date': '2026-01-03',
         'body': 'Exactly 27 participants. Continued paragraph.'},
        {'title': 'CCDI Hub Release 1.0.0', 'date': '2023-05-10', 'body': 'Older release.'},
    ]


@pytest.mark.parametrize('changed', ['Exactly 28 participants.', 'Exactly 27 samples.', 'exactly 27 participants.'])
def test_pdf_normalization_keeps_meaningful_word_number_and_case_changes(changed):
    assert normalize_release_pdf_text('Exactly 27 participants.') != normalize_release_pdf_text(changed)


def test_normalization_accepts_pdf_bullets_and_line_wrapping():
    assert normalize_release_pdf_text('\x7f Exactly\n27 participants ( in MCI ).') == 'Exactly 27 participants (in MCI).'


def test_functional_cases_register_source_steps_and_evidence_writers():
    cases = [p for p in (ROOT/'Testcases/CCDI/functional').glob('TC*.xlsx') if 8 <= int(p.name[2:4]) <= 11]
    assert len(cases) == 4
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
            assert (ROOT/'InputFiles/CCDI'/rows[3][3]).is_file()
        finally:
            wb.close()
