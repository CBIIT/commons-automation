"""Publication content assertions using the QA Markdown rather than a release tracker."""

from collections import Counter
import json
from urllib.parse import urldefrag

from playwright.sync_api import Error as PlaywrightError, expect

from Commons.apps.ccdi.content_sources import parse_publication_content
from Commons.apps.ccdi.publications import (
    normalize_publication_text, publication_summaries_match, publication_urls_match,
)


# ---------------------------------------------------------------------------
# Read More clicks and browser navigation requests
# ---------------------------------------------------------------------------

def click_publication_link(page, link, expected_url, evidence, timeout=10000):
    """Verify the real new-tab handoff without depending on publisher page bodies."""
    original_url = page.url
    original_pages = set(page.context.pages)
    evidence.update(expected_url=expected_url, href=link.get_attribute('href'),
                    target=link.get_attribute('target'), original_url=original_url)
    assert publication_urls_match(evidence['href'] or '', expected_url), (
        f"Read More URL is {evidence['href']!r}; expected {expected_url!r}")
    assert evidence['target'] == '_blank', 'Read More must open a new tab'
    # Fragments remain in the configured href but are never sent over HTTP.
    evidence['expected_request_url'] = urldefrag(expected_url)[0]
    try:
        with page.context.expect_event('request', predicate=lambda request: (
            request.is_navigation_request() and publication_urls_match(
                request.url, evidence['expected_request_url'])
        ), timeout=timeout) as navigation:
            link.click(timeout=timeout, no_wait_after=True)
        request = navigation.value
        evidence['requested_url'] = request.url
        try:
            assert request.frame.page != page, 'Read More requested navigation inside the Hub tab'
            evidence['request_context'] = 'Separate page'
        except PlaywrightError as error:
            # Initial popup requests can precede Playwright's frame/page creation.
            assert 'before the frame is created' in str(error), str(error)
            evidence['request_context'] = 'Initial navigation before popup frame creation'
        evidence['hub_url_after_click'] = page.url
        assert page.url == original_url, f'Read More replaced the Hub tab: {page.url}'
        expect(link).to_be_visible(timeout=timeout)
        evidence['status'] = 'PASSED'
    except (PlaywrightError, AssertionError) as error:
        evidence.update(status='FAILED', detail=str(error))
        raise
    finally:
        popups = [popup for popup in page.context.pages if popup not in original_pages]
        evidence['popup_urls_at_cleanup'] = [popup.url for popup in popups]
        for popup in popups:
            if not popup.is_closed():
                popup.close()


class PublicationContentPages:

    # ---------------------------------------------------------------------------
    # Publication link navigation across all results pages
    # ---------------------------------------------------------------------------

    def verify_publication_link_navigation(self):
        """Click every source-matched card and retain per-publication URL evidence."""
        def verify():
            source = parse_publication_content(self._page_source_text)
            key = lambda record: (normalize_publication_text(record['title']),
                                  normalize_publication_text(record['date']))
            expected = {key(record): record for record in source}
            assert source and len(expected) == len(source), 'Source publication identities must be unique'
            self.goto('publications')
            self.select_publication_category('All')
            evidence = self._content_observed['Publication link navigation'] = []

            def check_record(record):
                observed = dict(id=record['id'], title=record['title'], date=record['date'], status='FAILED')
                evidence.append(observed)

                def click_and_compare():
                    assert key(record) in expected, 'Publication title/date is absent from reviewed source'
                    link = self.page.locator(
                        f'.publicationsItem[id={json.dumps(record["id"])}] a.readMoreButtonContainer')
                    click_publication_link(self.page, link, expected[key(record)]['url'], observed)
                    self._compare_content_field(
                        f'{record["title"]} ({record["date"]})', 'Read More navigation request',
                        observed['expected_request_url'], observed['requested_url'],
                        matches=publication_urls_match(observed['requested_url'], observed['expected_request_url']))

                self._run_content_collection(f'{record["title"]} ({record["date"]})', click_and_compare)

            records = self._collect_publications_across_pages(on_record=check_record)
            self._compare_content_field('Publication links', 'Complete publication membership',
                                        sorted(expected), sorted(key(record) for record in records))
        self._run_content_collection('Publication link navigation', verify)

    # ---------------------------------------------------------------------------
    # Published card metadata, displayed excerpts and category membership
    # ---------------------------------------------------------------------------

    def verify_publications_markdown_content(self):
        """Compare all published cards and their category assignment with the source."""
        def compare():
            source=parse_publication_content(self._page_source_text)
            self.goto('publications')
            self.select_publication_category('All')
            records=self._collect_publications_across_pages()
            self._content_observed['Publications']=records
            key=lambda r:(normalize_publication_text(r['title']),normalize_publication_text(r['date']))
            self._compare_content_field('Publications','Article membership',sorted(key(r) for r in source),sorted(key(r) for r in records))
            counts=Counter(key(r) for r in records)
            actual={key(r):r for r in records}
            for expected in source:
                title=key(expected)
                if counts[title]!=1:
                    self._compare_content_field(expected['title'],'Unique matching article',1,counts[title])
                    continue
                observed=actual[title]
                for field in ('date','pmid','url'):
                    self._compare_content_field(expected['title'],field,normalize_publication_text(expected[field]),normalize_publication_text(observed[field]))
                self._compare_content_field(expected['title'],'Venue or publication type',normalize_publication_text(expected['venue']),normalize_publication_text(observed['venue'] or observed['type']))
                self._compare_content_field(expected['title'],'Tags',sorted(map(normalize_publication_text,expected['tags'])),observed['tags'])
                self._compare_content_field(expected['title'],'Displayed abstract excerpt',expected['body'],observed['summary'],
                    matches=publication_summaries_match(observed['summary'],expected['body']))
            for category in ('Primary','Secondary','Abstracts'):
                self.select_publication_category(category)
                observed=self._collect_publications_across_pages()
                self._content_observed[category]=observed
                self._compare_content_field(category,'Publication membership',sorted(key(r) for r in source if r['category']==category),sorted(key(r) for r in observed))
        self._run_content_collection('Publications',compare)
