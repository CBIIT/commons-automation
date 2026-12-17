"""INS expected data: Programs TSVs, DataSetsTab.zip, and Datasets Explore UI scrape."""
from __future__ import annotations

import json
import sqlite3
import time
import zipfile
from pathlib import Path
from typing import TYPE_CHECKING, Dict, List, Optional

import pandas as pd

from Commons import action_log
from Commons.db_source import Table, format_db_cell
from Commons.query_reader import QueryFile
from Commons.settings import ROOT
from Commons.tab_setting import apply_tab_row_limit
from Commons.tsv_source import (
    DATE_ZIP_PATTERN,
    TsvSourceBackend,
    date_release_folders,
    frames_to_sqlite,
    is_date_folder,
    merge_all_tsv_versions,
    tsv_tab_query_label,
)

if TYPE_CHECKING:
    from Commons.browser_actions import Ui
    from Commons.object_repository import ObjectRepository

INS_DEFAULT_TSV_ROOT = "InputFiles/INS"

# ---------------------------------------------------------------------------
# INS Programs node files
# ---------------------------------------------------------------------------

INS_NODE_INDEX: Dict[str, str] = {
    "program": "program_id",
    "project": "project_id",
    "grant": "grant_id",
    "publication": "pmid",
}

INS_NODE_TABLE: Dict[str, str] = {
    "program": "df_program",
    "project": "df_project",
    "grant": "df_grant",
    "publication": "df_publication",
}

# ---------------------------------------------------------------------------
# INS DataSets node files (DataSetsTab.zip)
# ---------------------------------------------------------------------------

INS_DATASET_TABLE: Dict[str, str] = {
    "cedcd_datasets": "df_cedcd",
    "dbgap_datasets": "df_dbgap",
    "geo_datasets": "df_geo",
    "crdc_datasets": "df_crdc",
    "ctd2_network_datasets": "df_ctd2_network",
    "dataverse_datasets": "df_dataverse",
    "dceg_cohorts_datasets": "df_dceg_cohorts",
    "dctd_datasets": "df_dctd",
    "dryad_datasets": "df_dryad",
    "gdc_datasets": "df_gdc",
    "mendeley_data_datasets": "df_mendeley_data",
    "nccr_data_platform_datasets": "df_nccr_data_platform",
    "nih_figshare_datasets": "df_nih_figshare",
    "sra_datasets": "df_sra",
    "tcia_datasets": "df_tcia",
    "vivli_datasets": "df_vivli",
    "zenodo_datasets": "df_zenodo",
}
INS_DATASET_INDEX = dict.fromkeys(INS_DATASET_TABLE, "dataset_source_id")
INS_DATASET_FILE_ALIASES = {
    "ctd2_datasets": "ctd2_network_datasets",
    "dceg_datasets": "dceg_cohorts_datasets",
    "figshare_datasets": "nih_figshare_datasets",
    "mendeley_datasets": "mendeley_data_datasets",
    "nccr_datasets": "nccr_data_platform_datasets",
}
INS_DATASET_SEARCH_COLUMNS = ("dataset_source_id", "dataset_title", "primary_disease", "sample_count")

INS_DATASETS_UI_HEADER: tuple[str, ...] = (
    "Title",
    "Source ID",
    "Primary Disease",
    "Sample Count",
)


def ins_program_node_for_filename(file_name: str) -> Optional[str]:
    """Match program / project / grant / publication TSV filenames."""
    stem = Path(file_name).stem.lower()
    for node in sorted(INS_NODE_INDEX, key=len, reverse=True):
        if node in stem:
            return node
    return None


def ins_dataset_node_for_filename(file_name: str) -> Optional[str]:
    """Match repository metadata files, including curated names in the INS bundle."""
    stem = Path(file_name).stem.lower()
    for node in sorted(INS_DATASET_INDEX, key=len, reverse=True):
        if node in stem:
            return node
    for alias, node in INS_DATASET_FILE_ALIASES.items():
        if alias in stem:
            return node
    return None


def _folder_has_dataset_tsvs(folder: Path) -> bool:
    for file_path in folder.iterdir():
        if not file_path.is_file():
            continue
        if file_path.suffix.lower() not in (".tsv", ".txt"):
            continue
        if ins_dataset_node_for_filename(file_path.name) is not None:
            return True
    return False


def ins_dataset_release_folders(tsv_root: Path) -> List[Path]:
    """Flat TSVs under DataSetsTab/ (same bundle pattern as Programs/)."""
    bundle = tsv_root / "DataSetsTab"
    if bundle.is_dir():
        if _folder_has_dataset_tsvs(bundle):
            return [bundle]
        for child in sorted(bundle.iterdir()):
            if not child.is_dir() or child.name.startswith("."):
                continue
            if _folder_has_dataset_tsvs(child):
                return [child]
    # Legacy: dataset TSVs under INS/YYYY-MM-DD/ from an older zip extractor.
    for version in date_release_folders(tsv_root):
        if version.parent == tsv_root and _folder_has_dataset_tsvs(version):
            return [version]
    return []


def _zip_member_target(tsv_root: Path, zip_path: Path, member: str) -> Optional[Path]:
    if member.startswith("__MACOSX") or member.endswith("/"):
        return None
    parts = Path(member).parts
    if not parts or not parts[-1].lower().endswith(".tsv"):
        return None
    file_name = parts[-1]
    bundle_name = zip_path.stem
    # Programs.zip → Programs/*.tsv; DataSetsTab.zip → DataSetsTab/*.tsv (ignore date subfolders in zip).
    if parts[0] == bundle_name:
        return tsv_root / bundle_name / file_name
    if DATE_ZIP_PATTERN.match(zip_path.name):
        return tsv_root / bundle_name / file_name
    for i, part in enumerate(parts[:-1]):
        if is_date_folder(part):
            return tsv_root.joinpath(*parts[: i + 1], file_name)
    if len(parts) >= 2:
        return tsv_root.joinpath(*parts)
    return None


def ensure_ins_zips_extracted(tsv_root: Path) -> None:
    """Extract missing .tsv from Programs.zip, DataSetsTab.zip, etc."""
    for zip_path in sorted(tsv_root.glob("*.zip")):
        if not zip_path.is_file():
            continue
        wrote = False
        with zipfile.ZipFile(zip_path) as zf:
            for member in zf.namelist():
                target = _zip_member_target(tsv_root, zip_path, member)
                if target is None or target.exists():
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(zf.read(member))
                wrote = True
        if wrote:
            action_log.say(f"INS TSV extracted from {zip_path.name}")


def _ins_programs_loaded_log(version: str) -> None:
    action_log.say(f"INS Programs TSV loaded for release: {version}")


def _ins_datasets_loaded_log(version: str) -> None:
    action_log.say(f"INS DataSets TSV loaded for release: {version}")


def ins_program_bundle_folders(tsv_root: Path) -> List[Path]:
    """Top-level dirs (not YYYY-MM-DD) that contain Programs node TSVs."""
    bundles: List[Path] = []
    for child in tsv_root.iterdir():
        if not child.is_dir() or child.name.startswith("."):
            continue
        if is_date_folder(child.name):
            continue
        for file_path in child.iterdir():
            if not file_path.is_file():
                continue
            if file_path.suffix.lower() not in (".tsv", ".txt"):
                continue
            if ins_program_node_for_filename(file_path.name) is not None:
                bundles.append(child)
                break
    bundles.sort(key=lambda path: path.name)
    return bundles


def ins_program_release_folders(tsv_root: Path) -> List[Path]:
    versions = date_release_folders(tsv_root)
    seen = {path.resolve() for path in versions}
    for bundle in ins_program_bundle_folders(tsv_root):
        resolved = bundle.resolve()
        if resolved not in seen:
            versions.append(bundle)
            seen.add(resolved)
    return versions if versions else [tsv_root]


def _validate_ins_program_frames(frames: Dict[str, pd.DataFrame], tsv_root: Path) -> None:
    if all(frames[node].empty for node in INS_NODE_INDEX):
        raise RuntimeError(
            f"No INS Programs TSV loaded under {tsv_root}. "
            "Expected InputFiles/INS/YYYY-MM-DD/*.tsv or Programs.zip (auto-extracted)."
        )
    if "cancer_type" not in frames["program"].columns:
        raise RuntimeError(
            f"INS program TSV missing cancer_type column (loaded columns: {list(frames['program'].columns)}). "
            "Re-extract Programs.zip or refresh program.tsv from ins-data."
        )


def resolve_ins_tsv_root(tsv_root: str) -> Path:
    root = Path(tsv_root) if tsv_root else ROOT / INS_DEFAULT_TSV_ROOT
    if not root.is_absolute():
        root = ROOT / root
    return root


def load_ins_program_frames(tsv_root: Path) -> Dict[str, pd.DataFrame]:
    """Load and merge INS Programs explore TSVs (program, project, grant, publication)."""
    if not tsv_root.is_dir():
        raise RuntimeError(
            f"INS TSV folder not found: {tsv_root}. "
            "Copy InputFiles/INS/<date>/ or add Programs.zip beside TC*.xlsx."
        )
    ensure_ins_zips_extracted(tsv_root)
    versions = ins_program_release_folders(tsv_root)
    frames = merge_all_tsv_versions(
        tsv_root,
        versions,
        INS_NODE_INDEX,
        ins_program_node_for_filename,
        _ins_programs_loaded_log,
    )
    _validate_ins_program_frames(frames, tsv_root)
    return frames


def load_ins_dataset_frames(tsv_root: Path) -> Dict[str, pd.DataFrame]:
    """Load and merge INS Datasets TSVs by repository."""
    if not tsv_root.is_dir():
        raise RuntimeError(
            f"INS TSV folder not found: {tsv_root}. Add InputFiles/INS/DataSetsTab.zip."
        )
    ensure_ins_zips_extracted(tsv_root)
    versions = ins_dataset_release_folders(tsv_root)
    if not versions:
        raise RuntimeError(
            f"No INS dataset TSV files under {tsv_root / 'DataSetsTab'}. "
            "Extract DataSetsTab.zip (flat *.tsv like Programs.zip)."
        )
    frames = merge_all_tsv_versions(
        tsv_root,
        versions,
        INS_DATASET_INDEX,
        ins_dataset_node_for_filename,
        _ins_datasets_loaded_log,
    )
    if all(frames[node].empty for node in INS_DATASET_INDEX):
        raise RuntimeError(
            f"No INS dataset TSV files loaded from {tsv_root / 'DataSetsTab'}. "
            "Expected repository metadata files named <repository>_datasets.tsv."
        )
    return frames


# ---------------------------------------------------------------------------
# INS DataSets — UI card table
# ---------------------------------------------------------------------------


_DATASET_PAGE_SIZE = 100

# Read the range and every card field in one browser evaluation. Separate
# locator calls can otherwise read different React renders of the same card.
_DATASET_PAGE_SNAPSHOT_JS = r"""() => {
    const counter = document.querySelector('#total_records_count');
    const rangeText = counter?.parentElement.innerText || '';
    const range = rangeText.replace(/,/g, '').match(/(\d+)\s*-\s*(\d+)\s*OF\s*(\d+)/i);
    const pageSize = document.querySelector('.dropdown button')?.innerText.trim();
    const titles = document.querySelectorAll('[data-testid="dataset-title-link"]');
    return {
        range: rangeText,
        start: range ? Number(range[1]) : null,
        end: range ? Number(range[2]) : null,
        total: range ? Number(range[3]) : null,
        page_size: Number(pageSize) || null,
        records: Array.from(titles).map(title => {
            const card = title.closest('div.container');
            const text = selector => card?.querySelector(selector)?.innerText.trim() || '';
            return {
                id: title.getAttribute('href'),
                row: [title.innerText.trim(), text('.resultSubTitle a[href], .resultSubTitle span.link'),
                      text('[data-testid="primary-disease"]'), text('[data-testid="sample-count"]')]
            };
        })
    };
}"""

def _dataset_page_ready(page: dict, expected: dict) -> bool:
    """The counter, card count and first identity must describe the same page."""
    total = page["total"]
    if total is None or page["page_size"] != expected["pageSize"]:
        return False
    if expected["total"] is not None and total != expected["total"]:
        return False
    start = expected["start"] if total else 0
    end = min(start + expected["pageSize"] - 1, total) if total else 0
    records = page["records"]
    if (page["start"], page["end"]) != (start, end) or len(records) != (end - start + 1 if total else 0):
        return False
    if any(not record["id"] or not record["row"][0] or not record["row"][1] for record in records):
        return False
    return not expected["previousFirst"] or records[0]["id"] != expected["previousFirst"]


def _wait_dataset_page(ui: "Ui", expected: dict) -> dict:
    """Poll complete DOM snapshots until ready, returning the exact snapshot checked."""
    deadline = time.monotonic() + ui.timeout_ms / 1000
    while True:
        page = ui.page.evaluate(_DATASET_PAGE_SNAPSHOT_JS)
        if _dataset_page_ready(page, expected):
            return page
        if time.monotonic() >= deadline:
            raise TimeoutError(
                f"INS Datasets page starting at {expected['start']} did not finish loading: "
                f"observed range={page['range']!r}, cards={len(page['records'])}, "
                f"page size={page['page_size']}."
            )
        # This is a bounded readiness poll, not an assumed network/load delay.
        ui.page.wait_for_timeout(100)


def _validate_dataset_page(page: dict, seen_ids: dict) -> None:
    """Reject repeated dataset cards instead of hiding them by deduplicating rows."""
    current_ids = set()
    for record in page["records"]:
        dataset_id = record["id"]
        if dataset_id in current_ids or dataset_id in seen_ids:
            previous = seen_ids.get(dataset_id, page["range"])
            raise AssertionError(
                f"Repeated INS dataset {record['row'][1]} ({dataset_id}) in range {page['range']}; "
                f"previously read in {previous}. Possible stale or overlapping pages."
            )
        current_ids.add(dataset_id)
    for dataset_id in current_ids:
        seen_ids[dataset_id] = page["range"]


def read_ins_datasets_page_table(
    ui: "Ui", repo: "ObjectRepository", diagnostics_path: Optional[Path] = None,
) -> Table:
    """Read complete, non-overlapping pages even when CI renders more slowly."""
    rows: List[List[str]] = []
    seen_ids: dict = {}
    diagnostics = {"reader": "atomic-pages-v1", "url": ui.page.url, "pages": []}
    action_log.ui_action("INS Datasets reader: atomic page snapshots (v1).")
    try:
        ui.click(repo.xpath("DataSets/RowsPerPage-Dd"), repo_key="DataSets/RowsPerPage-Dd")
        ui.click(repo.xpath("DataSets/RowPerPaDd-Value"), repo_key="DataSets/RowPerPaDd-Value")
        expected = {"start": 1, "pageSize": _DATASET_PAGE_SIZE, "total": None, "previousFirst": None}
        while True:
            # Return the ready snapshot itself. Reading the DOM again after the
            # wait would introduce another opportunity to mix page generations.
            page = _wait_dataset_page(ui, expected)
            diagnostics["pages"].append(page)
            _validate_dataset_page(page, seen_ids)
            rows.extend(record["row"] for record in page["records"])
            action_log.say(f"INS Datasets collected {page['range']} ({len(rows)} rows so far)")
            if page["end"] == page["total"]:
                break

            next_button = ui.loc(repo.xpath("DataSets/Next-Btn")).first
            if next_button.count() == 0 or "disabled" in (next_button.get_attribute("class") or "").split():
                raise AssertionError(f"INS Next page is unavailable at {page['range']} before all records were read")
            expected = {"start": page["end"] + 1, "pageSize": _DATASET_PAGE_SIZE,
                        "total": page["total"], "previousFirst": page["records"][0]["id"]}
            ui.click(repo.xpath("DataSets/Next-Btn"), repo_key="DataSets/Next-Btn")
        diagnostics["collected_rows"] = len(rows)
        diagnostics["unique_dataset_ids"] = len(seen_ids)
        return Table(header=list(INS_DATASETS_UI_HEADER), rows=rows)
    except Exception as error:
        diagnostics["error"] = str(error)
        try:
            diagnostics["last_observed_page"] = ui.page.evaluate(_DATASET_PAGE_SNAPSHOT_JS)
        except Exception as capture_error:
            diagnostics["capture_error"] = str(capture_error)
        raise
    finally:
        if diagnostics_path is not None:
            diagnostics_path.parent.mkdir(parents=True, exist_ok=True)
            diagnostics_path.write_text(json.dumps(diagnostics, indent=2), encoding="utf-8")


class InsTsvSource(TsvSourceBackend):
    """Run TabQuery / StatQuery SQL from Excel against merged INS TSV snapshots."""

    def __init__(self, tsv_root: str = "", tab_row_limit: Optional[int] = None):
        self._tsv_root = resolve_ins_tsv_root(tsv_root)
        self._tab_row_limit = tab_row_limit
        self._programs_conn: Optional[sqlite3.Connection] = None
        self._datasets_conn: Optional[sqlite3.Connection] = None
        self._logged_programs = False

    def _ensure_programs_sqlite(self) -> sqlite3.Connection:
        if self._programs_conn is None:
            frames = load_ins_program_frames(self._tsv_root)
            self._programs_conn = frames_to_sqlite(frames, INS_NODE_INDEX, INS_NODE_TABLE)
            if not self._logged_programs:
                action_log.say(f"INS Programs TSV expected data loaded from {self._tsv_root}")
                self._logged_programs = True
        return self._programs_conn

    def _ensure_datasets_sqlite(self) -> sqlite3.Connection:
        if self._datasets_conn is None:
            frames = load_ins_dataset_frames(self._tsv_root)
            # Some repositories omit sample counts. Keep those cells NULL in both queries.
            for node, frame in frames.items():
                if not frame.empty and "sample_count" not in frame:
                    frames[node] = frame.assign(sample_count=None)
            # Primary Disease filters span repositories.
            all_datasets = pd.concat(
                [
                    frame.reset_index()[list(INS_DATASET_SEARCH_COLUMNS)].astype({"sample_count": "string"})
                    for frame in frames.values() if not frame.empty
                ],
                ignore_index=True,
            )
            connection = frames_to_sqlite(frames, INS_DATASET_INDEX, INS_DATASET_TABLE)
            try:
                all_datasets.to_sql("df_datasets", connection, index=False)
            except Exception:
                connection.close()
                raise
            self._datasets_conn = connection
            action_log.say(
                f"INS DataSets TSV expected data loaded from {self._tsv_root / 'DataSetsTab'}"
            )
        return self._datasets_conn

    def run_sql_as_table(self, sql: str, query_label: str = "tab query from tsv") -> Table:
        action_log.memgraph_query(query_label, sql)
        conn = self._ensure_programs_sqlite()
        cur = conn.execute(sql)
        header = [col[0] for col in cur.description] if cur.description else []
        rows = [[format_db_cell(value) for value in row] for row in cur.fetchall()]
        table = Table(header=header, rows=rows)
        action_log.memgraph_db_table(table.header, table.rows)
        return table

    def fetch_tab_table(
        self,
        query_file: QueryFile,
        tab_key: str,
        tab_display_name: Optional[str] = None,
        apply_row_limit: bool = True,
    ) -> Table:
        raw = query_file.query_for_tab(tab_key)
        sql = apply_tab_row_limit(raw, self._tab_row_limit) if apply_row_limit else raw
        return self.run_sql_as_table(sql, tsv_tab_query_label(tab_key, tab_display_name))

    def fetch_stat_bar_table(self, query_file: QueryFile) -> Table:
        if not query_file.stat_bar_query:
            raise ValueError(f"{query_file.path.name} has no StatQuery")
        return self.run_sql_as_table(query_file.stat_bar_query, "Stat bar query from tsv")

    def fetch_ins_datasets_table(self, query_file: QueryFile) -> Table:
        sql = query_file.query_for_tab("DatasetsTab")
        action_log.memgraph_query("INS DataSets tab query from tsv", sql)
        conn = self._ensure_datasets_sqlite()
        cur = conn.execute(sql, query_file.parameters)
        header = [col[0] for col in cur.description] if cur.description else []
        rows = [[format_db_cell(value) for value in row] for row in cur.fetchall()]
        table = Table(header=header, rows=rows)
        action_log.memgraph_db_table(table.header, table.rows)
        return table

    def close_connection(self) -> None:
        if self._programs_conn is not None:
            self._programs_conn.close()
            self._programs_conn = None
        if self._datasets_conn is not None:
            self._datasets_conn.close()
            self._datasets_conn = None

    def close(self) -> None:
        self.close_connection()
