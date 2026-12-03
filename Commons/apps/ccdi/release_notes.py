"""Compare CCDI News release cards with an approved local Markdown snapshot."""
from collections import Counter
from datetime import datetime
from difflib import SequenceMatcher
from hashlib import sha256
from html import unescape
from html.parser import HTMLParser
import json
import math
from pathlib import Path
import re
from urllib.parse import urljoin

from markdown_it import MarkdownIt
from playwright.sync_api import Error as PlaywrightError, expect

from Commons import action_log, excel_writer
from Commons.settings import input_dir


# ---------------------------------------------------------------------------
# Markdown content and metadata
# ---------------------------------------------------------------------------

def normalize_release_text(value):
    """Normalize whitespace and typographic quotes while preserving words and numbers."""
    text = unescape(str(value or "")).translate(str.maketrans({
        "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
        "\u200b": "", "\ufeff": "",
    }))
    return re.sub(r"\s+", " ", text).strip()


class RenderedNewsContent(HTMLParser):
    """Extract text, headings, links and images without executing source HTML."""

    def __init__(self, markup):
        super().__init__(convert_charrefs=True)
        self.parts, self.headings, self.links, self.images = [], [], [], []
        self._heading, self._link = None, None
        self._lists = []
        self.feed(markup)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if re.fullmatch(r"h[1-6]", tag):
            self._heading = []
        elif tag == "a":
            self._link = (attrs.get("href", ""), [])
        elif tag == "img":
            self.images.append(attrs.get("src", ""))
        elif tag in ("ol", "ul"):
            self._lists.append(int(attrs.get("start", "1")) if tag == "ol" else None)
        elif tag == "li" and self._lists and self._lists[-1] is not None:
            ordinal = int(attrs.get("value", self._lists[-1]))
            self.parts.append(f"{ordinal}.")
            self._lists[-1] = ordinal + 1

    def handle_data(self, data):
        self.parts.append(data)
        if self._heading is not None:
            self._heading.append(data)
        if self._link is not None:
            self._link[1].append(data)

    def handle_endtag(self, tag):
        if re.fullmatch(r"h[1-6]", tag) and self._heading is not None:
            self.headings.append(normalize_release_text(" ".join(self._heading)))
            self._heading = None
        elif tag == "a" and self._link is not None:
            href, parts = self._link
            self.links.append([normalize_release_text(" ".join(parts)), href])
            self._link = None
        elif tag in ("ol", "ul") and self._lists:
            self._lists.pop()

    @property
    def text(self):
        return normalize_release_text(" ".join(self.parts))


def parse_release_notes(markdown):
    """Read all H1 release sections; IDs are opaque and dates are explicit."""
    renderer = MarkdownIt("commonmark", {"html": True}).enable("table")
    lines = markdown.splitlines()
    starts = [t.map[0] for t in renderer.parse(markdown)
              if t.type == "heading_open" and t.tag == "h1" and t.level == 0]
    if not starts or any(line.strip() for line in lines[:starts[0]]):
        raise ValueError("Release source must start with an H1 release heading")
    records, ids, versions = [], set(), set()
    for start, end in zip(starts, starts[1:] + [len(lines)]):
        section = lines[start:end]
        title = RenderedNewsContent(renderer.renderInline(section[0][2:])).text
        tables = [i for i, line in enumerate(section)
                  if re.fullmatch(r"\s*\|\s*Property\s*\|\s*Value\s*\|\s*", line)]
        if len(tables) != 1:
            raise ValueError(f"{title}: expected one Property/Value metadata table")
        table = tables[0]
        properties = {}
        for line in section[table + 2:]:
            if not line.strip():
                continue
            match = re.fullmatch(r"\s*\|\s*(\w+)\s*\|\s*(.*?)\s*\|\s*", line)
            if not match:
                raise ValueError(f"{title}: malformed metadata row: {line}")
            key, value = match.groups()
            if key in properties:
                raise ValueError(f"{title}: duplicate metadata key {key}")
            properties[key] = value.strip()
        release_id, version = properties.get("id", ""), properties.get("version", "")
        if not re.fullmatch(r"[A-Za-z0-9_-]+", release_id) or not re.fullmatch(r"v\d+\.\d+\.\d+", version):
            raise ValueError(f"{title}: missing or invalid id/version metadata")
        if release_id in ids or version in versions:
            raise ValueError(f"{title}: duplicate release ID or version ({release_id}, {version})")
        ids.add(release_id)
        versions.add(version)
        date_lines = [(i, re.fullmatch(r"###\s+(.+?)\s*\|\s*(.+?)\s*", line))
                      for i, line in enumerate(section[1:table], 1)]
        date_lines = [(i, match) for i, match in date_lines if match]
        if len(date_lines) != 1 or date_lines[0][1][2] != "Release Notes":
            raise ValueError(f"{title}: expected one date/category heading for Release Notes")
        date_line, match = date_lines[0]
        published = datetime.strptime(match[1].strip(), "%B %d, %Y").date().isoformat()
        body = RenderedNewsContent(renderer.render("\n".join(section[date_line + 1:table])))
        if not body.text or len(body.images) != 1 or not body.images[0]:
            raise ValueError(f"{title}: expected article content and one release image")
        records.append({"id": release_id, "version": version, "title": title,
                        "date": published, "category": "Release Notes", "body": body.text,
                        "headings": body.headings, "links": body.links, "image": body.images[0]})
    return records


def load_release_notes_source(path):
    """Load the current local input and record its provenance without updating it."""
    path = Path(path)
    content = path.read_bytes()
    metadata = json.loads(path.with_suffix(".source.json").read_text())
    digest = sha256(content).hexdigest()
    return {"path": str(path), "sha256": digest, "source_url": metadata["source_url"],
            "recorded_sha256": metadata.get("sha256"), "source_changed": metadata.get("sha256") != digest,
            "records": parse_release_notes(content.decode("utf-8-sig"))}


# ---------------------------------------------------------------------------
# Field comparisons and actionable evidence
# ---------------------------------------------------------------------------

def release_text_differences(expected, actual):
    """Explain exact-text mismatches using whole words and surrounding context."""
    want, got = expected.split(), actual.split()

    def context(words, start, end):
        left, right = max(0, start - 8), min(len(words), end + 8)
        return ("..." if left else "") + " ".join(words[left:right]) + ("..." if right < len(words) else "")

    differences = []
    for kind, a, b, c, d in SequenceMatcher(None, want, got, autojunk=False).get_opcodes():
        if kind != "equal":
            differences.append({"change": kind, "expected_words": " ".join(want[a:b]),
                "actual_words": " ".join(got[c:d]), "expected_word_position": a + 1,
                "actual_word_position": c + 1, "expected_context": context(want, a, b),
                "actual_context": context(got, c, d)})
    return differences


def release_failure_message(check):
    labels = {"body": "Article content", "date": "Publication date", "image": "Image URL"}
    detail = check["detail"] or f"Expected from Markdown: {check['expected']!r}\nActual from UI: {check['actual']!r}"
    title = check.get("title") or check["id"]
    version = f" ({check['version']})" if check.get("version") else ""
    return (f"Release: {title}{version}\nRelease ID: {check['id']}\n"
            f"Field: {labels.get(check['field'], check['field'])}\n{detail}")


def compare_release_notes(expected, observed, base_url, *, group_label="All releases"):
    """Keep missing, unexpected and duplicate IDs visible; compare full content."""
    checks = []
    source_by_id = {r["id"]: r for r in expected}

    def add(release_id, field, want, got):
        passed = want == got
        detail = ""
        differences = []
        if not passed and isinstance(want, str) and isinstance(got, str):
            differences = release_text_differences(want, got)
            if differences:
                first = differences[0]
                detail = (f"Difference 1 of {len(differences)}\n"
                    f"Expected words: {first['expected_words'] or '[none]'}\n"
                    f"Actual words: {first['actual_words'] or '[none]'}\n"
                    f"Expected from Markdown: {first['expected_context']}\n"
                    f"Actual from UI: {first['actual_context']}")
        source = source_by_id.get(release_id, {})
        checks.append({"id": release_id, "title": source.get("title", ""), "version": source.get("version", ""),
                       "field": field, "expected": want, "actual": got,
                       "status": "PASSED" if passed else "FAILED", "detail": detail, "differences": differences})

    counts = Counter(r["id"] for r in observed)
    add(group_label, "ID membership", sorted(r["id"] for r in expected), sorted(counts))
    if checks[-1]["status"] == "FAILED":
        missing = [{"id": r["id"], "title": r["title"]} for r in expected if r["id"] not in counts]
        unexpected = [{"id": r["id"], "title": r["title"]} for r in observed if r["id"] not in source_by_id]
        checks[-1]["detail"] = f"Missing from UI: {missing}\nUnexpected in UI: {unexpected}"
    add(group_label, "Duplicate IDs", {}, {key: count for key, count in counts.items() if count > 1})
    actual = {r["id"]: r for r in observed}
    for record in expected:
        got = actual.get(record["id"])
        if got is None:
            continue
        for field in ("title", "version", "date", "category", "body", "headings"):
            add(record["id"], field, record[field], got[field])
        links = lambda rows: [[normalize_release_text(label), urljoin(base_url, href)] for label, href in rows]
        add(record["id"], "links", links(record["links"]), links(got["links"]))
        add(record["id"], "image", urljoin(base_url, record["image"]), got["image"])
        add(record["id"], "image loaded", True, got["image_loaded"])
    return checks


# ---------------------------------------------------------------------------
# Rendered card extraction shared by News and Release Notes
# ---------------------------------------------------------------------------

def read_rendered_news_cards(page, selectors):
    """Read complete cards from one responsive layout, including clipped article text."""
    cards = page.locator(selectors["cards"])
    # Below-the-fold cards are included. Select one responsive layout only.
    page.wait_for_function("""selectors => [...document.querySelectorAll('.newsItem, .releaseNewsItem')]
        .every(card => [...card.querySelectorAll(selectors.image)]
            .every(img => img.complete))""", arg=selectors)
    rows = cards.evaluate_all("""(cards, s) => cards.map(card => {
        const visible = el => el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden';
        const root = [...card.querySelectorAll(s.layout)].find(visible);
        if (!root) throw new Error('Release card has no visible layout: ' + card.id);
        const text = el => {
            if (!el) return '';
            const parts = [];
            const visit = node => {
                if (node.nodeType === Node.TEXT_NODE) { parts.push(node.nodeValue); return; }
                if (node.tagName === 'OL') {
                    let ordinal = Number(node.getAttribute('start') || 1);
                    for (const child of node.childNodes) {
                        if (child.tagName === 'LI') {
                            ordinal = Number(child.getAttribute('value') || ordinal);
                            parts.push(ordinal + '.'); ordinal++;
                        }
                        visit(child);
                    }
                } else for (const child of node.childNodes) visit(child);
            };
            visit(el);
            return parts.join(' ');
        };
        const content = root.querySelector(s.body).cloneNode(true);
        content.querySelectorAll(s.inner_title).forEach(el => el.remove());
        const image = root.querySelector(s.image);
        return {id:card.classList.contains('releaseNewsItem') ? card.id.replace(/^post/, '') : card.id, title:text(root.querySelector(s.title)),
            version:text(card.querySelector(s.version)), date:text(root.querySelector(s.date)),
            category:text(root.querySelector(s.category_label)), body:text(content),
            headings:[...content.querySelectorAll('h1,h2,h3,h4,h5,h6')].map(text),
            links:[...content.querySelectorAll('a')].map(a => [text(a), a.getAttribute('href') || '']),
            image:image?.currentSrc || image?.src || '', image_loaded:!!image && image.complete && image.naturalWidth > 0};
    })""", selectors)
    for row in rows:
        for key in ("title", "version", "category", "body"):
            row[key] = normalize_release_text(row[key])
        row["date"] = datetime.strptime(normalize_release_text(row["date"]), "%B %d, %Y").date().isoformat()
        row["headings"] = [normalize_release_text(h) for h in row["headings"]]
    return rows


class ReleaseNotesPage:
    """News Release Notes page object; shared locators stay together in Python."""

    LOCATORS = {
        "category": ".tabListItem, .tabListItemActive",
        "category_menu": ".tabDropdownItem.first:visible",
        "category_option": "li.tabDropdownItem",
        "count": ".numResults b",
        "cards": ".releaseNewsItem:visible",
        "layout": ".UpperContainer",
        "title": ".newsItemTextContainer .newsItemTitle",
        "version": "[id$='_version']",
        "date": ".newsItemDate",
        "category_label": ".newsCategory",
        "body": ".releaseNewsItemContent",
        "inner_title": ".newsItemTitleInner",
        "image": "img.newsItemImgContainer",
        "pagination": 'nav[aria-label="pagination navigation"] button',
    }

    # ---------------------------------------------------------------------------
    # Source loading and category selection
    # ---------------------------------------------------------------------------

    def load_release_notes_source(self, filename="news/releaseNotesData.md"):
        """Load the local expected content and record any change to its source hash."""
        self._release_notes_source = load_release_notes_source(Path(input_dir(self.NAME)) / filename)
        self._release_notes_checks = []
        if self._release_notes_source["source_changed"]:
            with action_log.pytest_table_output_live():
                print("[Release Notes source] INFO: Markdown differs from the recorded snapshot; "
                      "comparing the current input with the UI. Both hashes are saved in the JSON evidence.", flush=True)

    def open_news_release_notes(self):
        """Open News, select Release Notes, and wait for the first results page."""
        self.goto("news")
        tab = self.page.locator(self.LOCATORS["category"]).filter(has_text=re.compile(r"^Release Notes$"))
        if tab.is_visible():
            tab.click()
            expect(tab).to_have_class(re.compile(r"\btabListItemActive\b"))
        else:
            self.page.locator(self.LOCATORS["category_menu"]).click()
            self.page.locator(self.LOCATORS["category_option"]).filter(has_text=re.compile(r"^Release Notes$")).click()
        expect(self.page.locator(self.LOCATORS["count"])).to_have_text(re.compile(r"^[\d,]+$"))
        current = self.page.locator(self.LOCATORS["pagination"] + '[aria-current="true"]')
        expect(current).to_have_text("1")

    # ---------------------------------------------------------------------------
    # Complete rendered card snapshots and pagination
    # ---------------------------------------------------------------------------

    def _read_release_notes_on_current_page(self):
        """Read every release card on the selected page using the shared News reader."""
        return read_rendered_news_cards(self.page, self.LOCATORS)

    def _collect_release_notes_across_pages(self):
        """Read all release pages and verify their sizes and stable result total."""
        total = int(self.page.locator(self.LOCATORS["count"]).inner_text().replace(",", ""))
        if total == 0:
            expect(self.page.locator(self.LOCATORS["cards"])).to_have_count(0)
            return [], total
        self.page.locator(self.LOCATORS["cards"]).first.wait_for(state="visible")
        first = self._read_release_notes_on_current_page()
        assert first, "Release Notes count is nonzero but there are no cards"
        size = len(first)
        pages = math.ceil(total / size)
        assert pages <= 200, f"Unexpected release pagination: {pages} pages"
        records = []
        for number in range(1, pages + 1):
            if number > 1:
                previous = self.page.locator(self.LOCATORS["cards"]).first.get_attribute("id")
                button = self.page.locator(self.LOCATORS["pagination"]).filter(has_text=re.compile(fr"^{number}$"))
                button.click()
                expect(button).to_have_attribute("aria-current", "true")
                expect(self.page.locator(self.LOCATORS["cards"]).first).not_to_have_attribute("id", previous)
            current = first if number == 1 else self._read_release_notes_on_current_page()
            wanted = min(size, total - size * (number - 1))
            assert len(current) == wanted, f"Release page {number}: {len(current)} cards; expected {wanted}"
            assert int(self.page.locator(self.LOCATORS["count"]).inner_text().replace(",", "")) == total, "Release count changed during collection"
            records.extend(current)
            with action_log.pytest_table_output_live():
                print(f"[Release Notes] Page {number}/{pages}: {len(current)} cards", flush=True)
        return records, total

    # ---------------------------------------------------------------------------
    # Source comparisons and per-field result reports
    # ---------------------------------------------------------------------------

    def verify_news_release_notes_data(self):
        """Compare every release field and retain all differences before asserting."""
        self._release_notes_observed = []
        try:
            observed, total = self._collect_release_notes_across_pages()
            self._release_notes_observed = observed
            checks = compare_release_notes(self._release_notes_source["records"], observed, self.page.url)
            checks.insert(0, {"id": "All releases", "field": "Displayed count",
                "expected": len(self._release_notes_source["records"]), "actual": total,
                "status": "PASSED" if total == len(self._release_notes_source["records"]) else "FAILED", "detail": ""})
            self._release_notes_checks = checks
            for check in checks:
                if check["status"] == "FAILED":
                    self._fail(release_failure_message(check))
                else:
                    self.results.append({"check": f"Release Notes {check['id']} / {check['field']}", "status": "PASSED", "detail": ""})
            with action_log.pytest_table_output_live():
                failures = sum(c["status"] == "FAILED" for c in checks)
                print(f"[Release Notes] {len(observed)} cards; {len(checks)} checks; {failures} failed", flush=True)
        except (PlaywrightError, AssertionError, ValueError) as err:
            self._release_notes_checks = [{"id": "All releases", "field": "Collection", "expected": "Complete release cards",
                                          "actual": str(err), "status": "FAILED", "detail": str(err)}]
            self._fail(f"Release Notes collection: {err}")

    def write_release_notes_results(self):
        """Save the comparison workbook and full source, UI and word-difference evidence."""
        stem = "Output_TC04_CCDI_Verify_News_ReleaseNotes_Data"
        checks = self._release_notes_checks
        display = lambda value: value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        excel_writer.write_sheet(self.output_dir / f"{stem}.xlsx", "Comparison",
            ["Release ID", "Release title", "Version", "Field", "Expected", "Actual", "Status", "Detail"],
            [[c["id"], c.get("title", ""), c.get("version", ""), c["field"], display(c["expected"]),
              display(c["actual"]), c["status"], c["detail"]] for c in checks])
        evidence = {"source": {k: v for k, v in self._release_notes_source.items() if k != "records"},
                    "checks": checks, "observed": self._release_notes_observed}
        (self.output_dir / f"{stem}.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2))
