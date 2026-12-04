"""Parse reviewed CCDI Markdown inputs independently of the browser."""

from hashlib import sha256
import json
from pathlib import Path
import re

from markdown_it import MarkdownIt
import yaml

from Commons.apps.ccdi.release_notes import RenderedNewsContent, normalize_release_text


# ---------------------------------------------------------------------------
# Source files, provenance and Markdown metadata
# ---------------------------------------------------------------------------

def load_content_snapshot(path):
    """Read a local snapshot and retain both hashes without updating its baseline."""
    path = Path(path)
    content = path.read_bytes()
    metadata = json.loads(path.with_suffix('.source.json').read_text())
    digest = sha256(content).hexdigest()
    return content.decode('utf-8-sig'), {**metadata, 'path': str(path), 'sha256': digest,
        'recorded_sha256': metadata['sha256'], 'source_changed': digest != metadata['sha256']}


def split_content_front_matter(markdown):
    """Separate YAML configuration and visible body; ignore commented-out content."""
    markdown = re.sub(r'<!--.*?-->', '', markdown, flags=re.S)
    match = re.match(r'\A---\s*\n(.*?)\n---\s*\n', markdown, flags=re.S)
    if not match:
        return {}, markdown
    return yaml.safe_load(match[1]) or {}, markdown[match.end():]


def remove_content_metadata_tables(markdown):
    """Remove Property/Value tables while preserving actual data tables."""
    return re.sub(r'^\|\s*Property\s*\|\s*Value\s*\|\s*\n(?:^\|[^\n]*(?:\n|$))+',
                  '', markdown, flags=re.M)


# ---------------------------------------------------------------------------
# Static resource pages and their custom components
# ---------------------------------------------------------------------------

def parse_static_content(markdown):
    """Build complete expected prose, links, images and typed component inputs."""
    metadata, body = split_content_front_matter(markdown)
    body = remove_content_metadata_tables(body)
    renderer = MarkdownIt('commonmark', {'html': False, 'linkify': True}).enable('table').enable('linkify')
    renderer.linkify.set({'fuzzy_link':False,'fuzzy_email':False})
    components = {}
    lines = body.splitlines()
    for token in reversed(renderer.parse(body)):
        if token.type != 'fence':
            continue
        try:
            component = yaml.safe_load(token.content)
        except yaml.YAMLError as error:
            raise ValueError(f'Invalid {token.info} component: {error}') from error
        if token.info in components:
            raise ValueError(f'Duplicate custom component: {token.info}')
        if token.info not in ('responsive-img', 'mci-disease-table', 'mci-map', 'mci-table', 'mci-search-table'):
            raise ValueError(f'Unsupported content component: {token.info}')
        if not isinstance(component, dict):
            raise ValueError(f'Invalid component: {token.info}')
        components[token.info] = component
        replacement = []
        if token.info == 'mci-table' and component.get('footer'):
            replacement = [component['footer']]
        if token.info == 'responsive-img':
            replacement = [f"![{component.get('alt', '')}]({component['wide']})", component.get('Caption', '')]
        lines[token.map[0]:token.map[1]] = replacement
    rendered = RenderedNewsContent(renderer.render('\n'.join(lines)))
    if not rendered.text:
        raise ValueError('Static content source has no visible text')
    images = list(rendered.images)
    for key, value in metadata.items():
        if isinstance(value, str) and re.search(r'\.(png|svg|jpe?g)(?:\?|$)', value, re.I) and 'mobile' not in key.lower() and 'icon' not in key.lower():
            images.append(value)
    return {'title': metadata.get('title', ''), 'body': rendered.text, 'links': rendered.links,
        'images': list(dict.fromkeys(images)), 'components': components, 'metadata': metadata}


# ---------------------------------------------------------------------------
# FAQ questions, answers and source-defined category membership
# ---------------------------------------------------------------------------

def parse_faq_content(markdown):
    """Read each FAQ's exact question, answer, links and category."""
    metadata, body = split_content_front_matter(markdown)
    renderer = MarkdownIt('commonmark', {'html': False, 'linkify': True}).enable('table').enable('linkify')
    renderer.linkify.set({'fuzzy_link':False,'fuzzy_email':False})
    lines = body.splitlines()
    starts = [t.map[0] for t in renderer.parse(body) if t.type == 'heading_open' and t.tag == 'h1']
    records, seen = [], set()
    categories = {r['id']: r['name'] for r in metadata['categories']}
    for start, end in zip(starts, starts[1:] + [len(lines)]):
        section = '\n'.join(lines[start:end])
        properties = dict(re.findall(r'^\|\s*(id|category)\s*\|\s*([^|]+?)\s*\|', section, re.M))
        identity = properties.get('id', '')
        if not identity or identity in seen or properties.get('category') not in categories:
            raise ValueError(f'Invalid or duplicate FAQ identity/category: {properties}')
        seen.add(identity)
        question = RenderedNewsContent(renderer.renderInline(lines[start][2:])).text
        answer = remove_content_metadata_tables('\n'.join(lines[start+1:end]))
        parsed = RenderedNewsContent(renderer.render(answer))
        if not parsed.text:
            raise ValueError(f'{question}: empty FAQ answer')
        records.append({'id': identity, 'question': question, 'category': properties['category'],
            'body': parsed.text, 'links': parsed.links})
    if not records:
        raise ValueError('FAQ source has no questions')
    return {'categories': categories, 'records': records}


# ---------------------------------------------------------------------------
# Publication cards and bibliographic metadata
# ---------------------------------------------------------------------------

def parse_publication_content(markdown):
    """Read publication records from Markdown instead of a release-tracking workbook."""
    _, body = split_content_front_matter(markdown)
    renderer = MarkdownIt('commonmark', {'html': False, 'linkify': True}).enable('table').enable('linkify')
    renderer.linkify.set({'fuzzy_link':False,'fuzzy_email':False})
    lines = body.splitlines()
    starts = [t.map[0] for t in renderer.parse(body) if t.type == 'heading_open' and t.tag == 'h1']
    records, seen = [], set()
    for start, end in zip(starts, starts[1:] + [len(lines)]):
        section = lines[start:end]
        table = next((i for i, line in enumerate(section) if re.fullmatch(r'\|\s*Property\s*\|\s*Value\s*\|\s*', line)), None)
        if table is None:
            raise ValueError(f'{section[0]}: missing publication metadata')
        properties = dict(re.findall(r'^\|\s*(\w+)\s*\|\s*([^|]*?)\s*\|', '\n'.join(section[table+2:]), re.M))
        identity = properties.get('id', '')
        if not identity or identity in seen or properties.get('summary') not in ('Primary', 'Secondary', 'Abstracts'):
            raise ValueError(f'Invalid publication identity/category: {properties}')
        seen.add(identity)
        date_line = next(i for i, line in enumerate(section[:table]) if line.startswith('### '))
        parts = [normalize_release_text(p) for p in section[date_line][4:].split('|')]
        tags_line = next((i for i, line in enumerate(section[:table]) if line.startswith('Tags:')), table)
        tag_groups = re.findall(r'\*\*([^*]+)\*\*', section[tags_line]) if tags_line < table else []
        tags = [tag.strip() for group in tag_groups for tag in group.split(',') if tag.strip()]
        records.append({'id': identity, 'title': RenderedNewsContent(renderer.renderInline(section[0][2:])).text,
            'date': parts[0], 'venue': parts[1] if len(parts)>1 else '', 'pmid': parts[2] if len(parts)>2 else '',
            'category': properties['summary'], 'url': properties['link'], 'tags': tags,
            'body': normalize_release_text(''.join(RenderedNewsContent(renderer.render('\n'.join(section[date_line+1:tags_line]))).parts))})
    if not records:
        raise ValueError('Publication source has no records')
    return records


# ---------------------------------------------------------------------------
# Source-defined resource navigation and About search expectations
# ---------------------------------------------------------------------------

def resource_navigation_titles(markdown):
    """Read configured navigation titles, or the page's top-level section headings."""
    metadata, body = split_content_front_matter(markdown)
    renderer = MarkdownIt('commonmark', {'html': False}).enable('table')
    tokens = renderer.parse(body)
    headings = [(int(token.tag[1]), RenderedNewsContent(renderer.renderInline(tokens[index+1].content)).text)
                for index, token in enumerate(tokens) if token.type == 'heading_open']
    if not headings:
        raise ValueError('Resource source has no section headings')
    configured = metadata.get('navTitles')
    if configured is not None and (not isinstance(configured, list) or not all(isinstance(t, str) for t in configured)):
        raise ValueError('navTitles must be a list of section names')
    titles = [normalize_release_text(t) for t in configured] if configured is not None else [
        title for level, title in headings if level == min(level for level, _ in headings)]
    if not titles or len(set(titles)) != len(titles):
        raise ValueError('Resource navigation has empty or duplicate section names')
    missing = set(titles) - {title for _, title in headings}
    if missing:
        raise ValueError(f'Navigation titles have no source heading: {sorted(missing)}')
    return titles


def parse_about_search_corpus(markdown):
    """Read the reviewed About search corpus without deriving expectations from hits."""
    metadata, _ = split_content_front_matter(markdown)
    records, seen = [], set()
    pages = metadata.get('pages', [])
    if not isinstance(pages, list):
        raise ValueError('Search pages must be a list')
    for page in pages:
        if not isinstance(page, dict):
            raise ValueError('Each search page must have a path, title and paragraphs')
        path = page.get('page', '')
        title = page.get('title', '')
        paragraphs = page.get('content', [])
        if not path.startswith('/') or path.startswith('//') or path in seen or not title:
            raise ValueError(f'Invalid or duplicate search page: {path!r}')
        if not isinstance(paragraphs, list) or not paragraphs or any(not isinstance(row, dict) or not isinstance(row.get('paragraph'), str) for row in paragraphs):
            raise ValueError(f'{path}: missing searchable paragraphs')
        seen.add(path)
        records.append({'path': path, 'title': normalize_release_text(title),
            'paragraphs': [normalize_release_text(row['paragraph']) for row in paragraphs]})
    if not records:
        raise ValueError('Search corpus has no pages')
    return records


def expected_about_search_paths(corpus, query):
    """Find literal source matches required in results; make no fuzzy-ranking claim."""
    query = normalize_release_text(query).casefold()
    if not query:
        raise ValueError('Search query must not be empty')
    return {page['path'] for page in corpus if any(query in text.casefold()
        for text in [page['title'], *page['paragraphs']])}


def about_search_snippet_fragments(record, snippet):
    """Separate displayed excerpt fragments and identify text absent from its source."""
    corpus = normalize_release_text(' '.join([record['title'], *record['paragraphs']]))
    fragments = [normalize_release_text(part) for part in re.split(r'\.{2,}|…', snippet) if part.strip()]
    return fragments, [fragment for fragment in fragments if fragment not in corpus]
