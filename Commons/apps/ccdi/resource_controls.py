"""MCI gene-search controls and the Rare Cancer contact-form download."""

from hashlib import sha256
from pathlib import Path
import json
import re

from playwright.sync_api import expect

from Commons.apps.ccdi.content_pages import RESOURCE_ROUTES
from Commons.apps.ccdi.content_sources import load_content_snapshot, parse_static_content, resource_navigation_titles
from Commons.apps.ccdi.pdf_controls import inspect_downloaded_pdf, normalize_release_pdf_text
from Commons.apps.ccdi.release_notes import normalize_release_text
from Commons.settings import input_dir


RESOURCE_NAVIGATION_FILES = {
    'MCI': 'mciData.md', 'Tools': 'toolsData.md', 'ParticipantIndex': 'cpiData.md',
    'Federation': 'federationData.md', 'RareCancer': 'rareCancerData.md',
    'DataUsagePolicies': 'dataUsagePolicies.md', 'PMTL': 'pmtlData.md',
    'JSON2TSV': 'MCI_JSON2TSV.md', 'Events': 'eventAnnouncements.md',
}


class ResourceFunctionalControls:
    GENE_LOCATORS = {'table': '.MCISearchTableContainer:visible',
                     'input': 'input', 'cells': '.mciTableBodyListItem',
                     'clear': '.clearIconContainer.active'}

    # ---------------------------------------------------------------------------
    # Source-defined section controls and real pointer navigation
    # ---------------------------------------------------------------------------

    def load_resource_navigation_sources(self):
        """Initialize one case with the existing reviewed snapshots for nine pages."""
        self._navigation_sources = {}
        provenance = {}
        for page_name, filename in RESOURCE_NAVIGATION_FILES.items():
            content, metadata = load_content_snapshot(Path(input_dir(self.NAME)) / 'content' / filename)
            self._navigation_sources[page_name] = content
            provenance[page_name] = metadata
        self._page_source_metadata = {'sources': provenance}
        self._content_checks, self._content_observed = [], {}

    def _click_visible_resource_topic(self, topic):
        """Click the visible hit-tested link without a second automatic page scroll."""
        topic.scroll_into_view_if_needed(timeout=10000)
        self.page.wait_for_function("""topic=>{
            const r=topic.getBoundingClientRect();
            const hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
            return r.top>=0&&r.bottom<=innerHeight&&(hit===topic||topic.contains(hit));
        }""", arg=topic.element_handle(), timeout=5000)
        bounds = topic.bounding_box()
        assert bounds, 'Topic has no visible bounding box'
        self.page.mouse.click(bounds['x'] + bounds['width']/2, bounds['y'] + bounds['height']/2)

    def verify_resource_section_navigation(self, page_name):
        """Verify every source section, selected sidebar state and Back to Top."""
        def check():
            titles = resource_navigation_titles(self._navigation_sources[page_name])
            self.goto(RESOURCE_ROUTES[page_name])
            topics = self.page.locator('.navTopicItem:visible')
            expect(topics.first).to_be_visible()
            actual = [normalize_release_text(t) for t in topics.all_text_contents()]
            self._compare_content_field(page_name, 'Sidebar section names and order', titles, actual)
            assert actual == titles, 'Sidebar differs from the reviewed source; see comparison evidence'
            observed = []
            self._content_observed[page_name] = observed
            for index, title in enumerate(titles):
                topic = topics.nth(index)
                target_id = topic.get_attribute('name')
                assert target_id, f'{title}: section control has no target'
                target = self.page.locator('.contentList').locator(f'[id={json.dumps(target_id)}]:visible')
                expect(target).to_have_count(1)
                self._click_visible_resource_topic(topic)
                expect(topic).to_have_class(re.compile(r'\bselected\b'))
                expect(target).to_be_in_viewport(ratio=0.5, timeout=10000)
                self._compare_content_field(f'{page_name}: {title}', 'Navigated section heading',
                    title, normalize_release_text(target.text_content()))
                observed.append({'section': title, 'target_id': target_id,
                    'selected_class': topic.get_attribute('class'), 'heading_bounds': target.bounding_box(),
                    'displayed_heading': target.inner_text(),
                    'scroll_y': self.page.evaluate('window.scrollY'), 'pointer_hit_verified': True})
            self.page.locator('footer:visible').first.scroll_into_view_if_needed()
            assert self.page.evaluate('window.scrollY') > 100, 'Page did not scroll down before Back to Top'
            self.ui.loc(self.repo.xpath('HomeControls/BackToTop')).first.click()
            self.page.wait_for_function('window.scrollY<=5', timeout=10000)
            self._compare_content_field(page_name, 'Back to Top restores page start', True,
                self.page.evaluate('window.scrollY<=5'))
        self._run_content_collection(f'{page_name} section navigation', check)

    # ---------------------------------------------------------------------------
    # Source-derived gene search, case handling, no matches and clear
    # ---------------------------------------------------------------------------

    def open_mci_gene_search(self):
        """Load the complete source gene list before exercising its search control."""
        source = parse_static_content(self._page_source_text)
        self._expected_mci_genes = [g.strip() for g in source['components']['mci-search-table']['body'].split(',') if g.strip()]
        self.goto('MCI')
        self._run_content_collection('Initial gene list', lambda: self._verify_mci_gene_results('Initial gene list', self._expected_mci_genes))

    def _verify_mci_gene_results(self, label, expected):
        """Wait for exact values, then retain the complete expected and actual lists."""
        root = self.page.locator(self.GENE_LOCATORS['table'])
        cells = root.locator(self.GENE_LOCATORS['cells'])
        try:
            expect(cells).to_have_text(expected, timeout=10000)
        finally:
            actual = cells.all_text_contents()
            self._compare_content_field(label, 'Matching genes and order', expected, actual)
            self._content_observed[label] = actual

    def verify_mci_gene_search(self, query):
        """Derive exact expected substring matches independently from the UI."""
        def check():
            root = self.page.locator(self.GENE_LOCATORS['table'])
            root.locator(self.GENE_LOCATORS['input']).fill(query)
            expected = [g for g in self._expected_mci_genes if query.casefold() in g.casefold()]
            self._verify_mci_gene_results(f'Gene search: {query}', expected)
        self._run_content_collection(f'Gene search: {query}', check)

    def verify_mci_gene_search_clear(self):
        """Click the actual Clear control and verify the entire original list returns."""
        def check():
            root = self.page.locator(self.GENE_LOCATORS['table'])
            root.locator(self.GENE_LOCATORS['clear']).click()
            expect(root.locator(self.GENE_LOCATORS['input'])).to_have_value('')
            self._verify_mci_gene_results('Clear gene search', self._expected_mci_genes)
        self._run_content_collection('Clear gene search', check)

    # ---------------------------------------------------------------------------
    # Contact-form request, real browser download and PDF validation
    # ---------------------------------------------------------------------------

    def verify_rare_cancer_contact_download(self):
        """Verify the configured request, filename, file bytes and interactive PDF."""
        def check():
            source = parse_static_content(self._page_source_text)
            config = source['metadata']['RCI_DOWNLOAD_CONFIG']
            self.goto('pediatric-adolescent-and-young-adult-rare-cancer-study')
            with self.page.context.expect_event('response', predicate=lambda r: r.url == config['url'], timeout=20000) as fetched:
                with self.page.expect_download(timeout=20000) as downloaded:
                    self.page.get_by_role('button', name='Download contact form PDF', exact=True).click()
            response, download = fetched.value, downloaded.value
            self._compare_content_field('Contact form', 'Source response succeeds', True, response.ok)
            self._compare_content_field('Contact form', 'Suggested filename', config['filename'], download.suggested_filename)
            assert download.failure() is None, f'Download failed: {download.failure()}'
            folder = self.output_dir / 'downloads' / 'rare_cancer_contact_form'
            folder.mkdir(parents=True, exist_ok=True)
            target = folder / Path(config['filename']).name
            download.save_as(target)
            content = target.read_bytes()
            self._compare_content_field('Contact form', 'Downloaded bytes match requested source',
                sha256(response.body()).hexdigest(), sha256(content).hexdigest())
            document = inspect_downloaded_pdf(content)
            self._compare_content_field('Contact form', 'PDF identifies the configured study', True,
                normalize_release_pdf_text(source['title']) in normalize_release_pdf_text(document['text']))
            self._compare_content_field('Contact form', 'PDF retains fillable fields', True, bool(document['fields']))
            self._content_observed['Contact form'] = {**document, 'path': str(target),
                'source_url': response.url, 'browser_download_url': download.url}
        self._run_content_collection('Rare Cancer contact form download', check)
