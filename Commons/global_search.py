"""Reusable global-search workflows; adapters supply portal controls and data contracts."""

from collections import Counter
from dataclasses import dataclass, replace
from contextlib import nullcontext
import json
import math
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import Error as PlaywrightError, expect

from Commons import action_log, excel_writer


# ---------------------------------------------------------------------------
# Control configuration and independent result comparisons
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class GlobalSearchControls:
    header_input: str
    results_input: str
    result_count: str
    page_size: str
    identity_selector: str = 'h3'
    results_path: str = '/sitesearch'
    query_parameter: str = 'keyword'
    hash_routing: bool = False
    select_tab_before_response: bool = False
    empty_text: str = 'No data'
    timeout_ms: int = 60000
    max_pages: int = 100


def compare_search_records(expected, actual):
    """Compare complete records without discarding duplicates or extra result fields."""
    def membership(records):
        assert all(isinstance(row, dict) and row.get('id') for row in records), 'Search result has no identity'
        identities = [row['id'] for row in records]
        assert len(identities) == len(set(identities)), f'Duplicate search identities: {identities}'
        return Counter(json.dumps(row, sort_keys=True, ensure_ascii=False) for row in records)

    wanted, observed = membership(expected), membership(actual)
    missing, unexpected = wanted - observed, observed - wanted
    assert not (missing or unexpected), (
        f'Search records differ. Missing: {list(missing.elements())}; '
        f'Unexpected: {list(unexpected.elements())}')


def resolve_abbreviated_search_identity(displayed, candidates):
    """Resolve a rendered ellipsis only when one independent full identity matches."""
    if displayed in candidates:
        return displayed
    abbreviated = displayed.replace('…', '...')
    if '...' not in abbreviated:
        return displayed
    pattern = '^' + '.*'.join(re.escape(part) for part in abbreviated.split('...')) + '$'
    matches = [value for value in candidates if re.fullmatch(pattern, value)]
    assert len(matches) == 1, f'Ambiguous or unknown abbreviated search identity: {displayed!r}; matches={matches}'
    return matches[0]


# ---------------------------------------------------------------------------
# App integration and adapter extension points
# ---------------------------------------------------------------------------

class GlobalSearchApp:
    GLOBAL_SEARCH_CLASS = None

    @property
    def global_search(self):
        if '_global_search' not in self.__dict__:
            if self.GLOBAL_SEARCH_CLASS is None:
                raise NotImplementedError('This app has no global-search adapter')
            self._global_search = self.GLOBAL_SEARCH_CLASS(self)
        return self._global_search


class GlobalSearch:
    CONTROLS: GlobalSearchControls

    def __init__(self, app):
        self.app = app
        self.page = app.page
        self.checks = []
        self.last_verified = None

    def matches_search_response(self, response, query, tab):
        """Adapters identify the completed request for this query and result type."""
        raise NotImplementedError

    def expected_records(self, tab, query):
        """Return records from the app's independent source, never the search response."""
        raise NotImplementedError

    def read_current_results(self, tab):
        """Read one result page using the portal's own card/table schema."""
        raise NotImplementedError

    # -----------------------------------------------------------------------
    # Real search submission, category selection and result readiness
    # -----------------------------------------------------------------------

    def panel(self):
        return self.page.locator('[role="tabpanel"]:visible')

    def results_location(self, url):
        """Support both normal paths and the hash routes used by other Commons apps."""
        location = urlsplit(str(url))
        return urlsplit(location.fragment) if self.CONTROLS.hash_routing else location

    def wait_until_ready(self):
        panel = self.panel()
        ready = panel.locator(self.CONTROLS.result_count).or_(
            panel.get_by_text(self.CONTROLS.empty_text, exact=True))
        expect(ready).to_be_visible(timeout=self.CONTROLS.timeout_ms)
        expect(panel.get_by_role('progressbar')).to_have_count(0, timeout=self.CONTROLS.timeout_ms)
        return panel

    def select_category(self, tab):
        """Select a desktop result category; adapters may provide a mobile control."""
        category = self.page.get_by_role('tab', name=re.compile(rf'^{re.escape(tab)}\b'))
        expect(category).to_have_count(1, timeout=self.CONTROLS.timeout_ms)
        if category.get_attribute('aria-selected') != 'true':
            category.click()
        expect(category).to_have_attribute('aria-selected', 'true')

    def submit(self, query, tab):
        """Submit through the UI and wait for a response belonging to this search."""
        controls = self.CONTROLS
        on_results = self.results_location(self.page.url).path == controls.results_path
        search = self.page.locator((controls.results_input if on_results else controls.header_input) + ':visible')
        expect(search).to_have_count(1)
        search.fill(query)
        with self.page.expect_response(
                lambda response: self.matches_search_response(response, query, tab),
                timeout=controls.timeout_ms) as completed:
            search.press('Enter')
            if controls.select_tab_before_response:
                self.page.wait_for_url(lambda url: (
                    self.results_location(url).path == controls.results_path and
                    parse_qs(self.results_location(url).query).get(controls.query_parameter) == [query]
                ), timeout=controls.timeout_ms)
                self.select_category(tab)
        response = completed.value
        assert response.ok, f'Search request returned HTTP {response.status}'
        payload = response.json()
        assert not payload.get('errors'), f'Search backend errors: {payload["errors"]}'
        response.finished()
        self.page.wait_for_url(lambda url: (
            self.results_location(url).path == controls.results_path and
            parse_qs(self.results_location(url).query).get(controls.query_parameter) == [query]
        ), timeout=controls.timeout_ms)
        expect(self.page.locator(controls.results_input + ':visible')).to_have_value(query)
        self.wait_until_ready()
        self.select_category(tab)
        self.wait_until_ready()

    def set_page_size(self, tab, query, size):
        """Change the visible page-size control and await that page's own response."""
        panel = self.panel()
        control = panel.locator(self.CONTROLS.page_size)
        if control.inner_text().strip() == str(size):
            return
        control.click()
        def matches(response):
            return (self.matches_search_response(response, query, tab) and
                    response.request.post_data_json.get('variables', {}).get('first') == size)
        with self.page.expect_response(matches, timeout=self.CONTROLS.timeout_ms) as completed:
            panel.locator('#pagelist').get_by_text(str(size), exact=True).click()
        response = completed.value
        assert response.ok and not response.json().get('errors'), 'Page-size request failed'
        response.finished()
        expect(control).to_have_text(str(size))
        self.wait_until_ready()

    # -----------------------------------------------------------------------
    # All-page collection and exact result verification
    # -----------------------------------------------------------------------

    def collect_results(self, tab):
        panel = self.wait_until_ready()
        counter = panel.locator(self.CONTROLS.result_count)
        if not counter.count():
            expect(panel.get_by_text(self.CONTROLS.empty_text, exact=True)).to_be_visible()
            assert not self.read_current_results(tab), 'Empty search retains stale records'
            return []
        total = int(counter.inner_text().replace(',', '').strip())
        if not total:
            assert not self.read_current_results(tab), 'Zero result count retains stale records'
            return []
        size = int(panel.locator(self.CONTROLS.page_size).inner_text().strip())
        assert size > 0, 'Search page size must be positive'
        pages = math.ceil(total / size)
        assert pages <= self.CONTROLS.max_pages, f'Search exceeds the {self.CONTROLS.max_pages}-page safety limit'
        records = []
        for number in range(1, pages + 1):
            if number > 1:
                identity = panel.locator(self.CONTROLS.identity_selector).first
                previous = identity.inner_text()
                button = panel.get_by_role('button', name=re.compile(rf'^(?:Go to )?page {number}$', re.I))
                button.click()
                expect(button).to_have_attribute('aria-current', 'true')
                expect(identity).not_to_have_text(previous, timeout=self.CONTROLS.timeout_ms)
                self.wait_until_ready()
            current = self.read_current_results(tab)
            assert len(current) == min(size, total - size * (number - 1)), f'Wrong result count on page {number}'
            assert int(counter.inner_text().replace(',', '')) == total, 'Search count changed while paging'
            records.extend(current)
        assert len({row['id'] for row in records}) == total, 'Search repeats records across pages'
        self.last_collection = {'total': total, 'page_size': size, 'pages': pages}
        return records

    def verify_results(self, tab, query, expected_state='found', page_size=None):
        """Record failures and continue so the Excel testcase can save all evidence."""
        evidence = {'tab': tab, 'query': query, 'status': 'FAILED'}
        self.checks.append(evidence)
        self.last_verified = None
        try:
            assert expected_state in ('found', 'empty'), f'Unknown expected state: {expected_state}'
            expected = self.expected_records(tab, query)
            evidence['expected'] = expected
            self.expected_count = len(expected)
            assert bool(expected) == (expected_state == 'found'), f'Source data does not support the {expected_state!r} search scenario'
            self.submit(query, tab)
            if expected and page_size:
                self.set_page_size(tab, query, page_size)
            ready = self.panel().locator(self.CONTROLS.result_count).or_(
                self.panel().get_by_text(self.CONTROLS.empty_text, exact=True)).first
            expected_count_text = (rf'^{len(expected):,}$|^{len(expected)}$' if expected else
                                   rf'^(?:0|{re.escape(self.CONTROLS.empty_text)})$')
            expect(ready).to_have_text(re.compile(expected_count_text), timeout=self.CONTROLS.timeout_ms)
            actual = self.collect_results(tab)
            evidence.update(actual=actual, url=self.page.url)
            if actual:
                evidence['pagination'] = self.last_collection
            compare_search_records(expected, actual)
            evidence['status'] = 'PASSED'
            if expected:
                self.last_verified = evidence
        except (PlaywrightError, AssertionError, ValueError, KeyError) as error:
            evidence['detail'] = str(error)
            self.app._fail(f'Global search {tab} / {query}: {error}')
        with action_log.pytest_table_output_live():
            print(f'[Global search] {tab} / {query}: {evidence["status"]}', flush=True)

    def record_check(self, label, operation, *, tab='', query=''):
        """Keep independent action/a11y failures in the normal report and continue."""
        evidence = {'tab': tab, 'query': query, 'action': label, 'status': 'FAILED'}
        self.checks.append(evidence)
        try:
            operation(evidence)
            evidence['status'] = 'PASSED'
        except (PlaywrightError, AssertionError, ValueError, KeyError, OSError) as error:
            evidence['detail'] = str(error)
            self.app._fail(f'Global search {label}: {error}')
        with action_log.pytest_table_output_live():
            print(f'[Global search action] {label}: {evidence["status"]}', flush=True)
        return evidence['status'] == 'PASSED'

    # -----------------------------------------------------------------------
    # Per-query diagnostic evidence and comparison workbook
    # -----------------------------------------------------------------------

    def write_results(self, testcase_name):
        stem = Path(testcase_name).stem
        target = self.app.output_dir / f'Output_{stem}'
        target.with_suffix('.json').write_text(json.dumps({
            'application': self.app.NAME, 'environment': self.app.settings.env,
            'expected_data_application': getattr(self, 'EXPECTED_DATA_APP', self.app.NAME),
            'query_workbook': str(self.app.query_file.path) if self.app.query_file else None,
            'checks': self.checks,
        }, indent=2, ensure_ascii=False))
        header = ['Tab', 'Query', 'Status', 'Expected', 'Actual', 'Detail']
        rows = [[check.get(key, '') if key not in ('expected', 'actual') else
                 json.dumps(check.get(key), ensure_ascii=False)
                 for key in ('tab', 'query', 'status', 'expected', 'actual', 'detail')]
                for check in self.checks]
        excel_writer.write_sheet(target.with_suffix('.xlsx'), 'GlobalSearch', header, rows)


# ---------------------------------------------------------------------------
# Shared C3DC-backed participant cards and source validation
# ---------------------------------------------------------------------------

class ParticipantGlobalSearch(GlobalSearch):
    SEARCH_OPERATION = 'globalSearch'
    STUDY_CONTROLS = 'a[href*="/studies/"]'
    DESTINATION_NEW_TAB = False
    PARTICIPANT_QUERY_TAB = 'GlobalSearchParticipants'

    def participant_source(self):
        return nullcontext(self.app.source)

    def destination_url(self):
        raise NotImplementedError

    def destination_table(self, page):
        raise NotImplementedError

    def prepare_destination(self, page):
        pass

    # -----------------------------------------------------------------------
    # Request synchronization and independent participant expectations
    # -----------------------------------------------------------------------

    def matches_search_response(self, response, query, tab):
        if tab != 'Participants':
            raise ValueError(f'Participant search has no {tab!r} adapter yet')
        if response.request.method != 'POST':
            return False
        try:
            payload = response.request.post_data_json
        except (PlaywrightError, ValueError):
            return False
        return (isinstance(payload, dict) and payload.get('operationName') == self.SEARCH_OPERATION
                and payload.get('variables', {}).get('input') == query
                and re.search(r'\bparticipants\s*\{', payload.get('query', '')) is not None)

    def expected_records(self, tab, query):
        if tab != 'Participants':
            raise ValueError(f'Participant search has no {tab!r} expectations yet')
        assert self.app.query_file is not None, 'Load the global-search query workbook first'
        query_file = replace(self.app.query_file, parameters={
            **self.app.query_file.parameters, 'participant_id': query.upper(),
        })
        with self.participant_source() as source:
            table = source.fetch_tab_table(
                query_file, self.PARTICIPANT_QUERY_TAB, apply_row_limit=False)
        assert len(table.rows) < 1001, 'Participant expectations exceed their safety limit; narrow the search'
        records = []
        for row in table.rows:
            record = dict(zip(table.header, row))
            records.append({'id': record['participant_id'],
                            'sex_at_birth': record['sex_at_birth'],
                            'study_ids': sorted(json.loads(record['study_ids']))})
        return records

    # -----------------------------------------------------------------------
    # Participant card reading without generated CSS class selectors
    # -----------------------------------------------------------------------

    def read_current_results(self, tab):
        if tab != 'Participants':
            raise ValueError(f'Participant search has no {tab!r} reader yet')
        return self.panel().locator('h3').evaluate_all('''(headings, studySelector) => headings.map(heading => {
            let card = heading.parentElement;
            while (card && !card.querySelector('h6')) card = card.parentElement;
            if (!card || card.querySelectorAll('h3').length !== 1)
                throw new Error('Cannot identify one participant card');
            const field = Array.from(card.querySelectorAll('h6')).find(
                label => label.textContent.trim().replace(/:$/, '').toLowerCase() === 'sex at birth');
            const studies = Array.from(card.querySelectorAll(studySelector)).map(control =>
                control.tagName === 'A' ? decodeURIComponent(new URL(control.href).pathname.split('/').pop())
                : control.textContent.trim());
            return {id: heading.textContent.trim(),
                sex_at_birth: field?.nextElementSibling?.textContent.trim() || '',
                study_ids: Array.from(new Set(studies)).sort()};
        })''', self.STUDY_CONTROLS)

    # -----------------------------------------------------------------------
    # Selected participant navigation and preserved Explore filter context
    # -----------------------------------------------------------------------

    def verify_participant_navigation(self):
        evidence = {'tab': 'Participants', 'query': '', 'status': 'FAILED', 'action': 'View in Explore Dashboard'}
        self.checks.append(evidence)
        destination = self.page
        try:
            assert self.last_verified is not None, 'A successful positive search is required before navigation'
            verified = self.last_verified
            evidence.update(query=verified['query'], expected=verified['expected'])
            assert len(verified['expected']) == 1, 'Choose one independently verified participant'
            participant_id = verified['expected'][0]['id']
            evidence['source_url'] = self.page.url
            expect(self.panel().get_by_role('heading', name=participant_id, exact=True)).to_be_visible()
            self.panel().get_by_role('button', name=re.compile(r'^AVAILABLE ACTIONS$', re.I)).click()
            action = self.page.get_by_text('VIEW IN EXPLORE DASHBOARD', exact=True)
            if self.DESTINATION_NEW_TAB:
                with self.page.expect_popup(timeout=30000) as opened:
                    action.click()
                destination = opened.value
                assert self.page.url == evidence['source_url'], 'Opening Explore replaced the source search tab'
            else:
                action.click()
            destination.wait_for_url(lambda url: urlsplit(str(url)).path == '/exploreParticipants', timeout=30000)
            actual_url = urlsplit(destination.url)
            expected_origin = urlsplit(self.destination_url())
            evidence['url'] = destination.url
            evidence['opened_in_new_tab'] = destination != self.page
            assert (actual_url.scheme, actual_url.netloc) == (expected_origin.scheme, expected_origin.netloc), 'Search opened the wrong portal/environment'
            assert parse_qs(actual_url.query).get('p_id') == [participant_id], 'Explore URL lost the selected participant'
            self.prepare_destination(destination)
            tab = destination.get_by_role('tab', name=re.compile(r'^Participants\b'))
            tab.click()
            expect(tab).to_have_attribute('aria-selected', 'true')
            table = self.destination_table(destination)
            expect(table.locator('tbody tr')).to_have_count(1, timeout=30000)
            headers = [text.strip() for text in table.locator('thead th').all_text_contents()]
            index = headers.index('Participant ID')
            cell = table.locator('tbody tr').locator('td').nth(index)
            expect(cell).to_have_text(participant_id, timeout=30000)
            evidence.update(actual={'participant_id': cell.inner_text().strip(),
                                    'row_count': table.locator('tbody tr').count()}, status='PASSED')
        except (PlaywrightError, AssertionError, ValueError, KeyError) as error:
            evidence['detail'] = str(error)
            self.app._fail(f'Global search participant navigation: {error}')
        finally:
            if destination != self.page and not destination.is_closed():
                destination.close()
