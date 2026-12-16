"""
Static marketing/info pages: compare UI text and links to InputFiles/<app>/*_StaticData.xlsx.
Each sheet (e.g. HomePage) lists object names, expected copy, and optional link URLs.
For objects whose name contains Link, URLs can use an explicit {env} placeholder
or the existing QA hostname convention.
An optional verificationAttribute column selects an element attribute instead of its text.
"""
import re
from pathlib import Path
from typing import List, TYPE_CHECKING
from urllib.parse import urlparse

import openpyxl

from Commons import action_log, excel_writer
from Commons.object_repository import LocatorNotFound
from Commons.settings import input_dir

if TYPE_CHECKING:
    from Commons.base_app import BaseApp


# ---------------------------------------------------------------------------
# Text / URL normalization
# ---------------------------------------------------------------------------


def _normalize_text(text: str) -> str:
    """Collapse newlines, non-breaking spaces, and curly quotes (UI inner_text vs Excel)."""
    text = text or ""
    text = text.replace("\u00a0", " ").replace("\u202f", " ").replace("\u200b", "")
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    text = re.sub(r"\r?\n", " ", text)
    text = re.sub(r" +", " ", text)
    return text.strip()


def _normalize_href(href: str) -> str:
    return (href or "").replace("%20", " ").strip()


def _hash_route(href: str) -> str:
    """'#/support' from either '#/support' or 'https://host/#/support'."""
    if "#/" in href:
        return "#/" + href.split("#/", 1)[1]
    return ""


def _is_site_path(href: str) -> bool:
    """True for same-site paths like /about (not //cdn or a full URL)."""
    return href.startswith("/") and not href.startswith("//")


def _url_path(href: str) -> str:
    parsed = urlparse(href)
    path = parsed.path or "/"
    if parsed.query:
        path = f"{path}?{parsed.query}"
    return path.rstrip("/") or "/"


def _path_matches_absolute(maybe_path: str, maybe_abs: str) -> bool:
    """'/about' matches 'https://host/about'. Do not treat '/' as every homepage."""
    if not _is_site_path(maybe_path) or not maybe_abs.startswith("http"):
        return False
    path = _url_path(maybe_path)
    if path == "/":
        return False
    return path == _url_path(maybe_abs)


def _hrefs_match(got: str, want: str) -> bool:
    """True if hrefs are the same after trim, trailing slash, hash routes, or path vs full URL."""
    got = _normalize_href(got)
    want = _normalize_href(want)
    if got == want:
        return True
    if got.rstrip("/") == want.rstrip("/"):
        return True
    got_hash, want_hash = _hash_route(got), _hash_route(want)
    if got_hash and want_hash and got_hash == want_hash:
        return True
    if _path_matches_absolute(got, want) or _path_matches_absolute(want, got):
        return True
    return False


def _link_href_for_env(expected_href: str, env: str) -> str:
    """Resolve the workbook link for the current UI environment."""
    if "{env}" in expected_href:
        return expected_href.replace("{env}", env)
    if env == "qa":
        return expected_href
    if env == "stage":
        return expected_href.replace("-qa", "-stage")
    return expected_href.replace("-qa", "")  # prod


# ---------------------------------------------------------------------------
# Static page verification (called from BaseApp.verify_static_data)
# ---------------------------------------------------------------------------


def verify_static_page(app: "BaseApp", sheet_name: str) -> List[str]:
    """Check one Excel sheet against Static/<sheet_name>/ locators; return failure messages (empty = pass)."""
    path = Path(input_dir(app.NAME)) / app.STATIC_DATA_EXCEL
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    if sheet_name not in wb.sheetnames:
        raise KeyError(f"Sheet '{sheet_name}' not in {path.name}. Sheets: {wb.sheetnames}")
    rows = list(wb[sheet_name].iter_rows(values_only=True))
    header = rows.pop(0) if rows else ()
    attribute_column = next((i for i, name in enumerate(header) if name == "verificationAttribute"), None)
    wb.close()

    problems: List[str] = []
    out_rows: List[list] = []
    for row in rows:
        if not row or not row[0]:
            continue
        obj = str(row[0]).strip()
        expected_text = _normalize_text(str(row[1]) if len(row) > 1 and row[1] is not None else "")
        expected_url = str(row[2]).strip() if len(row) > 2 and row[2] else ""
        attribute = (str(row[attribute_column]).strip()
                     if attribute_column is not None and len(row) > attribute_column and row[attribute_column] else "")
        actual = None
        got = None
        want = _link_href_for_env(expected_url, app.settings.env) if "Link" in obj else None
        ok = False
        try:
            xp = app.repo.xpath(f"Static/{sheet_name}/{obj}")
            el = app.ui.loc(xp).first
            el.wait_for(state="visible", timeout=10000)
            # Embedded content has no element text. A workbook can explicitly
            # select an attribute (for example an iframe's title or source).
            actual = _normalize_text((el.get_attribute(attribute) or "") if attribute else el.inner_text())
            text_ok = actual == expected_text
            if not text_ok:
                problems.append(f"{obj}: text is '{actual}', expected '{expected_text}'")
            url_ok = True
            if "Link" in obj:
                got = el.get_attribute("href") or ""
                url_ok = _hrefs_match(got, want)
                if not url_ok:
                    problems.append(f"{obj}: link is '{got}', expected '{want}'")
            ok = text_ok and url_ok
        except LocatorNotFound as e:
            problems.append(f"{obj}: {e}")
        except Exception as e:
            problems.append(f"{obj}: element not found or not visible ({type(e).__name__})")

        # Show each comparison live, including passing checks under pytest capture.
        with action_log.pytest_table_output_live():
            print(f"[Static] {sheet_name}/{obj}", flush=True)
            print(f"  Expected text: {expected_text}", flush=True)
            print(f"  Actual text:   {actual if actual is not None else '<not available>'}", flush=True)
            if want is not None:
                print(f"  Expected URL:  {want}", flush=True)
                print(f"  Actual URL:    {got if got is not None else '<not available>'}", flush=True)
            print(f"  Result: {'PASSED' if ok else 'FAILED'}", flush=True)
        out_rows.append([obj, expected_text, want if want is not None else expected_url, str(ok).lower()])

    excel_writer.write_sheet(
        app.output_dir / f"Output_{app.STATIC_DATA_EXCEL}",
        sheet_name,
        ["Object", "Expected text", "Expected URL", "Passed"],
        out_rows,
    )
    return problems
