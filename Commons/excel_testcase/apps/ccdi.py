"""CCDI Hub Excel profile: separate static and functional testcase folders."""

from __future__ import annotations

import ast
from typing import TYPE_CHECKING, List

from Commons.excel_testcase._step_parse import parse_adapter_calls, str_arg
from Commons.excel_testcase._common_steps import repo_key
from Commons.excel_testcase.profile import ExcelCaseProfile, StepRow
from Commons.excel_testcase.registry import register_profile

if TYPE_CHECKING:
    from Commons.apps.base import BaseApp

CCDI_EXCEL_ACTIONS = [
    "load_resource_navigation_sources",
    "verify_resource_section_navigation",
    "load_global_search_source",
    "verify_global_search_results",
    "verify_global_search_no_results",
    "verify_global_search_participant_navigation",
    "write_global_search_results",
    "verify_global_search_entity_navigation",
    "verify_global_search_broader_participants",
    "verify_global_search_mapping_actions",
    "verify_global_search_responsive",
    "verify_global_search_keyboard",
    "verify_global_search_accessible_names",

    "open_mci_gene_search",
    "verify_mci_gene_search",
    "verify_mci_gene_search_clear",
    "verify_rare_cancer_contact_download",
    "verify_news_release_pdf_downloads",
    "verify_news_read_more",

    "load_page_content_source",
    "verify_resource_page_content",
    "verify_faq_page_content",
    "verify_publications_markdown_content",
    "verify_publication_link_navigation",
    "verify_mci_reference_tables",
    "verify_mci_enrollment_content",
    "write_page_content_results",

    "load_news_source",
    "select_news_category",
    "verify_news_category_content",
    "verify_news_category_filtering",
    "verify_news_data_update_controls",
    "verify_news_pagination",
    "verify_news_article_links",
    "write_news_results",

    "accept_banner",
    "click",
    "verify_static_data",
    "verify_home_page",
    "verify_home_controls",
    "verify_about_page_data",
    "verify_link_navigation",
    "verify_resource_link_navigation",
    "write_resource_control_results",
    "load_release_notes_source",
    "open_news_release_notes",
    "verify_news_release_notes_data",
    "write_release_notes_results",
    "verify_carousel_link",
    "verify_home_control_action",
    "write_home_control_results",
    "load_publications_source",
    "select_publication_category",
    "verify_publications_category",
    "verify_publications_partition",
    "search_publications",
    "submit_publications_search",
    "clear_publications_search",
    "verify_publications_search",
    "verify_publications_reset",
    "verify_empty_publications_search",
    "write_publication_results",
    "assert_no_failures",
]

CCDI_STATIC_DATA_FILE = "CCDI_StaticData.xlsx"

CCDI_CASE_SUBDIRS = ("static", "functional")


def _click_step(app: "BaseApp", page: str, params: str, _flt, _excel) -> None:
    key = f"{page}/{params}".strip("/") if page and params else (params or page).strip()
    if not key:
        raise ValueError("click step needs ObjectRepository key in Page/Params")
    app.click(key)


def _verify_global_search_results_step(app, tab, query, expected_state, _excel):
    """Entity tabs use the shared adapter; blank Page retains the About corpus flow."""
    if tab:
        app.global_search.verify_results(tab, query, expected_state or 'found')
    else:
        app.verify_global_search_results(query, expected_state)


def _ccdi_method_to_step() -> dict:
    def _click(args: list[ast.AST]) -> StepRow:
        key = str_arg(args[0])
        if "/" in key:
            page, obj = key.split("/", 1)
            return ("click", page, obj, "")
        return ("click", "", key, "")

    def _static(args: list[ast.AST]) -> StepRow:
        return ("verify_static_data", "", str_arg(args[0]), "")

    def _control(action, args):
        key = str_arg(args[0])
        page, obj = key.rsplit("/", 1)
        return (action, page, obj, str_arg(args[1]) if len(args) > 1 else "")

    def _publication(action, args):
        return (action, "Publications", str_arg(args[0]) if args else "", str_arg(args[1]) if len(args) > 1 else "")

    methods = {
        "accept_banner": lambda _a: ("accept_banner", "", "", ""),
        "assert_no_failures": lambda _a: ("assert_no_failures", "", "", ""),
        "click": _click,
        "verify_static_data": _static,
        "verify_home_page": lambda _a: ("verify_home_page", "", "", ""),
        "verify_home_controls": lambda _a: ("verify_home_controls", "", "", ""),
        "verify_about_page_data": lambda _a: ("verify_about_page_data", "", "", ""),
        "verify_link_navigation": lambda a: _control("verify_link_navigation", a),
        "verify_resource_link_navigation": lambda a: _control("verify_resource_link_navigation", a),
        "write_resource_control_results": lambda _a: ("write_resource_control_results", "", "", ""),
        "load_release_notes_source": lambda a: ("load_release_notes_source", "", str_arg(a[0]), ""),
        "open_news_release_notes": lambda _a: ("open_news_release_notes", "", "", ""),
        "verify_news_release_notes_data": lambda _a: ("verify_news_release_notes_data", "", "", ""),
        "write_release_notes_results": lambda _a: ("write_release_notes_results", "", "", ""),
        "verify_carousel_link": lambda a: _control("verify_carousel_link", a),
        "verify_home_control_action": lambda a: _control("verify_home_control_action", a),
        "write_home_control_results": lambda _a: ("write_home_control_results", "", "", ""),
    }
    for action in ("load_publications_source", "select_publication_category", "verify_publications_category", "verify_publications_partition", "search_publications", "submit_publications_search", "clear_publications_search", "verify_publications_search", "verify_publications_reset", "verify_empty_publications_search", "write_publication_results"):
        methods[action] = lambda args, action=action: _publication(action, args)
    for action in ('load_news_source', 'select_news_category', 'verify_news_category_content', 'verify_news_category_filtering', 'verify_news_data_update_controls', 'verify_news_pagination', 'verify_news_article_links', 'write_news_results'):
        methods[action] = lambda args, action=action: (action, "", str_arg(args[0]) if args else "", "")
    for action in ('load_page_content_source', 'verify_resource_page_content', 'verify_faq_page_content', 'verify_publications_markdown_content', 'verify_publication_link_navigation', 'verify_mci_reference_tables', 'verify_mci_enrollment_content', 'write_page_content_results'):
        methods[action] = lambda args, action=action: (action, "", str_arg(args[0]) if args else "", "")
    for action in ('open_mci_gene_search', 'verify_mci_gene_search', 'verify_mci_gene_search_clear', 'verify_rare_cancer_contact_download', 'verify_news_release_pdf_downloads', 'verify_news_read_more'):
        methods[action] = lambda args, action=action: (action, "", str_arg(args[0]) if args else "", "")
    for action in ('load_resource_navigation_sources', 'verify_resource_section_navigation', 'load_global_search_source', 'verify_global_search_results', 'verify_global_search_no_results'):
        methods[action] = lambda args, action=action: (action, "", str_arg(args[0]) if args else "", "")
    methods["verify_global_search_results"] = lambda args: ("verify_global_search_results", "", str_arg(args[0]), str_arg(args[1]))
    return methods


def _parse_ccdi_test_function(test_fn: ast.FunctionDef, module_consts: dict) -> tuple[str, List[StepRow]]:
    methods = _ccdi_method_to_step()
    try:
        return parse_adapter_calls(
            test_fn,
            fixture_name="ccdi",
            module_consts=module_consts,
            method_to_step=methods,
        )
    except ValueError as err:
        if "load_query_file" not in str(err):
            raise
        return parse_adapter_calls(
            test_fn,
            fixture_name="ccdi",
            module_consts=module_consts,
            method_to_step=methods,
            require_query_file=False,
            default_query_file=CCDI_STATIC_DATA_FILE,
        )


register_profile(
    ExcelCaseProfile(
        app_key="CCDI",
        testcases_dir="CCDI",
        fixture="ccdi",
        input_files_prefix="InputFiles/CCDI",
        excel_actions=CCDI_EXCEL_ACTIONS,
        parse_test_function=_parse_ccdi_test_function,
        case_subdirs=CCDI_CASE_SUBDIRS,
        extra_handlers={
            "load_resource_navigation_sources": lambda app, _p, a, f, _e: app.load_resource_navigation_sources(),
            "verify_resource_section_navigation": lambda app, _p, a, f, _e: app.verify_resource_section_navigation(a),
            "load_global_search_source": lambda app, _p, a, f, _e: app.load_global_search_source(a),
            "verify_global_search_results": _verify_global_search_results_step,
            "verify_global_search_no_results": lambda app, _p, a, f, _e: app.verify_global_search_no_results(a),
            "verify_global_search_participant_navigation": lambda app, _p, _a, _f, _e: app.global_search.verify_participant_navigation(),
            "write_global_search_results": lambda app, _p, _a, _f, case: app.global_search.write_results(case),
            "verify_global_search_entity_navigation": lambda app, tab, _a, _f, _e: app.global_search.verify_entity_navigation(tab),
            "verify_global_search_broader_participants": lambda app, _p, query, mode, _e: app.global_search.verify_broader_participant_search(query, mode),
            "verify_global_search_mapping_actions": lambda app, _p, _a, _f, _e: app.global_search.verify_participant_mapping_actions(),
            "verify_global_search_responsive": lambda app, _p, _a, _f, _e: app.global_search.verify_responsive_search(),
            "verify_global_search_keyboard": lambda app, _p, _a, _f, _e: app.global_search.verify_keyboard_search(),
            "verify_global_search_accessible_names": lambda app, _p, _a, _f, _e: app.global_search.verify_search_accessible_names(),

            "open_mci_gene_search": lambda app, _p, a, _f, _e: app.open_mci_gene_search(),
            "verify_mci_gene_search": lambda app, _p, a, _f, _e: app.verify_mci_gene_search(a),
            "verify_mci_gene_search_clear": lambda app, _p, a, _f, _e: app.verify_mci_gene_search_clear(),
            "verify_rare_cancer_contact_download": lambda app, _p, a, _f, _e: app.verify_rare_cancer_contact_download(),
            "verify_news_release_pdf_downloads": lambda app, _p, a, _f, _e: app.verify_news_release_pdf_downloads(),
            "verify_news_read_more": lambda app, _p, a, _f, _e: app.verify_news_read_more(),

            "load_page_content_source": lambda app, _p, a, _f, _e: app.load_page_content_source(a),
            "verify_resource_page_content": lambda app, _p, a, _f, _e: app.verify_resource_page_content(a),
            "verify_faq_page_content": lambda app, _p, a, _f, _e: app.verify_faq_page_content(),
            "verify_publication_link_navigation": lambda app, _p, a, _f, _e: app.verify_publication_link_navigation(),
            "verify_publications_markdown_content": lambda app, _p, a, _f, _e: app.verify_publications_markdown_content(),
            "verify_mci_reference_tables": lambda app, _p, a, _f, _e: app.verify_mci_reference_tables(),
            "verify_mci_enrollment_content": lambda app, _p, a, _f, _e: app.verify_mci_enrollment_content(),
            "write_page_content_results": lambda app, _p, a, _f, _e: app.write_page_content_results(_e),

            "load_news_source": lambda app, _p, a, _f, _e: app.load_news_source(a),
            "select_news_category": lambda app, _p, a, _f, _e: app.select_news_category(a),
            "verify_news_category_content": lambda app, _p, a, _f, _e: app.verify_news_category_content(a),
            "verify_news_category_filtering": lambda app, _p, a, _f, _e: app.verify_news_category_filtering(),
            "verify_news_data_update_controls": lambda app, _p, a, _f, _e: app.verify_news_data_update_controls(),
            "verify_news_pagination": lambda app, _p, a, _f, _e: app.verify_news_pagination(),
            "verify_news_article_links": lambda app, _p, a, _f, _e: app.verify_news_article_links(),
            "write_news_results": lambda app, _p, a, _f, _e: app.write_news_results(_e),

            "click": _click_step,
            "verify_home_page": lambda app, _p, _a, _f, _e: app.verify_home_page(),
            "verify_home_controls": lambda app, _p, _a, _f, _e: app.verify_home_controls(),
            "verify_about_page_data": lambda app, _p, _a, _f, _e: app.verify_about_page_data(),
            "verify_link_navigation": lambda app, p, a, f, _e: app.verify_link_navigation(repo_key(p, a), f),
            "verify_resource_link_navigation": lambda app, p, a, f, _e: app.verify_resource_link_navigation(repo_key(p, a), f),
            "write_resource_control_results": lambda app, _p, _a, _f, _e: app.write_resource_control_results(),
            "load_release_notes_source": lambda app, _p, a, _f, _e: app.load_release_notes_source(a or "news/releaseNotesData.md"),
            "open_news_release_notes": lambda app, _p, _a, _f, _e: app.open_news_release_notes(),
            "verify_news_release_notes_data": lambda app, _p, _a, _f, _e: app.verify_news_release_notes_data(),
            "write_release_notes_results": lambda app, _p, _a, _f, _e: app.write_release_notes_results(),
            "verify_carousel_link": lambda app, p, a, f, _e: app.verify_carousel_link(repo_key(p, a), f),
            "verify_home_control_action": lambda app, p, a, f, _e: app.verify_home_control_action(repo_key(p, a), f),
            "write_home_control_results": lambda app, _p, _a, _f, _e: app.write_home_control_results(),
            "load_publications_source": lambda app, _p, a, _f, _e: app.load_publications_source(a),
            "select_publication_category": lambda app, _p, a, _f, _e: app.select_publication_category(a),
            "verify_publications_category": lambda app, _p, a, _f, _e: app.verify_publications_category(a),
            "verify_publications_partition": lambda app, _p, _a, _f, _e: app.verify_publications_partition(),
            "search_publications": lambda app, _p, a, _f, _e: app.search_publications(a),
            "submit_publications_search": lambda app, _p, _a, _f, _e: app.submit_publications_search(),
            "clear_publications_search": lambda app, _p, _a, _f, _e: app.clear_publications_search(),
            "verify_publications_search": lambda app, _p, a, f, _e: app.verify_publications_search(a, f),
            "verify_publications_reset": lambda app, _p, _a, _f, _e: app.verify_publications_reset(),
            "verify_empty_publications_search": lambda app, _p, _a, _f, _e: app.verify_empty_publications_search(),
            "write_publication_results": lambda app, _p, _a, _f, _e: app.write_publication_results(),
        },
    )
)
