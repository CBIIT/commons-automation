"""Source-based accuracy and navigation checks for Global Search's About tab."""

import math
import re
from urllib.parse import parse_qs, urljoin, urlsplit

from playwright.sync_api import expect

from Commons.apps.ccdi.content_sources import about_search_snippet_fragments, expected_about_search_paths, parse_about_search_corpus
from Commons.apps.ccdi.release_notes import normalize_release_text


class GlobalSearchControls:
    SEARCH_LOCATORS = {'input': '#global_search_input', 'header_input': '#search_desktop',
        'count': '#global_search_results_count', 'cards': '[id^="global_search_card_"]',
        'page_size': '#pageSizeBlock'}

    # ---------------------------------------------------------------------------
    # Reviewed search corpus and actual search submission controls
    # ---------------------------------------------------------------------------

    def load_global_search_source(self, filename):
        """Load the supplied About corpus; other search tabs have independent sources."""
        self.load_page_content_source(filename)
        self._about_search_corpus = parse_about_search_corpus(self._page_source_text)
        self._search_case_results = {}

    def _submit_about_search(self, query):
        """Submit via the header button or results-page Enter action, then select About."""
        if urlsplit(self.page.url).path == '/sitesearch':
            search = self.page.locator(self.SEARCH_LOCATORS['input'])
            search.fill(query)
            search.press('Enter')
        else:
            self.page.locator(self.SEARCH_LOCATORS['header_input']).fill(query)
            self.ui.loc(self.repo.xpath('HomeControls/SearchButton')).first.click()
        self.page.wait_for_url(lambda url: urlsplit(str(url)).path == '/sitesearch' and
            parse_qs(urlsplit(str(url)).query).get('keyword') == [query], timeout=30000)
        expect(self.page.locator(self.SEARCH_LOCATORS['input'])).to_have_value(query)
        about = self.page.get_by_role('tab', name=re.compile(r'^About\b'))
        about.click()
        expect(about).to_have_attribute('aria-selected', 'true')
        panel = self.page.get_by_role('tabpanel')
        self._wait_for_about_search_results(panel)
        return panel

    def _wait_for_about_search_results(self, panel):
        """Wait for the numeric counter or the site's counterless empty-state label."""
        expect(panel.get_by_role('progressbar')).to_have_count(0, timeout=30000)
        ready = panel.locator(self.SEARCH_LOCATORS['count']).or_(panel.get_by_text('No data', exact=True)).first
        expect(ready).to_have_text(re.compile(r'^(?:[\d,]+|No data)$'), timeout=30000)

    # ---------------------------------------------------------------------------
    # All About result pages and source-backed snippet validation
    # ---------------------------------------------------------------------------

    def _read_about_search_page(self, panel):
        """Read stable card IDs without relying on generated CSS class names."""
        return panel.locator(self.SEARCH_LOCATORS['cards']).evaluate_all('''cards=>cards.map(card=>{
            const link=card.querySelector('a');
            return {title:card.querySelector('h3')?.textContent||'',href:link?.getAttribute('href')||'',
                snippet:link?.parentElement.previousElementSibling?.textContent||''};
        })''')

    def _collect_about_search_results(self, panel, query):
        """Verify result totals/page sizes and retain complete About membership."""
        counter = panel.locator(self.SEARCH_LOCATORS['count'])
        if not counter.count():
            expect(panel.get_by_text('No data', exact=True)).to_be_visible()
            expect(panel.locator(self.SEARCH_LOCATORS['cards'])).to_have_count(0)
            self._content_observed[query] = []
            return []
        total = int(counter.inner_text().replace(',', ''))
        if not total:
            expect(panel.locator(self.SEARCH_LOCATORS['cards'])).to_have_count(0)
            self._content_observed[query] = []
            return []
        size = int(panel.locator(self.SEARCH_LOCATORS['page_size']).inner_text().strip())
        pages = math.ceil(total/size)
        assert pages <= 100, f'Unexpected About page count: {pages}'
        observed = []
        self._content_observed[query] = observed
        for number in range(1, pages+1):
            if number > 1:
                previous = panel.locator(self.SEARCH_LOCATORS['cards']).first.inner_text()
                button = panel.locator('nav[aria-label="pagination navigation"] button').filter(has_text=re.compile(f'^{number}$'))
                button.click()
                expect(button).to_have_attribute('aria-current', 'true')
                expect(panel.locator(self.SEARCH_LOCATORS['cards']).first).not_to_have_text(previous, use_inner_text=True)
            expect(panel.locator(self.SEARCH_LOCATORS['cards'])).to_have_count(min(size, total-size*(number-1)))
            observed.extend(self._read_about_search_page(panel))
            assert int(panel.locator(self.SEARCH_LOCATORS['count']).inner_text().replace(',', '')) == total, 'Search total changed while paging'
        paths = [urlsplit(r['href']).path for r in observed]
        assert len(paths) == len(set(paths)), 'About results repeat a destination across pages'
        return observed

    def _verify_about_result_content(self, query, observed):
        """Check every hit against its source title, destination and excerpt fragments."""
        source = {record['path']: record for record in self._about_search_corpus}
        for result in observed:
            path = urlsplit(result['href']).path
            self._compare_content_field(query, f'Source-defined result: {path}', True, path in source)
            if path not in source:
                continue
            expected = source[path]
            self._compare_content_field(path, 'Search result title', expected['title'], normalize_release_text(result['title']))
            self._compare_content_field(path, 'Search result destination', urljoin(self.page.url, path), urljoin(self.page.url, result['href']))
            fragments, unsupported = about_search_snippet_fragments(expected, result['snippet'])
            self._compare_content_field(path, 'Snippet fragments come from the source', [], unsupported)
            self._compare_content_field(path, 'Snippet is not empty', True, bool(fragments))

    # ---------------------------------------------------------------------------
    # Positive queries, case handling and actual result-link navigation
    # ---------------------------------------------------------------------------

    def verify_global_search_results(self, query, target_path):
        """Require literal source matches while allowing additional legitimate fuzzy hits."""
        def check():
            required = expected_about_search_paths(self._about_search_corpus, query)
            assert required, f'{query!r} has no positive match in the reviewed search corpus'
            assert target_path in required, f'{target_path} is not a source match for {query!r}'
            panel = self._submit_about_search(query)
            # A previous no-match label can remain until the new search commits.
            expect(panel.locator(self.SEARCH_LOCATORS['count'])).to_have_text(
                re.compile(r'^[1-9][\d,]*$'), timeout=30000)
            observed = self._collect_about_search_results(panel, query)
            actual = {urlsplit(r['href']).path for r in observed}
            self._compare_content_field(query, 'Literal source matches are present', sorted(required), sorted(required & actual))
            self._verify_about_result_content(query, observed)
            earlier = self._search_case_results.get(query.casefold())
            if earlier is not None:
                self._compare_content_field(query, 'Case-insensitive result membership', sorted(earlier), sorted(actual))
            self._search_case_results[query.casefold()] = actual
            self._open_expected_search_result(panel, target_path, len(observed))
        self._run_content_collection(f'Global Search About: {query}', check)

    def _open_expected_search_result(self, panel, target_path, total):
        """Click a source-defined result and verify its destination renders content."""
        size = int(panel.locator(self.SEARCH_LOCATORS['page_size']).inner_text().strip())
        first = panel.locator('nav[aria-label="pagination navigation"] button').filter(has_text=re.compile(r'^1$'))
        if first.get_attribute('aria-current') != 'true':
            first.click()
            expect(first).to_have_attribute('aria-current', 'true')
        for number in range(1, math.ceil(total/size)+1):
            links = panel.locator(self.SEARCH_LOCATORS['cards']).locator('a')
            matches = [index for index, href in enumerate(links.evaluate_all('links=>links.map(a=>a.getAttribute("href"))'))
                       if urlsplit(href).path == target_path]
            if matches:
                expected_url = urljoin(self.page.url, target_path)
                links.nth(matches[0]).click(no_wait_after=True)
                self.page.wait_for_url(expected_url, wait_until='domcontentloaded', timeout=30000)
                expect(self.page.locator('.contentList')).not_to_have_text(re.compile(r'^\s*$'), timeout=15000)
                self._compare_content_field(target_path, 'Clicked result opens its page', expected_url, self.page.url)
                return
            if number < math.ceil(total/size):
                button = panel.locator('nav[aria-label="pagination navigation"] button').filter(has_text=re.compile(f'^{number+1}$'))
                button.click()
                expect(button).to_have_attribute('aria-current', 'true')
        raise AssertionError(f'No clickable result found for {target_path}')

    # ---------------------------------------------------------------------------
    # No-match results and removal of stale cards
    # ---------------------------------------------------------------------------

    def verify_global_search_no_results(self, query):
        """Require zero About results for a query absent from the reviewed corpus."""
        def check():
            assert not expected_about_search_paths(self._about_search_corpus, query), 'No-match query occurs in the source'
            panel = self._submit_about_search(query)
            expect(panel.get_by_text('No data', exact=True)).to_be_visible(timeout=15000)
            observed = self._collect_about_search_results(panel, query)
            self._compare_content_field(query, 'No results and no stale cards', [], observed)
        self._run_content_collection(f'Global Search About no-match: {query}', check)
