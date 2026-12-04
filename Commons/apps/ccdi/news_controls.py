"""News View PDF and Read More workflows using reviewed release-note content."""

from datetime import datetime
import math
from pathlib import Path
import re
from urllib.parse import urljoin, urlsplit

from playwright.sync_api import expect

from Commons.apps.ccdi.content_pages import READ_CONTENT
from Commons.apps.ccdi.pdf_controls import (
    inspect_downloaded_pdf, normalize_release_pdf_text, parse_release_pdf_sections,
)
from Commons.apps.ccdi.release_notes import normalize_release_text, parse_release_notes


class NewsFunctionalControls:
    RELEASE_PDF_PATH = '/CCDI_Hub_Release_Notes.pdf'

    # ---------------------------------------------------------------------------
    # Source-defined releases and controls on different News result pages
    # ---------------------------------------------------------------------------

    def _release_control_examples(self):
        """Choose the newest release and one beyond the first page when available."""
        records = parse_release_notes(self._page_source_text)
        self.select_news_category('Release Notes')
        size = self.page.locator('.releaseNewsItem:visible').count()
        assert size > 0, 'No Release Notes cards are displayed'
        older = records[min(size, len(records)-1)]
        examples = [records[0]]
        if older['version'] != records[0]['version']:
            examples.append(older)
        return records, examples

    def _find_news_release_card(self, record):
        """Locate a release by its version and traverse numbered pages as needed."""
        self.select_news_category('Release Notes')
        cards = self.page.locator('.releaseNewsItem:visible')
        size = cards.count()
        total = self._read_news_result_count()
        version = self.page.locator('[id$="_version"]').filter(has_text=re.compile(f"^{re.escape(record['version'])}$"))
        for number in range(1, math.ceil(total/size)+1):
            match = cards.filter(has=version)
            if match.count():
                expect(match).to_have_count(1)
                return match
            if number < math.ceil(total/size):
                self._go_to_news_page(number+1)
        raise AssertionError(f"News has no release card for {record['version']}: {record['title']}")

    # ---------------------------------------------------------------------------
    # View PDF clicks, document structure and release-content comparisons
    # ---------------------------------------------------------------------------

    def verify_news_release_pdf_downloads(self):
        """Exercise two View PDF controls and verify their cumulative release document."""
        def check():
            records, examples = self._release_control_examples()
            expected_url = urljoin(self.page.url, self.RELEASE_PDF_PATH)
            self._content_observed['Release PDF downloads'] = []
            for record in examples:
                card = self._find_news_release_card(record)
                before = set(self.page.context.pages)
                try:
                    with self.page.context.expect_event('request', predicate=lambda r: r.is_navigation_request() and urlsplit(r.url).path.lower().endswith('.pdf'), timeout=15000) as opened:
                        card.locator('.UpperContainer:visible .downloadPDF:visible').click(no_wait_after=True)
                    actual_url = opened.value.url
                    self._compare_content_field(record['version'], 'View PDF destination', expected_url, actual_url)
                    assert actual_url == expected_url, f'Unexpected PDF destination: {actual_url}'
                    # Headless Chromium may use a native PDF tab without normal HTML.
                    # Fetch the clicked URL in the same browser context to inspect its bytes.
                    response = self.page.request.get(actual_url, timeout=30000)
                    assert response.ok, f'PDF request failed: HTTP {response.status}'
                    assert 'application/pdf' in response.headers.get('content-type', '').lower(), 'View PDF returned a non-PDF response'
                    content = response.body()
                    document = inspect_downloaded_pdf(content)
                    sections = parse_release_pdf_sections(document['pages'])
                    expected = [(normalize_release_pdf_text(r['title']), r['date']) for r in records]
                    actual = [(r['title'], r['date']) for r in sections]
                    self._compare_content_field(record['version'], 'All PDF release titles, dates and order', expected, actual)
                    matching = [r for r in sections if r['date'] == record['date']]
                    assert len(matching) == 1, f"PDF has no unique section dated {record['date']}"
                    self._compare_content_field(record['version'], 'Complete selected-release PDF text',
                        normalize_release_pdf_text(record['body']), matching[0]['body'])
                    folder = self.output_dir / 'downloads' / 'news_release_notes' / record['version']
                    folder.mkdir(parents=True, exist_ok=True)
                    target = folder / Path(urlsplit(actual_url).path).name
                    target.write_bytes(content)
                    self._content_observed['Release PDF downloads'].append({**document,
                        'selected_version': record['version'], 'url': actual_url, 'path': str(target)})
                finally:
                    for popup in list(self.page.context.pages):
                        if popup not in before and not popup.is_closed():
                            popup.close()
        self._run_content_collection('News release PDF downloads', check)

    # ---------------------------------------------------------------------------
    # Read More navigation and full release-history content
    # ---------------------------------------------------------------------------

    def _compare_release_history_card(self, popup, record):
        """Verify the selected version's complete text, date, title and embedded links."""
        card = popup.locator(f"[id='post{record['id']}']")
        expect(card).to_be_visible()
        self._compare_content_field(record['version'], 'History article title', record['title'],
            normalize_release_text(card.locator('.cardTitleContainer').inner_text()))
        self._compare_content_field(record['version'], 'History article date', record['date'],
            datetime.strptime(card.locator('.cardDateContainer').inner_text(), '%B %d, %Y').date().isoformat())
        body = card.locator(f"[id='{record['id']}_desc']").evaluate(READ_CONTENT, '')
        self._compare_content_field(record['version'], 'Complete history article text', record['body'], normalize_release_text(body['body']))
        self._compare_content_links(record['version'], record['links'], body['links'])
        self._content_observed.setdefault('Release history', []).append({'version': record['version'], 'url': popup.url, **body})

    def verify_news_read_more(self):
        """Open the correct release from News and exercise the history year/version controls."""
        def check():
            records, examples = self._release_control_examples()
            for index, record in enumerate(examples):
                card = self._find_news_release_card(record)
                popup = None
                try:
                    with self.page.expect_popup(timeout=15000) as opened:
                        card.locator('.UpperContainer:visible .readMore:visible').click()
                    popup = opened.value
                    expected_url = urljoin(self.page.url, f"/release-notes#{record['id']}")
                    popup.wait_for_url(expected_url, wait_until='domcontentloaded', timeout=15000)
                    self._compare_content_field(record['version'], 'Read More selected-article URL', expected_url, popup.url)
                    if popup.get_by_role('button', name='Continue', exact=True).is_visible():
                        popup.get_by_role('button', name='Continue', exact=True).click()
                    self._compare_release_history_card(popup, record)
                    if index == 0:
                        versions = popup.locator('.dateListVersionText').all_text_contents()
                        self._compare_content_field('Release history', 'All available release versions',
                            sorted(f"Version: {r['version']}" for r in records), sorted(versions))
                        # One source-defined release in each year exercises collapsed groups.
                        for year in sorted({r['date'][:4] for r in records}, reverse=True):
                            selected = next(r for r in records if r['date'].startswith(year))
                            item = popup.locator('.dateListVersionText').filter(has_text=re.compile(f"^Version: {re.escape(selected['version'])}$"))
                            if not item.is_visible():
                                popup.locator('.yearTitle').filter(has_text=re.compile(f'^{year}$')).click()
                            item.click()
                            self._compare_release_history_card(popup, selected)
                finally:
                    if popup is not None and not popup.is_closed():
                        popup.close()
        self._run_content_collection('News Read More and release history', check)
