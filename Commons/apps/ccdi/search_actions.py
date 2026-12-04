"""CCDI search-result actions and independently verified destination context."""

import csv
from dataclasses import replace
import io
import json
import re
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from Commons.global_search import compare_search_records
from Commons.object_repository import ObjectRepository


class CCDISearchActions:
    # ---------------------------------------------------------------------------
    # Result selection and new-tab cleanup
    # ---------------------------------------------------------------------------

    def _first_verified_record(self, tab):
        assert self.last_verified and self.last_verified['tab'] == tab, f'Verify {tab} results before using their actions'
        records = self.read_current_results(tab)
        assert records, f'No {tab} result on the current page'
        expected = {row['id']: row for row in self.last_verified['expected']}
        assert records[0]['id'] in expected, 'The action target is absent from the independent source'
        return expected[records[0]['id']]

    def verify_entity_navigation(self, tab):
        def verify(evidence):
            record = self._first_verified_record(tab)
            evidence['expected'] = record
            original_url = self.page.url
            if tab == 'Studies':
                self.panel().get_by_role('button', name=re.compile('AVAILABLE ACTIONS', re.I)).first.click()
                action = self.page.get_by_text(re.compile(r'^VIEW STUDY$', re.I))
            else:
                action = self.panel().get_by_role('button', name=re.compile(r'^VIEW IN EXPLORE$', re.I)).first
            with self.page.expect_popup(timeout=30000) as opened:
                action.click()
            destination = opened.value
            try:
                destination.wait_for_load_state('domcontentloaded')
                evidence['actual'] = {'url': destination.url}
                expected_origin, actual = urlsplit(self.destination_url()), urlsplit(destination.url)
                assert (actual.scheme, actual.netloc) == (expected_origin.scheme, expected_origin.netloc), 'Result opened the wrong portal/environment'
                self.prepare_destination(destination)
                evidence['actual']['destination_tabs'] = destination.locator('[role="tab"]').all_text_contents()
                if tab == 'Studies':
                    assert actual.path.rstrip('/') == '/studies/' + record['id'], 'Study action lost the selected study'
                    expect(destination.locator('body')).to_contain_text(record['title'], timeout=30000)
                elif tab == 'Samples':
                    assert actual.path == '/exploreParticipants', 'Sample action opened the wrong Explore page'
                    assert parse_qs(actual.query).get('p_id') == [record['participant_id']], 'Sample action lost its participant context'
                    table = destination.locator(ObjectRepository('C3DC').xpath('ResultTabs/Samples-Tbl'))
                    expect(table).to_be_visible(timeout=30000)
                    expect(table).to_contain_text(record['id'], timeout=15000)
                    # Narrow popups can hide tab buttons inside More; the visible
                    # Samples table is required independently of that presentation.
                    selected = destination.get_by_role('tab', name=re.compile(r'^Samples\b'))
                    if selected.count():
                        expect(selected).to_have_attribute('aria-selected', 'true')
                else:
                    assert actual.path == '/exploreFiles', 'File action opened the wrong Explore page'
                    parameters = parse_qs(actual.query)
                    assert any(parameters.get(key) for key in ('p_id', 'file_id', 'f_id', 'filters')), (
                        f'File action lost its selection context: {destination.url}')
                    table = destination.locator(ObjectRepository('C3DC').xpath('ResultTabs/Files-Tbl'))
                    expect(table).to_contain_text(record['id'], timeout=15000)
                assert self.page.url == original_url, 'The result action replaced the Hub tab'
            finally:
                destination.close()
        self.record_check(f'{tab} result navigation', verify, tab=tab)

    # ---------------------------------------------------------------------------
    # CPI reference data, mapped identifiers and CSV export
    # ---------------------------------------------------------------------------

    def _participant_mapping_reference(self, participant_id):
        query = '''query SearchCPIReference($ids: [String], $first: Int) {
          participantOverview(participant_ids:$ids, first:$first) {
            participant_id cpi_data {
              associated_id repository_of_synonym_id domain_description domain_category data_location
            }
          }
        }'''
        response = self.page.request.post(self.destination_url().rstrip('/') + '/v1/graphql/',
            data={'query':query, 'variables':{'ids':[participant_id], 'first':1}}, timeout=30000)
        assert response.ok, f'CPI reference request returned HTTP {response.status}'
        payload = response.json()
        assert not payload.get('errors'), f'CPI reference request failed: {payload.get("errors")}'
        rows = payload['data']['participantOverview']
        assert len(rows) == 1 and rows[0]['participant_id'] == participant_id, 'CPI reference returned the wrong participant'
        def text(value):
            return '; '.join(value) if isinstance(value, list) else value or ''
        return [{'id':text(row['associated_id']), 'name':text(row['repository_of_synonym_id']),
                 'description':text(row['domain_description']), 'category':text(row['domain_category']),
                 'location':text(row['data_location'])} for row in rows[0]['cpi_data']]

    def verify_participant_mapping_actions(self):
        def verify(evidence):
            participant = self._first_verified_record('Participants')['id']
            expected = self._participant_mapping_reference(participant)
            assert expected, 'The CPI reference has no mappings for this scenario'
            evidence.update(expected=expected, reference='C3DC participantOverview / federated CPI')
            query_file = replace(self.app.query_file, parameters={'participant_id':participant})
            with self.participant_source() as source:
                table = source.fetch_tab_table(query_file, 'GlobalSearchParticipantMappings', apply_row_limit=False)
            required = [dict(zip(table.header, row)) for row in table.rows]
            for row in required:
                if row['category'].startswith('['):
                    row['category'] = '; '.join(json.loads(row['category']))
            provider = {(row['id'],row['name']):row for row in expected}
            assert all(provider.get((row['id'],row['name'])) == row for row in required), 'CPI reference lost or changed source synonym mappings'
            evidence['required_memgraph_mappings'] = required
            self.panel().get_by_role('button', name=re.compile('AVAILABLE ACTIONS', re.I)).click()
            self.page.get_by_text('VIEW CPI MAPPING', exact=True).click()
            modal = self.page.locator('[role="presentation"]').filter(
                has=self.page.get_by_text(re.compile(r'^Alternative Identifiers for Participant ')))
            expect(modal).to_contain_text(participant)
            expect(modal.locator('tbody tr')).to_have_count(len(expected), timeout=30000)
            cells = modal.locator('tbody tr').evaluate_all('rows=>rows.map(r=>Array.from(r.cells,c=>c.textContent.trim()))')
            actual = [dict(zip(('id','name','description','category','location'), row)) for row in cells]
            evidence['actual'] = actual
            # Associated IDs can legitimately repeat across different repositories.
            def identities(rows):
                return [dict(row, id=row['name'] + ':' + row['id']) for row in rows]
            compare_search_records(identities(expected), identities(actual))
            folder = self.app.output_dir / 'downloads' / 'global_search'
            folder.mkdir(parents=True, exist_ok=True)
            with self.page.expect_download(timeout=15000) as downloaded:
                modal.get_by_role('button', name=re.compile(r'DOWNLOAD.*ALTERNATIVE IDS', re.I)).click()
            download = downloaded.value
            target = folder / download.suggested_filename
            download.save_as(target)
            evidence['download'] = str(target)
            parsed = list(csv.reader(io.StringIO(target.read_text(encoding='utf-8-sig'))))
            assert parsed and parsed[0] == ['Participant ID','Name','Description','Category','Location'], 'Unexpected mapping export columns'
            export = [dict(zip(('id','name','description','category','location'), row)) for row in parsed[1:]]
            compare_search_records(identities(expected), identities(export))
            modal.get_by_role('button', name='close', exact=True).click()
            expect(modal).to_be_hidden()
        self.record_check('Participant CPI mapping and download', verify, tab='Participants')
