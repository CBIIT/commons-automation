"""MCI reference tables and enrollment values supplied by the reviewed Markdown."""

import re

from playwright.sync_api import expect

from Commons.apps.ccdi.content_sources import parse_static_content
from Commons.apps.ccdi.release_notes import normalize_release_text


class MCIContentPages:

    # ---------------------------------------------------------------------------
    # Assay table and complete gene list
    # ---------------------------------------------------------------------------

    def verify_mci_reference_tables(self):
        """Compare the assay table, reporting labels and all listed genes."""
        def compare():
            components=parse_static_content(self._page_source_text)['components']
            table=components['mci-table']
            root=self.page.locator('.MCITableContainer:visible')
            for field,selector,expected in [('Title','.mciTableTitle',table['title']),
                ('Headers','.mciTableHeaderListItem',table['header']),('All assay cells','.mciTableBodyListItem',table['body'])]:
                actual=root.locator(selector).all_text_contents()
                actual=[normalize_release_text(t) for t in actual]
                self._compare_content_field('MCI assays',field,expected,actual[0] if isinstance(expected,str) and len(actual)==1 else actual)
            genes=components['mci-search-table']
            root=self.page.locator('.MCISearchTableContainer:visible')
            self._compare_content_field('MCI genes','Title',genes['title'],normalize_release_text(root.locator('.mciTableTitle').inner_text()))
            expected=[g.strip() for g in genes['body'].split(',') if g.strip()]
            actual=root.locator('.mciTableBodyListItem').all_text_contents()
            self._compare_content_field('MCI genes','Complete gene list',expected,actual)
            self._content_observed['MCI reference tables']={'genes':actual}
        self._run_content_collection('MCI reference tables',compare)

    # ---------------------------------------------------------------------------
    # Diagnosis enrollment table and keyboard-accessible state map
    # ---------------------------------------------------------------------------

    def verify_mci_enrollment_content(self):
        """Compare diagnosis counts, populated state markers and zero-state exclusion."""
        def compare():
            components=parse_static_content(self._page_source_text)['components']
            self.goto('MCI')
            diagnosis=components['mci-disease-table']
            root=self.page.locator('.MCIDiseaseTableContainer:visible')
            expect(root).to_be_visible()
            self._compare_content_field('MCI enrollment','Diagnosis table title',diagnosis['title'],normalize_release_text(root.locator('.mciTableTitle').inner_text()))
            self._compare_content_field('MCI enrollment','Diagnosis headers',diagnosis['header'],root.locator('.mciTableHeaderListItem').all_text_contents())
            expected=[str(v) for row in diagnosis['body'] for v in (row['name'],row['value'])]
            actual=root.locator('.mciTableBodyListItem').all_text_contents()
            self._compare_content_field('MCI enrollment','Diagnosis names and participant counts',expected,actual)
            state_map=components['mci-map']
            section=self.page.locator('.mci-enrollment-map-section')
            self._compare_content_field('MCI enrollment','State map title and reporting date',state_map['title'],section.locator('h4').inner_text())
            region=section.locator('.mci-map-keyboard-region')
            live=section.locator('[aria-live="polite"]')
            region.press('Home')
            observed={}
            populated=[row for row in state_map['data'] if row[3]>0]
            self._content_observed['MCI enrollment']={'diagnosis_cells':actual,'states':observed}
            for index in range(len(populated)):
                text=live.inner_text()
                match=re.fullmatch(r'Selected: (.+), ([\d,]+) enrolled\.',text.strip())
                assert match,f'Unexpected state marker announcement: {text}'
                assert match[1] not in observed,f'Repeated map marker: {match[1]}'
                observed[match[1]]=int(match[2].replace(',',''))
                if index+1<len(populated):
                    region.press('ArrowRight')
                    expect(live).not_to_have_text(text)
            expected={row[2]:row[3] for row in populated}
            self._compare_content_field('MCI enrollment','Every populated state marker',expected,observed)
            zero_states=[row[2] for row in state_map['data'] if row[3]==0]
            self._compare_content_field('MCI enrollment','Zero-enrollment states have no populated marker',[],sorted(set(zero_states)&set(observed)))
            self._content_observed['MCI enrollment']={'diagnosis_cells':actual,'states':observed}
        self._run_content_collection('MCI enrollment',compare)
