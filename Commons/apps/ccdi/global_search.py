"""CCDI participant search with independent C3DC data and cross-portal navigation."""

from contextlib import contextmanager
from dataclasses import replace
import re
from urllib.parse import urlsplit

from playwright.sync_api import Error as PlaywrightError, expect

from Commons.db_source import create_expected_data_source
from Commons.global_search import GlobalSearchControls, ParticipantGlobalSearch, resolve_abbreviated_search_identity
from Commons.object_repository import ObjectRepository
from Commons.settings import get_app_settings
from Commons.apps.ccdi.search_actions import CCDISearchActions
from Commons.apps.ccdi.search_presentation import CCDISearchPresentation


class CCDIGlobalSearch(CCDISearchActions, CCDISearchPresentation, ParticipantGlobalSearch):
    CONTROLS = GlobalSearchControls(
        header_input=':is(#search_desktop, #search_tablet, #search_mobile)', results_input='#global_search_input',
        result_count='#global_search_results_count', page_size='#pageSizeBlock',
        identity_selector=':is(h3, a[role="button"])',
        select_tab_before_response=True,
    )
    SEARCH_OPERATION = 'c3dcGlobalSearchParticipants'
    STUDY_CONTROLS = 'h6 + button'
    EXPECTED_DATA_APP = 'C3DC'
    DESTINATION_NEW_TAB = True

    # ---------------------------------------------------------------------------
    # Federated participant requests and source connection cleanup
    # ---------------------------------------------------------------------------

    def matches_search_response(self, response, query, tab):
        if tab == 'Data Model':
            payload = response.request.post_data_json if response.request.method == 'POST' else None
            return (urlsplit(response.url).netloc == urlsplit(self.app.settings.url).netloc and
                    isinstance(payload, dict) and payload.get('operationName') == 'globalSearch' and
                    payload.get('variables', {}).get('input') == query)
        source_origin = urlsplit(self.destination_url())
        request_origin = urlsplit(response.url)
        if (request_origin.scheme, request_origin.netloc) != (source_origin.scheme, source_origin.netloc):
            return False
        if getattr(self, 'expected_count', None) == 0:
            try:
                payload = response.request.post_data_json if response.request.method == 'POST' else None
            except (PlaywrightError, ValueError):
                return False
            return (isinstance(payload, dict) and payload.get('operationName') == 'c3dcGlobalSearchCounts'
                    and payload.get('variables', {}).get('input') == query)
        if tab == 'Participants':
            return super().matches_search_response(response, query, tab)
        payload = response.request.post_data_json if response.request.method == 'POST' else None
        return (isinstance(payload, dict) and payload.get('operationName') == 'c3dcGlobalSearch' + tab
                and payload.get('variables', {}).get('input') == query)

    def expected_records(self, tab, query):
        if tab == 'Participants':
            return super().expected_records(tab, query)
        if tab == 'Data Model':
            assert query == 'ZZQX987654321QXZZ', 'A reviewed positive model source is required for other Data Model queries'
            return []
        assert tab in ('Studies', 'Samples', 'Files'), f'Unsupported search tab: {tab}'
        assert self.app.query_file is not None, 'Load the search query workbook first'
        parameters = {'query': query.lower() if tab == 'Studies' else query.upper(),
                      'participant_id': query.upper()}
        query_file = replace(self.app.query_file, parameters=parameters)
        with self.participant_source() as source:
            table = source.fetch_tab_table(query_file, 'GlobalSearch' + tab, apply_row_limit=False)
        assert len(table.rows) < 1001, 'Search expectations exceed their safety limit'
        records = [dict(zip(table.header, row)) for row in table.rows]
        if tab == 'Files':
            self._expected_file_records = records
        return records

    # ---------------------------------------------------------------------------
    # Entity-card metadata and broader participant searches
    # ---------------------------------------------------------------------------

    def read_current_results(self, tab):
        if tab == 'Participants':
            return super().read_current_results(tab)
        if tab == 'Data Model':
            return [{'id': text} for text in self.panel().locator('h3').all_text_contents()]
        identity = 'a[role="button"]' if tab == 'Files' else 'h3'
        records = self.panel().locator(identity).evaluate_all('''(headings, tab) => headings.map(heading => {
            let card = heading.parentElement;
            while (card && !card.querySelector('h6')) card = card.parentElement;
            if (!card) throw new Error('Cannot locate the result card');
            const field = name => {
                const label = Array.from(card.querySelectorAll('h6')).find(e =>
                    e.textContent.trim().replace(/:$/, '').toLowerCase() === name);
                return label?.nextElementSibling?.textContent.trim() || '';
            };
            const id = heading.textContent.trim();
            if (tab === 'Studies') return {id, title:field('study name'), status:field('study status')};
            if (tab === 'Samples') return {id, participant_id:field('participant id'),
                study_id:field('study id'), status:field('sample tumor status')};
            return {id, file_type:field('file type')};
        })''', tab)
        if tab == 'Files':
            aliases = {}
            for record in records:
                displayed = record['id']
                candidates = [row['id'] for row in self._expected_file_records
                              if row['file_type'] == record['file_type']]
                record['id'] = resolve_abbreviated_search_identity(displayed, candidates)
                if displayed != record['id']:
                    aliases[displayed] = record['id']
            if aliases and self.checks:
                self.checks[-1].setdefault('displayed_file_abbreviations', {}).update(aliases)
        return records

    def verify_broader_participant_search(self, query, mode):
        assert mode in ('prefix', 'keyword'), f'Unsupported participant search mode: {mode}'
        previous = self.PARTICIPANT_QUERY_TAB
        self.PARTICIPANT_QUERY_TAB = 'GlobalSearchParticipant' + mode.title()
        try:
            self.verify_results('Participants', query, page_size=100 if mode == 'keyword' else None)
        finally:
            self.PARTICIPANT_QUERY_TAB = previous

    @contextmanager
    def participant_source(self):
        """Hub participant results come from C3DC; close each owned source reliably."""
        source = create_expected_data_source(get_app_settings('C3DC', self.app.settings.env))
        try:
            yield source
        finally:
            source.close()

    # ---------------------------------------------------------------------------
    # C3DC destination environment, banner and participant table
    # ---------------------------------------------------------------------------

    def destination_url(self):
        return get_app_settings('C3DC', self.app.settings.env).url

    def destination_table(self, page):
        repo = ObjectRepository('C3DC')
        return page.locator(repo.xpath('ResultTabs/Participants-Tbl'))

    def prepare_destination(self, page):
        page.wait_for_load_state('load', timeout=30000)
        expect(page.locator('body')).to_contain_text('About C3DC', timeout=30000)
        repo = ObjectRepository('C3DC')
        banner = page.locator(repo.xpath('Navbar/WarningBan_Continue_Btn'))
        if banner.is_visible():
            banner.click()
            expect(banner).to_be_hidden()
