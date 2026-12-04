"""Shared page-content comparisons and evidence for CCDI Markdown test cases."""

import json
from pathlib import Path
import re
from urllib.parse import urljoin, urlsplit

from playwright.sync_api import Error as PlaywrightError, expect

from Commons import action_log, excel_writer
from Commons.settings import input_dir
from Commons.apps.ccdi.content_sources import load_content_snapshot, parse_static_content
from Commons.apps.ccdi.release_notes import normalize_release_text, release_text_differences


RESOURCE_ROUTES = {
    'MCI': 'MCI', 'Tools': 'tools', 'ParticipantIndex': 'ccdi-participant-index',
    'Federation': 'data-federation-resource', 'RareCancer': 'pediatric-adolescent-and-young-adult-rare-cancer-study',
    'DataUsagePolicies': 'data-usage-policies', 'PMTL': 'pmtl', 'JSON2TSV': 'MCI_JSON2TSV',
    'Events': 'ccdi-events-announcements',
}


# ---------------------------------------------------------------------------
# Visible content extraction, including text below the viewport
# ---------------------------------------------------------------------------

READ_CONTENT = r'''(root, excluded) => {
    const parts=[], links=[], images=[];
    const text = element => {
        const result=[];
        const visit=node=>{
            if(node.nodeType===Node.TEXT_NODE){result.push(node.nodeValue);return;}
            if(node.nodeType!==Node.ELEMENT_NODE)return;
            if(node.matches('script,style') || getComputedStyle(node).display==='none' ||
               getComputedStyle(node).visibility==='hidden' || (excluded && node.matches(excluded)))return;
            if(node.tagName==='OL'){
                let ordinal=Number(node.getAttribute('start')||1);
                for(const child of node.childNodes){
                    if(child.tagName==='LI'){ordinal=Number(child.getAttribute('value')||ordinal);result.push(ordinal+'.');ordinal++;}
                    visit(child);
                }
            }else for(const child of node.childNodes)visit(child);
        };
        visit(element);return result.join(' ');
    };
    const visible=e=>!e.closest('[hidden]') && e.getClientRects().length && getComputedStyle(e).visibility!=='hidden' &&
        !(excluded && e.closest(excluded));
    for(const a of root.querySelectorAll('a'))if(visible(a))links.push([text(a),a.getAttribute('href')||'']);
    for(const img of root.querySelectorAll('img'))if(visible(img))images.push({url:img.currentSrc||img.src,loaded:img.complete&&img.naturalWidth>0});
    return {body:text(root),links,images};
}'''


class StaticContentPages:
    """Reusable assertions; each Excel case retains independent source and evidence."""

    CONTENT_LOCATORS = {
        'root': '.contentList',
        'custom_components': '.MCIDiseaseTableContainer,.mci-enrollment-map-section,.MCITableContainer,.MCISearchTableContainer,.MCISearchTableMobileContainer,.contentList > div:has(.statsHeader),.contactFormDownloadButtonText',
    }

    # ---------------------------------------------------------------------------
    # Source loading and per-field comparison results
    # ---------------------------------------------------------------------------

    def load_page_content_source(self, filename):
        """Load the supplied local Markdown without downloading or rewriting it."""
        self._page_source_text, self._page_source_metadata = load_content_snapshot(Path(input_dir(self.NAME))/filename)
        self._content_checks, self._content_observed = [], {}
        if self._page_source_metadata['source_changed']:
            with action_log.pytest_table_output_live():
                print('[CCDI content] INFO: local source changed; comparing current input.', flush=True)

    def _compare_content_field(self, section, field, expected, actual, *, matches=None):
        """Retain complete values plus exact word/context differences for failures."""
        passed = expected == actual if matches is None else matches
        differences = release_text_differences(expected, actual) if not passed and isinstance(expected,str) and isinstance(actual,str) else []
        detail = ''
        if differences:
            first = differences[0]
            detail = (f"Expected words: {first['expected_words'] or '[none]'}\nActual words: {first['actual_words'] or '[none]'}\n"
                      f"Expected context: {first['expected_context']}\nActual context: {first['actual_context']}")
        elif not passed:
            detail = f'Expected: {expected!r}\nActual: {actual!r}'
        self._content_checks.append({'section':section,'field':field,'expected':expected,'actual':actual,
            'status':'PASSED' if passed else 'FAILED','detail':detail,'differences':differences})
        if not passed:
            self._fail(f'{section} / {field}\n{detail}')

    def _run_content_collection(self, section, operation):
        """Record a collection error and allow the testcase to write its evidence."""
        try:
            operation()
        except (PlaywrightError, AssertionError, ValueError, KeyError) as error:
            self._compare_content_field(section, 'Content collection', 'Complete source/UI comparison', str(error))
        with action_log.pytest_table_output_live():
            failures = sum(c['status']=='FAILED' for c in self._content_checks)
            print(f'[CCDI content] {section}: {len(self._content_checks)} checks; {failures} failed',flush=True)

    def _compare_content_links(self, section, expected, actual):
        """Compare link labels and full destinations, preserving their multiplicity."""
        def links(rows):
            return sorted((normalize_release_text(label),urljoin(self.page.url,href)) for label,href in rows)
        self._compare_content_field(section, 'Link labels and destinations', links(expected), links(actual))

    # ---------------------------------------------------------------------------
    # Static resource prose, headings, images and links
    # ---------------------------------------------------------------------------

    def verify_resource_page_content(self, page_name):
        """Compare the complete content area, excluding separately tested widgets."""
        def compare():
            source = parse_static_content(self._page_source_text)
            self._parsed_page_content = source
            self.goto(RESOURCE_ROUTES[page_name])
            root=self.page.locator(self.CONTENT_LOCATORS['root'])
            expect(root).not_to_have_text(re.compile(r'^\s*$'))
            image_urls=root.locator('img').evaluate_all("""images=>[...new Set(images.filter(image=>{
                for(let node=image;node;node=node.parentElement){
                    if(getComputedStyle(node).display==='none'||getComputedStyle(node).visibility==='hidden')return false;
                }return true;
            }).map(image=>image.src))]""")
            for image_url in image_urls:
                image=root.locator(f'img[src={json.dumps(image_url)}]').first
                try:
                    image.evaluate('(image)=>image.scrollIntoView({block:"center"})')
                    self.page.wait_for_function("""url=>[...document.images].some(image=>
                        image.src===url&&image.complete&&image.naturalWidth>0)""",arg=image_url,timeout=10000)
                except PlaywrightError:
                    # Retain a failed-image check without losing the rest of the page.
                    pass
            observed=root.evaluate(READ_CONTENT,self.CONTENT_LOCATORS['custom_components'])
            self._content_observed[page_name]=observed
            self._compare_content_field(page_name,'Complete text and section order',source['body'],normalize_release_text(observed['body']))
            self._compare_content_links(page_name,source['links'],observed['links'])
            self._compare_content_field(page_name,'Page route','/'+RESOURCE_ROUTES[page_name],urlsplit(self.page.url).path)
            self._content_observed['source_configuration']=source['metadata']
            if source['metadata'].get('RCI_DOWNLOAD_CONFIG'):
                self._compare_content_field(page_name,'Contact form download control present',True,
                    self.page.get_by_role('button',name='Download contact form PDF',exact=True).is_visible())
            assets=self.page.locator('body').evaluate('''body=>[...new Set([
                ...[...body.querySelectorAll('img')].filter(e=>e.getClientRects().length).map(e=>e.currentSrc||e.src),
                ...[...body.querySelectorAll('*')]
                .flatMap(e=>[...getComputedStyle(e).backgroundImage.matchAll(/url\\(["']?(.*?)["']?\\)/g)].map(m=>m[1]))])]''')
            for image in source['images']:
                self._compare_content_field(page_name,f'Image configured: {image.rsplit("/",1)[-1]}',True,urljoin(self.page.url,image) in assets)
            for image in observed['images']:
                self._compare_content_field(page_name,f'Image loaded: {image["url"].rsplit("/",1)[-1]}',True,image['loaded'])
        self._run_content_collection(page_name,compare)

    # ---------------------------------------------------------------------------
    # Independent comparison workbooks and complete JSON evidence
    # ---------------------------------------------------------------------------

    def write_page_content_results(self, testcase_name):
        """Write all checks even when the final testcase assertion will fail."""
        stem='Output_'+Path(testcase_name).stem
        display=lambda value:value if isinstance(value,str) else json.dumps(value,ensure_ascii=False)
        excel_writer.write_sheet(self.output_dir/f'{stem}.xlsx','Comparison',
            ['Section','Field','Expected','Actual','Status','Detail'],
            [[c['section'],c['field'],display(c['expected']),display(c['actual']),c['status'],c['detail']] for c in self._content_checks])
        (self.output_dir/f'{stem}.json').write_text(json.dumps({'source':self._page_source_metadata,
            'checks':self._content_checks,'observed':self._content_observed},ensure_ascii=False,indent=2))
