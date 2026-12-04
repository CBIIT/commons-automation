"""Real browser clicks verify publication handoffs and reject misleading anchors."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urldefrag

import openpyxl
import pytest
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from Commons.apps.ccdi.publication_content import click_publication_link
from Commons.excel_testcase.apps.ccdi import CCDI_EXCEL_ACTIONS
from Commons.suite_config import suite_markers_for_excel_case

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def publication_site():
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_GET(self):
            if self.path == '/redirect':
                self.send_response(302)
                self.send_header('Location', '/article')
                self.end_headers()
                return
            self.send_response(403 if self.path == '/paywall' else 200)
            self.send_header('Content-Type', 'application/pdf' if self.path == '/paper.pdf' else 'text/html')
            self.end_headers()
            self.wfile.write(b'<html><body>Publisher fixture</body></html>')

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    yield f'http://127.0.0.1:{server.server_port}'
    server.shutdown()
    server.server_close()
    worker.join(timeout=3)


@pytest.mark.parametrize('destination', ['/article', '/article#section', '/redirect', '/paper.pdf', '/paywall'])
def test_real_click_requests_source_url_and_preserves_hub(page, publication_site, destination):
    page.goto(publication_site + '/publications')
    expected = publication_site + destination
    page.set_content(f'<a href="{expected}" target="_blank">Read More</a>')
    evidence = {}
    click_publication_link(page, page.get_by_role('link'), expected, evidence, timeout=2000)
    assert evidence['href'] == expected
    assert evidence['requested_url'] == urldefrag(expected)[0]
    assert evidence['hub_url_after_click'] == publication_site + '/publications'
    assert evidence['status'] == 'PASSED'
    assert page.context.pages == [page]


@pytest.mark.parametrize('attributes, error', [
    ('href="/wrong" target="_blank"', AssertionError),
    ('href="/article"', AssertionError),
    ('href="/article" target="_blank" onclick="event.preventDefault()"', PlaywrightTimeoutError),
    ('href="/article" target="_blank" onclick="event.preventDefault();window.open(\'/wrong\')"', PlaywrightTimeoutError),
    ('href="/article" target="_blank" onclick="event.preventDefault();location.href=\'/article\'"', AssertionError),
])
def test_wrong_href_target_and_inert_or_overridden_click_fail(page, publication_site, attributes, error):
    page.goto(publication_site + '/publications')
    # Absolute URLs match the real publication card contract.
    attributes = attributes.replace('href="/', f'href="{publication_site}/')
    page.set_content(f'<a {attributes}>Read More</a>')
    evidence = {}
    with pytest.raises(error):
        click_publication_link(page, page.get_by_role('link'), publication_site + '/article', evidence, timeout=500)
    assert evidence.get('status') != 'PASSED'
    assert page.context.pages == [page]


def test_publication_navigation_case_is_registered_and_in_regression():
    path = ROOT / 'Testcases/CCDI/functional/TC14_CCDI_Verify_Publication_Link_Navigation.xlsx'
    book = openpyxl.load_workbook(path, read_only=True)
    rows = list(book['Steps'].iter_rows(values_only=True))
    book.close()
    assert list(rows[0]) == ['Input Excel', 'Action', 'Page', 'Params', 'Filter']
    assert [row[1] for row in rows[2:]] == [
        'accept_banner', 'load_page_content_source', 'verify_publication_link_navigation',
        'write_page_content_results', 'assert_no_failures',
    ]
    assert rows[3][3] == 'content/publicationsData.md'
    assert 'verify_publication_link_navigation' in CCDI_EXCEL_ACTIONS
    assert 'regression' in suite_markers_for_excel_case(path)
