"""Independent source expectations and negative News membership/content checks."""

from copy import deepcopy
from pathlib import Path

import openpyxl
import pytest

from Commons.apps.ccdi.news import (
    assert_news_category_partition, compare_news_articles_by_title, parse_news_articles,
)
from Commons.apps.ccdi.release_notes import compare_release_notes, release_failure_message
from Commons.excel_testcase.registry import profile_for_case_path
from Commons.suite_config import suite_markers_for_excel_case

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[2]


def article_source(article_id="article_one", category="News"):
    return f'''# First article
### November 24, 2026 | {category}

| | |
| --- | --- |
| <p>Exactly four studies. <a href="https://example.org/studies?study=one">Explore</a></p> | <img src="https://example.org/image.png"> |

| Property | Value |
| --- | --- |
| id | {article_id} |
| slug | Not visible in the article body |
'''


def test_parser_excludes_front_matter_comments_and_metadata():
    content = '---\naltList: {}\n---\n' + article_source() + '<!--\n' + article_source("hidden") + '-->'
    record, = parse_news_articles(content)
    assert record == {"id": "article_one", "title": "First article", "version": "", "date": "2026-11-24",
        "category": "News", "body": "Exactly four studies. Explore", "headings": [],
        "links": [["Explore", "https://example.org/studies?study=one"]], "image": "https://example.org/image.png"}


@pytest.mark.parametrize("content", ["", article_source()+article_source(),
    article_source().replace("| id | article_one |", ""),
    article_source(category="Unknown"), article_source().replace("November 24, 2026", "invalid"),
    article_source().replace('<img src="https://example.org/image.png">', '')])
def test_invalid_news_source_fails_instead_of_silently_skipping_articles(content):
    with pytest.raises(ValueError):
        parse_news_articles(content)


def test_changed_words_and_wrong_link_are_reported_independently():
    expected = parse_news_articles(article_source())
    actual = [{**deepcopy(expected[0]), "image_loaded": True}]
    actual[0]["body"] = "Exactly five studies. Explore"
    actual[0]["links"][0][1] = "https://example.org/studies?study=wrong"
    failures = [c for c in compare_release_notes(expected, actual, "https://example.org/news") if c["status"] == "FAILED"]
    assert [c["field"] for c in failures] == ["body", "links"]
    message = release_failure_message(failures[0])
    assert "Expected words: four" in message and "Actual words: five" in message


def category_groups():
    news = {**parse_news_articles(article_source())[0], "image_loaded": True}
    return {"All": [deepcopy(news)], "News": [deepcopy(news)], "CCDI Application Updates": [],
        "CCDI Data Updates": [], "Release Notes": []}


def test_empty_category_is_valid_when_all_membership_matches():
    assert_news_category_partition(category_groups())


def test_dom_id_differences_do_not_hide_content_verification():
    expected = parse_news_articles(article_source())
    observed = [{**deepcopy(expected[0]), "id": "different_dom_id", "image_loaded": True}]
    checks = compare_news_articles_by_title(expected, observed, "https://example.org/news")
    assert not any(c["status"] == "FAILED" for c in checks)
    diagnostic, = [c for c in checks if c["status"] == "INFO"]
    assert (diagnostic["expected"], diagnostic["actual"]) == ("article_one", "different_dom_id")
    observed[0]["body"] = "Exactly five studies. Explore"
    failures = [c for c in compare_news_articles_by_title(expected, observed, "https://example.org/news") if c["status"] == "FAILED"]
    assert [c["field"] for c in failures] == ["body"]


@pytest.mark.parametrize("change", ["missing", "duplicate", "title", "date", "link"])
def test_title_matching_still_detects_missing_duplicate_and_changed_content(change):
    expected = parse_news_articles(article_source())
    observed = [{**deepcopy(expected[0]), "id": "different_dom_id", "image_loaded": True}]
    if change == "missing":
        observed.clear()
    elif change == "duplicate":
        observed.append(deepcopy(observed[0]))
    elif change == "link":
        observed[0]["links"][0][1] = "https://wrong.example/studies"
    else:
        observed[0][change] = "Changed"
    assert any(c["status"] == "FAILED" for c in compare_news_articles_by_title(expected, observed, "https://example.org/news"))


def test_distinct_articles_can_share_a_dom_id_across_categories():
    groups = category_groups()
    second = {**deepcopy(groups["News"][0]), "title": "Different article", "category": "CCDI Data Updates"}
    groups["CCDI Data Updates"].append(second)
    groups["All"].append(deepcopy(second))
    groups["All"][0]["id"] = "another_dom_id"
    assert_news_category_partition(groups)


def test_browser_tolerated_link_attributes_preserve_text_and_destination():
    valid, = parse_news_articles(article_source())
    malformed, = parse_news_articles(article_source().replace('">Explore</a>', '" target="_blank"}>Explore</a>'))
    assert malformed["body"] == valid["body"]
    assert malformed["links"] == valid["links"]
    assert malformed["source_markup_repairs"] == [{"tag": "a", "ignored_attributes": ["}"]}]


@pytest.mark.parametrize("change", ["missing", "duplicate", "wrong_label", "changed_content"])
def test_category_partition_rejects_missing_duplicate_and_changed_articles(change):
    groups = category_groups()
    if change == "missing":
        groups["News"] = []
    elif change == "duplicate":
        groups["News"].append(deepcopy(groups["News"][0]))
    elif change == "wrong_label":
        groups["News"][0]["category"] = "CCDI Data Updates"
    else:
        groups["News"][0]["body"] = "Changed after category selection"
    with pytest.raises(AssertionError):
        assert_news_category_partition(groups)


def test_news_workbooks_use_registered_actions_and_regression_membership():
    from Commons.excel_testcase.apps.ccdi import CCDI_EXCEL_ACTIONS
    cases = [*ROOT.glob('Testcases/CCDI/static/TC0[56]*News*.xlsx'),
             *ROOT.glob('Testcases/CCDI/functional/TC0[4-7]*News*.xlsx')]
    assert len(cases) == 6
    for case in cases:
        assert profile_for_case_path(case).fixture == "ccdi"
        assert "regression" in suite_markers_for_excel_case(case)
        workbook = openpyxl.load_workbook(case, read_only=False)
        try:
            sheet = workbook['Steps']
            assert sheet.sheet_view.showGridLines
            rows = list(sheet.values)
            assert rows[0] == ('Input Excel', 'Action', 'Page', 'Params', 'Filter')
            assert rows[1][0] is None
            assert all(row[1] in CCDI_EXCEL_ACTIONS for row in rows[2:])
            assert rows[-2][1] == 'write_news_results'
            assert rows[-1][1] == 'assert_no_failures'
        finally:
            workbook.close()
