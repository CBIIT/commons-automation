"""C3DC Release Notes navigation, Markdown archive and PDF checks."""

from collections import defaultdict
from datetime import datetime
import re
from urllib.parse import urljoin, urlsplit

from markdown_it import MarkdownIt
from playwright.sync_api import expect

from Commons.apps.ccdi.release_notes import RenderedNewsContent, normalize_release_text, release_text_differences
from Commons.settings import input_dir


def parse_release_notes(markdown):
    """Read release titles, dates, metadata and article bodies from the fixture."""
    renderer = MarkdownIt('commonmark').enable('table')
    lines = markdown.splitlines()
    starts = [token.map[0] for token in renderer.parse(markdown)
              if token.type == 'heading_open' and token.tag == 'h1' and token.level == 0]
    assert starts and not any(line.strip() for line in lines[:starts[0]]), 'Expected an H1 release heading'
    records = []
    for start, end in zip(starts, starts[1:] + [len(lines)]):
        section = lines[start:end]
        title = section[0].removeprefix('# ').strip()
        header = next(line for line in section[1:] if line.strip())
        date_match = re.fullmatch(r'###\s+(.+?)\s*\|\s*Release Notes\s*', header)
        assert date_match, f'{title}: expected a Release Notes date heading'
        date = date_match[1]
        published = datetime.strptime(date, '%B %d, %Y' if ',' in date else '%B %Y')
        tables = [i for i, line in enumerate(section)
                  if re.fullmatch(r'\s*\|\s*Property\s*\|\s*Value\s*\|\s*', line)]
        assert len(tables) == 1, f'{title}: expected one Property/Value metadata table'
        table = tables[0]
        properties = {}
        for line in section[table + 2:]:
            if line.strip():
                match = re.fullmatch(r'\s*\|\s*(\w+)\s*\|\s*(.*?)\s*\|\s*', line)
                assert match and match[1] not in properties, f'{title}: invalid metadata row {line!r}'
                properties[match[1]] = match[2]
        release_id, release_type = properties.get('id', ''), properties.get('releaseType', '')
        assert re.fullmatch(r'[\w-]+', release_id), f'{title}: missing or invalid release ID'
        assert release_type in ('app & data', 'app only', 'data only'), f'{title}: invalid release type {release_type!r}'
        body = RenderedNewsContent(renderer.render('\n'.join(section[section.index(header) + 1:table])))
        assert body.text, f'{title}: expected article content'
        records.append({'id': release_id, 'title': title, 'date': date, 'published': published,
                        'version': properties.get('version', ''), 'type': release_type, 'body': body})
    assert len({record['id'] for record in records}) == len(records), 'Duplicate release IDs in Markdown'
    return sorted(records, key=lambda record: record['published'], reverse=True)


def _check(app, label, expected, actual, *, article_text=False):
    if expected == actual:
        app.results.append({'check': label, 'status': 'PASSED'})
        return
    if article_text:
        differences = release_text_differences(expected, actual)
        if differences:
            first = differences[0]
            expected, actual = first['expected_context'], first['actual_context']
    app._fail(f'{label}: expected {expected!r}, found {actual!r}')


def verify_release_notes_navigation(app):
    """Follow the About menu and verify the destination and default article."""
    app.click('Static/UserGuidePage/AboutMenu')
    link = app.ui.visible(app.repo.xpath('Static/ReleaseNotesPage/ReleaseNotesLink'))
    page = app.page
    destination = re.compile(re.escape(urljoin(page.url, '/release-notes')) + r'/?$')
    if link.get_attribute('target') == '_blank':
        with page.expect_popup(timeout=app.ui.timeout_ms) as opened:
            link.click()
        page = opened.value
    else:
        link.click()
    try:
        expect(page).to_have_url(destination, timeout=app.ui.timeout_ms)
        expect(page.get_by_text('Release Notes', exact=True).and_(page.locator('.titleText'))).to_be_visible()
        expect(page.locator('.cardTitleContainer')).to_be_visible(timeout=app.ui.timeout_ms)
        app.results.append({'check': 'About > Release Notes navigation', 'status': 'PASSED',
                            'detail': 'Opened in ' + ('a new tab' if page != app.page else 'the current tab')})
    finally:
        if page != app.page:
            page.close()


def verify_release_notes_archive(app, filename):
    """Expand the archive and compare every release with the local Markdown."""
    source = input_dir(app.NAME) / filename
    records = parse_release_notes(source.read_text(encoding='utf-8-sig'))
    groups = defaultdict(list)
    for record in records:
        groups[str(record['published'].year)].append(record)

    app.goto('release-notes')
    page = app.page
    title = page.locator('.cardTitleContainer')
    expect(title).to_be_visible(timeout=app.ui.timeout_ms)
    _check(app, 'Default release', records[0]['title'], normalize_release_text(title.inner_text()))

    years = page.locator('#release-version-history .dateSubListContainer')
    expect(years.first).to_be_visible(timeout=app.ui.timeout_ms)
    _check(app, 'Archive year order', list(groups), years.locator('.yearTitle span').all_inner_texts())
    for year, expected in groups.items():
        group = years.filter(has=page.get_by_text(year, exact=True))
        if group.count() != 1:
            app._fail(f'Archive year {year}: expected one group, found {group.count()}')
            continue
        toggle = group.locator('.yearTitle')
        if toggle.get_by_alt_text('Expand year').count():
            toggle.click()
        expect(toggle.get_by_alt_text('Collapse year')).to_be_visible()
        rows = group.locator('.dateListItem')
        sidebar = [(row.locator('.dateListReleaseType').text_content(),
                    row.locator('.dateListVersionNumber').text_content(),
                    row.locator('.dateListItemText').text_content()) for row in rows.all()]
        expected_sidebar = [(record['type'], record['version'], record['published'].strftime('%b %y').upper())
                            for record in expected]
        _check(app, f'{year} release types, versions and dates in sidebar order', expected_sidebar, sidebar)
        for row, record in zip(rows.all(), expected):
            row.locator('.dateListItemContainer').click()
            expect(row).to_have_attribute('aria-current', 'true')
            prefix = record['title']
            _check(app, f'{prefix} title', prefix, normalize_release_text(title.inner_text()))
            card = title.locator('xpath=ancestor::*[starts-with(@id, "post")][1]')
            _check(app, f'{prefix} article ID', f"post{record['id']}", card.get_attribute('id'))
            _check(app, f'{prefix} date', record['date'],
                   normalize_release_text(page.locator('.cardDateContainer').text_content()))
            body = card.locator('[id$="_desc"]')
            actual = RenderedNewsContent(body.inner_html())
            _compare_article(app, prefix, record['body'], actual)

        toggle.click()
        expect(toggle.get_by_alt_text('Expand year')).to_be_visible()
        expect(rows.first).to_be_hidden()


def _compare_article(app, prefix, expected, actual):
    _check(app, f'{prefix} article text', expected.text, actual.text, article_text=True)
    _check(app, f'{prefix} section headings', expected.headings, actual.headings)
    _check(app, f'{prefix} link labels and URLs', expected.links, actual.links)
    _check(app, f'{prefix} image URLs', expected.images, actual.images)


def verify_release_notes_archive_pdf(app):
    """Open View PDF from the Markdown page and verify the requested document."""
    app.goto('release-notes')
    page = app.page
    link = page.locator('.cardHeaderContainer .spanText').filter(has_text='VIEW PDF')
    expect(link).to_be_visible(timeout=app.ui.timeout_ms)
    with page.context.expect_event(
        'request', predicate=lambda request: urlsplit(request.url).path.lower().endswith('.pdf'),
        timeout=app.ui.timeout_ms,
    ) as requested:
        link.click()
    response = page.request.get(requested.value.url)
    expect(response).to_be_ok()
    content = response.body()
    assert 'application/pdf' in response.headers.get('content-type', '').lower(), 'View PDF did not return PDF content'
    assert content.startswith(b'%PDF-') and len(content) > 5, 'View PDF returned an empty or invalid PDF'
    app.results.append({'check': 'Release Notes View PDF', 'status': 'PASSED',
                        'detail': f'PDF response verified ({len(content)} bytes)'})
