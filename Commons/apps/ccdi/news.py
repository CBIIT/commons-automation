"""CCDI News content, category navigation, pagination and article-link checks."""

from collections import Counter
from datetime import datetime
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import json
import math
from pathlib import Path
import re
from urllib.parse import urljoin, urlsplit

from markdown_it import MarkdownIt
from playwright.sync_api import Error as PlaywrightError, expect
import yaml

from Commons import action_log, excel_writer
from Commons.settings import input_dir
from Commons.apps.ccdi.release_notes import (
    RenderedNewsContent, compare_release_notes, normalize_release_text,
    read_rendered_news_cards, release_failure_message,
)

CATEGORIES = ("News", "CCDI Application Updates", "CCDI Data Updates", "Release Notes")


# ---------------------------------------------------------------------------
# Local Markdown input and article metadata
# ---------------------------------------------------------------------------

class _BrowserCompatibleNewsMarkup(HTMLParser):
    """Preserve HTML content while removing invalid attributes ignored by browsers."""

    def __init__(self, markup):
        super().__init__(convert_charrefs=False)
        self.parts, self.repairs = [], []
        self.feed(markup)
        self.close()

    def handle_starttag(self, tag, attrs):
        invalid = [name for name, _ in attrs if not re.fullmatch(r"[A-Za-z_:][\w:.-]*", name)]
        if not invalid:
            self.parts.append(self.get_starttag_text())
            return
        self.repairs.append({"tag": tag, "ignored_attributes": invalid})
        attributes = "".join(f' {name}' + (f'="{escape(value, quote=True)}"' if value is not None else "")
                             for name, value in attrs if name not in invalid)
        self.parts.append(f"<{tag}{attributes}>")

    def handle_endtag(self, tag):
        self.parts.append(f"</{tag}>")

    def handle_data(self, data):
        self.parts.append(data)

    def handle_entityref(self, name):
        self.parts.append(f"&{name};")

    def handle_charref(self, name):
        self.parts.append(f"&#{name};")

    def handle_comment(self, data):
        self.parts.append(f"<!--{data}-->")


def parse_news_articles(markdown):
    """Parse active articles; exclude comments, front matter and metadata tables."""
    content = re.sub(r"<!--.*?-->", "", markdown, flags=re.S)
    if content.startswith("---\n"):
        _, front_matter, content = content.split("---", 2)
        yaml.safe_load(front_matter)  # Reject malformed configuration.
    renderer = MarkdownIt("commonmark", {"html": True}).enable("table")
    lines = content.splitlines()
    starts = [t.map[0] for t in renderer.parse(content)
              if t.type == "heading_open" and t.tag == "h1" and t.level == 0]
    if not starts:
        raise ValueError("News source has no active article headings")
    records, seen = [], set()
    for start, end in zip(starts, starts[1:] + [len(lines)]):
        section = lines[start:end]
        title = RenderedNewsContent(renderer.renderInline(section[0][2:])).text
        tables = [i for i, line in enumerate(section)
                  if re.fullmatch(r"\s*\|\s*Property\s*\|\s*Value\s*\|\s*", line)]
        if len(tables) != 1:
            raise ValueError(f"{title}: expected one Property/Value metadata table")
        metadata = {}
        for line in section[tables[0] + 2:]:
            if not line.strip() or line.strip() == "---":
                continue
            match = re.fullmatch(r"\s*\|\s*(\w+)\s*\|\s*(.*?)\s*\|\s*", line)
            if not match or match[1] in metadata:
                raise ValueError(f"{title}: invalid or duplicate metadata row: {line}")
            metadata[match[1]] = match[2]
        article_id = metadata.get("id", "")
        if not re.fullmatch(r"[A-Za-z0-9_-]+", article_id) or article_id in seen:
            raise ValueError(f"{title}: missing, invalid or duplicate article ID: {article_id}")
        dates = [(i, re.fullmatch(r"###\s+(.+?)\s*\|\s*(.+?)\s*", line))
                 for i, line in enumerate(section[:tables[0]])]
        dates = [(i, match) for i, match in dates if match]
        if len(dates) != 1 or dates[0][1][2] not in CATEGORIES[:-1]:
            raise ValueError(f"{title}: expected one valid News date/category heading")
        date_line, date = dates[0]
        markup = _BrowserCompatibleNewsMarkup("\n".join(section[date_line + 1:tables[0]]))
        body = RenderedNewsContent(renderer.render("".join(markup.parts)))
        if not body.text or len(body.images) != 1:
            raise ValueError(f"{title}: expected article content and one image")
        seen.add(article_id)
        records.append({"id": article_id, "title": title, "version": "",
            "date": datetime.strptime(date[1], "%B %d, %Y").date().isoformat(),
            "category": date[2], "body": body.text, "headings": body.headings,
            "links": body.links, "image": body.images[0]})
        if markup.repairs:
            records[-1]["source_markup_repairs"] = markup.repairs
    return records


# ---------------------------------------------------------------------------
# Category partition validation
# ---------------------------------------------------------------------------

def news_article_identity(record):
    """Identify visible articles by category and exact normalized title, not DOM ID."""
    return (normalize_release_text(record["category"]), normalize_release_text(record["title"]))


def news_article_content_signature(record):
    """Include all displayed content in membership checks while excluding DOM IDs."""
    fields = ("title", "category", "date", "version", "body", "headings", "links", "image", "image_loaded")
    return json.dumps({key: record.get(key) for key in fields}, ensure_ascii=False, sort_keys=True)


def compare_news_articles_by_title(expected, observed, base_url):
    """Compare every content field with exact article matching; report IDs as INFO."""
    def indexed(records):
        return [{**r, "id": json.dumps(news_article_identity(r), ensure_ascii=False)} for r in records]
    checks = compare_release_notes(indexed(expected), indexed(observed), base_url, group_label="All articles")
    source_by_title = {news_article_identity(r): r for r in expected}
    for record in observed:
        source = source_by_title.get(news_article_identity(record))
        if source and source["id"] != record["id"]:
            checks.append({"id": source["id"], "title": source["title"], "field": "DOM ID difference",
                "expected": source["id"], "actual": record["id"], "status": "INFO",
                "detail": "Article matched by category and exact title; DOM IDs are diagnostic only"})
    return checks


def assert_news_category_partition(groups):
    """Require each All article to appear exactly once in its labeled category."""
    assert set(groups) == {"All", *CATEGORIES}, "Not all News categories were collected"
    all_records = groups["All"]
    combined = []
    for category in CATEGORIES:
        records = groups[category]
        assert all(r["category"] == category for r in records), f"Wrong category label in {category}"
        combined.extend(records)
    all_articles = Counter(news_article_identity(r) for r in all_records)
    category_articles = Counter(news_article_identity(r) for r in combined)
    assert all(n == 1 for n in all_articles.values()), "All contains repeated articles with the same category and title"
    assert all(n == 1 for n in category_articles.values()), "Categories contain repeated articles"
    assert all_articles == category_articles, f"Category membership differs: missing={all_articles-category_articles}, unexpected={category_articles-all_articles}"
    assert Counter(map(news_article_content_signature, all_records)) == Counter(map(news_article_content_signature, combined)), "Article content changes when its category is selected"


class NewsPage:
    """Excel actions for News; Python locators are shared across all News tests."""

    NEWS_LOCATORS = {
        "category": ".tabListItem, .tabListItemActive",
        "category_menu": ".tabDropdownItem.first:visible",
        "category_option": "li.tabDropdownItem",
        "count": ".numResults b",
        "cards": ".newsItem:visible, .releaseNewsItem:visible",
        "layout": ".UpperContainer", "title": ".newsItemTextContainer .newsItemTitle",
        "version": "[id$='_version']", "date": ".newsItemDate",
        "category_label": ".newsCategory", "body": ".newsItemContent, .releaseNewsItemContent",
        "inner_title": ".newsItemTitleInner", "image": "img.newsItemImgContainer",
        "pagination": 'nav[aria-label="pagination navigation"] button',
    }

    # ---------------------------------------------------------------------------
    # Source loading and independent result recording
    # ---------------------------------------------------------------------------

    def load_news_source(self, filename="news/newsData.md"):
        """Load the reviewed QA snapshot and retain its original provenance."""
        path = Path(input_dir(self.NAME)) / filename
        content = path.read_bytes()
        metadata = json.loads(path.with_suffix(".source.json").read_text())
        digest = sha256(content).hexdigest()
        self._news_source = {**metadata, "path": str(path), "sha256": digest,
            "recorded_sha256": metadata["sha256"], "source_changed": metadata["sha256"] != digest}
        self._news_articles = parse_news_articles(content.decode("utf-8-sig"))
        self._news_checks, self._news_observed = [], {}
        self._news_current_collection = []
        self._news_source["markup_repairs"] = [{"id": r["id"], "repairs": r["source_markup_repairs"]}
            for r in self._news_articles if r.get("source_markup_repairs")]
        if self._news_source["source_changed"]:
            with action_log.pytest_table_output_live():
                print("[News source] INFO: input changed; comparing current Markdown with the UI.", flush=True)

    def _record_news_check(self, name, check):
        """Retain each outcome so evidence is written before the final assertion."""
        try:
            detail = check() or ""
            status = "PASSED"
        except (PlaywrightError, AssertionError, ValueError) as error:
            status, detail = "FAILED", str(error)
            self._fail(f"News {name}: {detail}")
        self._news_checks.append({"id": name, "field": "Control", "expected": "Check passes",
            "actual": detail, "status": status, "detail": detail})
        if status == "PASSED":
            self.results.append({"check": f"News {name}", "status": status, "detail": detail})
        with action_log.pytest_table_output_live():
            print(f"[News] {name}: {status}\n  {detail}", flush=True)

    # ---------------------------------------------------------------------------
    # Category selection and page synchronization
    # ---------------------------------------------------------------------------

    def select_news_category(self, category="All"):
        """Select a desktop tab or mobile dropdown and require a reset to page 1."""
        if category not in ("All", *CATEGORIES):
            raise ValueError(f"Unknown News category: {category}")
        if urlsplit(self.page.url).path != "/news":
            self.goto("news")
        self.page.locator(self.NEWS_LOCATORS["count"]).wait_for(state="visible")
        tab = self.page.locator(self.NEWS_LOCATORS["category"]).filter(has_text=re.compile(f"^{re.escape(category)}$"))
        if tab.is_visible():
            tab.click()
            expect(tab).to_have_class(re.compile(r"\btabListItemActive\b"))
        else:
            self.page.locator(self.NEWS_LOCATORS["category_menu"]).click()
            self.page.locator(self.NEWS_LOCATORS["category_option"]).filter(has_text=re.compile(f"^{re.escape(category)}$")).click()
            expect(self.page.locator(self.NEWS_LOCATORS["category_menu"])).to_contain_text(category)
        expect(self.page.locator(self.NEWS_LOCATORS["count"])).to_have_text(re.compile(r"^[\d,]+$"))
        if self._read_news_result_count():
            expect(self.page.locator(self.NEWS_LOCATORS["pagination"] + '[aria-current="true"]')).to_have_text("1")

    def _read_news_result_count(self):
        """Read the total associated with the selected category."""
        return int(self.page.locator(self.NEWS_LOCATORS["count"]).inner_text().replace(",", ""))

    def _go_to_news_page(self, number):
        """Wait for the selected page and its first article to change together."""
        cards = self.page.locator(self.NEWS_LOCATORS["cards"])
        previous_content = cards.first.inner_text()
        button = self.page.locator(self.NEWS_LOCATORS["pagination"]).filter(has_text=re.compile(f"^{number}$"))
        button.click()
        expect(button).to_have_attribute("aria-current", "true")
        expect(cards.first).not_to_have_text(previous_content, use_inner_text=True)

    def _collect_news_articles_across_pages(self):
        """Verify page sizes, stable totals, and distinct articles across every page."""
        total = self._read_news_result_count()
        if not total:
            expect(self.page.locator(self.NEWS_LOCATORS["cards"])).to_have_count(0)
            return []
        self.page.locator(self.NEWS_LOCATORS["cards"]).first.wait_for(state="visible")
        first = read_rendered_news_cards(self.page, self.NEWS_LOCATORS)
        size = len(first)
        assert 0 < size <= total, f"{size} visible cards for {total} results"
        pages = math.ceil(total / size)
        assert pages <= 200, f"Unexpected News page count: {pages}"
        records, seen = [], set()
        repeated = []
        for number in range(1, pages + 1):
            if number > 1:
                self._go_to_news_page(number)
            current = first if number == 1 else read_rendered_news_cards(self.page, self.NEWS_LOCATORS)
            assert len(current) == min(size, total - size * (number - 1)), f"Wrong card count on page {number}"
            assert self._read_news_result_count() == total, "Result total changed during pagination"
            for record in current:
                assert record["id"], f"Missing article ID on page {number}"
                identity = news_article_identity(record)
                if identity in seen:
                    repeated.append({"id": record["id"], "title": record["title"], "category": record["category"], "page": number})
                seen.add(identity)
            records.extend(current)
            # Keep collected cards even when a later page or uniqueness check fails.
            self._news_current_collection = list(records)
        assert len(records) == total, f"Collected {len(records)} articles; displayed total is {total}"
        assert not repeated, f"Repeated articles across pages: {repeated}"
        return records

    # ---------------------------------------------------------------------------
    # Exact content comparisons against the supplied Markdown
    # ---------------------------------------------------------------------------

    def verify_news_category_content(self, category):
        """Compare all article fields and links; retain precise text differences."""
        def compare():
            expected = [r for r in self._news_articles if r["category"] == category]
            assert expected, f"Source has no active {category} articles; exact content validation requires the deployed source"
            self.select_news_category(category)
            observed = self._collect_news_articles_across_pages()
            self._news_observed[category] = observed
            checks = compare_news_articles_by_title(expected, observed, self.page.url)
            self._news_checks.extend(checks)
            for check in checks:
                if check["status"] == "FAILED":
                    message = release_failure_message(check).replace("Release:", "Article:").replace("Release ID:", "Article ID:")
                    self._fail(message)
            mismatches = sum(c["status"] == "FAILED" for c in checks)
            summary = f"{len(observed)} articles; {len(checks)} field checks; {mismatches} mismatches"
            assert not mismatches, summary
            return summary
        self._record_news_check(f"{category} content collection", compare)

    # ---------------------------------------------------------------------------
    # Category filtering and All membership
    # ---------------------------------------------------------------------------

    def verify_news_category_filtering(self):
        """Check every category against All without inventing missing source records."""
        def check():
            for category in ("All", *CATEGORIES):
                self.select_news_category(category)
                self._news_observed[category] = self._collect_news_articles_across_pages()
            assert_news_category_partition(self._news_observed)
            return "All equals the four disjoint categories; article fields remain consistent"
        self._record_news_check("category filtering", check)

    def verify_news_data_update_controls(self):
        """Check Data Updates labels and card completeness without asserting source text."""
        self._news_checks.append({"id": "CCDI Data Updates", "field": "Exact content comparison",
            "expected": "Matching deployed Markdown articles", "actual": "No active source articles",
            "status": "NOT COVERED", "detail": "This case checks controls only; add the deployed source for exact text validation"})
        def check():
            self.select_news_category("CCDI Data Updates")
            records = self._collect_news_articles_across_pages()
            self._news_observed["CCDI Data Updates"] = records
            for record in records:
                assert record["category"] == "CCDI Data Updates", f"Wrong category: {record['id']}"
                assert record["title"] and record["body"] and record["date"], f"Incomplete card: {record['id']}"
                assert record["image_loaded"], f"Broken article image: {record['id']}"
            return f"{len(records)} cards checked. Exact text comparison is not covered: supplied QA Markdown has no active Data Updates articles."
        self._record_news_check("Data Updates controls", check)

    # ---------------------------------------------------------------------------
    # Forward, backward and category-reset pagination
    # ---------------------------------------------------------------------------

    def verify_news_pagination(self):
        """Traverse all pages, return backward, and verify category switches reset paging."""
        for category in ("All", *CATEGORIES):
            def check(category=category):
                self.select_news_category(category)
                first = read_rendered_news_cards(self.page, self.NEWS_LOCATORS)
                records = self._collect_news_articles_across_pages()
                self._news_observed[category] = records
                pages = math.ceil(len(records) / len(first)) if first else 0
                for number in range(pages - 1, 0, -1):
                    self._go_to_news_page(number)
                    current = read_rendered_news_cards(self.page, self.NEWS_LOCATORS)
                    assert list(map(news_article_content_signature, current)) == list(map(news_article_content_signature, records[(number-1)*len(first):number*len(first)])), f"Backward page {number} changed in {category}"
                if pages > 1:
                    self._go_to_news_page(2)
                    self.select_news_category("News" if category == "All" else "All")
                return f"{len(records)} articles across {pages} pages; forward/backward contents and category reset verified"
            self._record_news_check(f"{category} pagination", check)

    # ---------------------------------------------------------------------------
    # Source-defined article links and navigation requests
    # ---------------------------------------------------------------------------

    def verify_news_article_links(self):
        """Click one source-defined web link per populated source category."""
        def check():
            for category in CATEGORIES[:-1]:
                self.select_news_category(category)
                records = self._collect_news_articles_across_pages()
                self._news_observed[category] = records
                candidates = [r for r in self._news_articles if r["category"] == category and r["links"]]
                if not candidates:
                    self._news_checks.append({"id": category, "field": "Source-defined link navigation",
                        "expected": "Deployed article source", "actual": "No active source articles",
                        "status": "NOT COVERED", "detail": "Source-defined destination verification requires matching Markdown"})
                    continue
                source = candidates[0]
                self.select_news_category(category)
                title = self.page.locator(".UpperContainer:visible .newsItemTextContainer .newsItemTitle").filter(
                    has_text=re.compile(f"^{re.escape(source['title'])}$"))
                card = self.page.locator(".newsItem:visible").filter(has=title)
                size = self.page.locator(self.NEWS_LOCATORS["cards"]).count()
                for number in range(2, math.ceil(len(records) / size) + 1):
                    if card.count():
                        break
                    self._go_to_news_page(number)
                expect(card).to_be_visible()
                label, href = next((label, href) for label, href in source["links"] if urlsplit(urljoin(self.page.url, href)).scheme in ("http", "https"))
                expected_url = urljoin(self.page.url, href)
                link = card.locator(".UpperContainer:visible .newsItemContent a").filter(has_text=label).first
                assert urljoin(self.page.url, link.get_attribute("href")) == expected_url, f"{source['id']}: wrong link for {label}"
                # Observe the actual navigation request, avoiding third-party page-load dependencies.
                with self.page.context.expect_event("request", predicate=lambda r: r.is_navigation_request() and r.url == expected_url, timeout=15000):
                    link.click(no_wait_after=True)
                for popup in list(self.page.context.pages):
                    if popup != self.page:
                        popup.close()
                # Same-tab links can still be committing after the request event.
                # Reload News explicitly before the next category selection.
                self.goto("news")
            return "Source-defined link clicks and navigation requests verified for News and Application Updates; Data Updates source gap recorded"
        self._record_news_check("article links", check)

    # ---------------------------------------------------------------------------
    # Per-test comparison workbooks and complete JSON evidence
    # ---------------------------------------------------------------------------

    def write_news_results(self, testcase_name):
        """Write independent evidence for each Excel case, including uncovered checks."""
        stem = f"Output_{Path(testcase_name).stem}"
        checks = self._news_checks
        display = lambda value: value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        excel_writer.write_sheet(self.output_dir / f"{stem}.xlsx", "Comparison",
            ["Article ID", "Title", "Category / Field", "Expected", "Actual", "Status", "Detail"],
            [[c["id"], c.get("title", ""), c["field"], display(c["expected"]), display(c["actual"]), c["status"], c["detail"]] for c in checks])
        (self.output_dir / f"{stem}.json").write_text(json.dumps({"source": self._news_source,
            "checks": checks, "observed": self._news_observed,
            "last_collection": getattr(self, "_news_current_collection", []),
            "dom_id_diagnostics": {category: {article_id: [r["title"] for r in records if r["id"] == article_id]
                for article_id, count in Counter(r["id"] for r in records).items() if count > 1}
                for category, records in self._news_observed.items()}}, ensure_ascii=False, indent=2))
