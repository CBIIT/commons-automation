"""Release source validation, negative comparisons and real card pagination."""
from copy import deepcopy
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import openpyxl
import pytest

from Commons.apps.ccdi import CCDI
from Commons.apps.ccdi.release_notes import (
    compare_release_notes, load_release_notes_source, parse_release_notes,
    release_failure_message, release_text_differences,
)
from Commons.browser_actions import Ui
from Commons.excel_testcase.registry import profile_for_case_path
from Commons.suite_config import suite_markers_for_excel_case

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[2]
IMAGE = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw=="


def release_source(release_id="opaque_id", version="v4.0.0", date="January 3, 2027"):
    return f'''# Release title {version}
### {date} | Release Notes

<img src="{IMAGE}" alt="release image">

First **27** participants. [Study](https://example.org/explore?study=one).

### Details

Final paragraph below the preview.

| Property | Value |
| --- | --- |
| id | {release_id} |
| version | {version} |
| contentType | |
'''


def observed_record(record):
    return {**deepcopy(record), "image_loaded": True}


def test_markdown_extracts_visible_content_and_opaque_identity():
    record, = parse_release_notes(release_source())
    assert record["id"] == "opaque_id"
    assert record["version"] == "v4.0.0"
    assert record["date"] == "2027-01-03"
    assert record["body"] == "First 27 participants. Study . Details Final paragraph below the preview."
    assert record["headings"] == ["Details"]
    assert record["links"] == [["Study", "https://example.org/explore?study=one"]]
    assert "Property" not in record["body"]
    assert "opaque_id" not in record["body"]


def test_ordered_list_numbers_are_preserved():
    source = release_source().replace("Final paragraph below the preview.", "Steps:\n\n3. Third step\n4. Fourth step")
    record, = parse_release_notes(source)
    assert record["body"].endswith("Steps: 3. Third step 4. Fourth step")


@pytest.mark.parametrize("source", [
    "", release_source().replace("| id | opaque_id |", ""),
    release_source().replace("| version | v4.0.0 |", "| version | invalid |"),
    release_source().replace("January 3, 2027", "not a date"),
    release_source().replace("| Release Notes", "| News"),
    release_source() + release_source(),
])
def test_invalid_or_duplicate_source_is_rejected(source):
    with pytest.raises(ValueError):
        parse_release_notes(source)


def test_changed_source_loads_and_records_both_hashes(tmp_path):
    path = tmp_path / "release.md"
    path.write_text(release_source())
    metadata = {"source_url": "https://example.org/approved.md", "sha256": sha256(path.read_bytes()).hexdigest()}
    path.with_suffix(".source.json").write_text(json.dumps(metadata))
    initial = load_release_notes_source(path)
    assert len(initial["records"]) == 1
    assert not initial["source_changed"]
    path.write_text(release_source().replace("**27**", "**28**"))
    changed = load_release_notes_source(path)
    assert changed["source_changed"]
    assert changed["recorded_sha256"] == metadata["sha256"]
    assert changed["sha256"] != metadata["sha256"]
    assert "28 participants" in changed["records"][0]["body"]
    assert json.loads(path.with_suffix(".source.json").read_text()) == metadata
    path.write_text(release_source().replace("| id | opaque_id |", ""))
    with pytest.raises(ValueError, match="id/version metadata"):
        load_release_notes_source(path)


def test_failure_identifies_release_changed_word_and_context():
    expected = parse_release_notes(release_source().replace("First **27** participants", "First expandedhh **27** participants"))
    actual = [observed_record(expected[0])]
    actual[0]["body"] = actual[0]["body"].replace("expandedhh", "expanded")
    check, = [c for c in compare_release_notes(expected, actual, "https://example.org/news") if c["status"] == "FAILED"]
    message = release_failure_message(check)
    assert "Release: Release title v4.0.0 (v4.0.0)" in message
    assert "Release ID: opaque_id" in message
    assert "Field: Article content" in message
    assert "Expected words: expandedhh\nActual words: expanded" in message
    assert "Expected from Markdown: First expandedhh 27 participants" in message
    assert "Actual from UI: First expanded 27 participants" in message


@pytest.mark.parametrize("expected,actual,want,got", [
    ("Added four new studies", "Added three new studies", "four", "three"),
    ("Added four new studies", "Added new studies", "four", ""),
    ("Added new studies", "Added four new studies", "", "four"),
])
def test_word_differences_cover_replacement_missing_and_extra_words(expected, actual, want, got):
    difference, = release_text_differences(expected, actual)
    assert difference["expected_words"] == want
    assert difference["actual_words"] == got


def test_all_word_differences_are_retained():
    differences = release_text_differences("Added four new studies and eight tools", "Added three new studies and nine tools")
    assert [(d["expected_words"], d["actual_words"]) for d in differences] == [("four", "three"), ("eight", "nine")]


@pytest.mark.parametrize("field,new_value", [
    ("body", "First 28 participants. Study . Details Final paragraph below the preview."),
    ("body", "First 27 participants. Study . Details"),
    ("links", [["Study", "https://example.org/explore?study=two"]]),
    ("headings", ["Wrong section"]), ("date", "2027-01-04"),
    ("image_loaded", False),
])
def test_comparison_detects_content_and_link_changes(field, new_value):
    expected = parse_release_notes(release_source())
    actual = [observed_record(expected[0])]
    actual[0][field] = new_value
    failures = [c for c in compare_release_notes(expected, actual, "https://example.org/news") if c["status"] == "FAILED"]
    assert [c["field"] for c in failures] == ["image loaded" if field == "image_loaded" else field]


def test_missing_extra_and_duplicate_releases_are_reported():
    expected = parse_release_notes(release_source() + release_source("second", "v3.0.0"))
    actual = [observed_record(expected[0]), observed_record(expected[0]),
              {**observed_record(expected[0]), "id": "unexpected"}]
    failures = [c for c in compare_release_notes(expected, actual, "https://example.org/news") if c["status"] == "FAILED"]
    assert {c["field"] for c in failures} == {"ID membership", "Duplicate IDs"}
    membership = next(c for c in failures if c["field"] == "ID membership")
    assert membership["expected"] == ["opaque_id", "second"]
    assert membership["actual"] == ["opaque_id", "unexpected"]


def test_approved_snapshot_and_excel_case_contract():
    source = load_release_notes_source(ROOT / "InputFiles/CCDI/news/releaseNotesData.md")
    assert len(source["records"]) >= 27
    assert any(r["version"].startswith("v3.") for r in source["records"])
    assert any(r["id"] == "hub_release_01082025" and r["date"] == "2026-01-08" for r in source["records"])
    path = ROOT / "Testcases/CCDI/static/TC04_CCDI_Verify_News_ReleaseNotes_Data.xlsx"
    assert profile_for_case_path(path).fixture == "ccdi"
    assert suite_markers_for_excel_case(path) == frozenset({"regression"})
    wb = openpyxl.load_workbook(path, read_only=True)
    try:
        rows = list(wb["Steps"].values)
        assert rows[1][0] is None
        assert [r[1] for r in rows[2:]] == ["accept_banner", "load_release_notes_source",
            "open_news_release_notes", "verify_news_release_notes_data", "write_release_notes_results", "assert_no_failures"]
    finally:
        wb.close()


def test_reader_collects_all_pages_and_ignores_hidden_layout(page, tmp_path):
    markdown = release_source("first") + release_source("second", "v3.0.0")
    markdown = markdown.replace("Final paragraph below the preview.", "Final paragraph below the preview.\n\n1. Step A\n2. Step B")
    source = parse_release_notes(markdown)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_GET(self):
            number = int(parse_qs(urlsplit(self.path).query).get("page", ["1"])[0])
            record = source[number - 1]
            body = f'''<html><head><title>News fixture</title></head><body>
              <div class="tabListItem" onclick="this.className='tabListItemActive'">Release Notes</div>
              <div class="numResults"><b>2</b> results</div>
              <div class="releaseNewsItem" id="post{record['id']}">
                <div class="UpperContainer notMobile">
                  <div class="newsItemTextContainer"><div class="newsItemTitle">{record['title']}</div></div>
                  <div id="{record['id']}_version" style="display:none">{record['version']}</div>
                  <div class="newsItemDate">JANUARY 3, 2027</div><div class="newsCategory">Release Notes</div>
                  <div class="releaseNewsItemContent" style="height:20px;overflow:auto">
                    <div class="newsItemTitleInner">Duplicate title ignored</div>
                    <p>First <strong>27</strong> participants. <a href="https://example.org/explore?study=one">Study</a>.</p>
                    <h1>Details</h1><p>Final paragraph below the preview.</p><ol><li>Step A</li><li>Step B</li></ol>
                  </div><img class="newsItemImgContainer" src="{IMAGE}">
                </div><div class="UpperContainer Mobile" style="display:none">Wrong hidden content</div>
              </div>
              <nav aria-label="pagination navigation">
                <button aria-current="{'true' if number == 1 else 'false'}" onclick="location.href='/news?page=1'">1</button>
                <button aria-current="{'true' if number == 2 else 'false'}" onclick="location.href='/news?page=2'">2</button>
              </nav></body></html>'''
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body.encode())

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        app = CCDI.__new__(CCDI)
        app.page, app.ui = page, Ui(page, 1000)
        app.settings = SimpleNamespace(url=f"http://127.0.0.1:{server.server_port}")
        app.output_dir, app.failures, app.results = tmp_path, [], []
        app._release_notes_source = {"records": source, "sha256": "local fixture"}
        app.open_news_release_notes()
        app.verify_news_release_notes_data()
        app.write_release_notes_results()
        assert not app.failures
        assert [r["id"] for r in app._release_notes_observed] == ["first", "second"]
        evidence = json.loads((tmp_path / "Output_TC04_CCDI_Verify_News_ReleaseNotes_Data.json").read_text())
        assert len(evidence["observed"]) == 2
        assert all(c["status"] == "PASSED" for c in evidence["checks"])
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
