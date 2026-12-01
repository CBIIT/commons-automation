"""PSDC expected data from study ZIPs or extracted InputFiles/PSDC/<STUDY> folders."""
from __future__ import annotations

import os
import re
import sqlite3
import tempfile
from pathlib import Path
from typing import Optional
from zipfile import ZipFile

import pandas as pd

from Commons import action_log
from Commons.db_source import Table, format_db_cell
from Commons.query_reader import QueryFile
from Commons.settings import ROOT
from Commons.tab_setting import apply_tab_row_limit
from Commons.tsv_source import TsvSourceBackend, date_release_folders, is_date_folder, tsv_tab_query_label


# These keys come from the PSDC loading templates, rather than CTDC's schema.
PSDC_NODE_INDEX = {
    "study": "study_short_name",
    "participant": "participant_id",
    "data_collection": "data_collection_record_id",
    "study_country": "study_country_record_id",
    "study_state_province_territory": "study_state_record_id",
    "study_personnel": "study_personnel_record_id",
    "publication": "publication_record_id",
    "associated_link": "associated_link_record_id",
    "file": "data_file_name",
}
PSDC_NODE_TABLE = {node: f"df_{node}" for node in PSDC_NODE_INDEX}


def ensure_psdc_zips_extracted(tsv_root: Path) -> None:
    """Extract missing files into the ZIP's named folder, preserving its contents."""
    for archive in sorted(tsv_root.glob("*.zip")):
        folder = tsv_root / archive.stem
        wrote = False
        # Finder archives may contain UTF-8 filenames without the ZIP UTF-8 flag.
        try:
            bundle = ZipFile(archive, metadata_encoding="utf-8")
        except UnicodeDecodeError:
            bundle = ZipFile(archive)
        with bundle:
            for member in bundle.infolist():
                parts = Path(member.filename).parts
                if Path(member.filename).is_absolute() or ".." in parts:
                    raise ValueError(f"Invalid PSDC ZIP path: {member.filename}")
                if member.is_dir() or not parts or any(
                    part.startswith(".") or part == "__MACOSX" for part in parts
                ):
                    continue
                # PBCS.zip already contains PBCS/...; avoid PBCS/PBCS/....
                relative = Path(*parts[1:]) if parts[0] == archive.stem else Path(*parts)
                target = folder / relative
                if not target.resolve().is_relative_to(folder.resolve()):
                    raise ValueError(f"Invalid PSDC ZIP path: {member.filename}")
                if target.exists():
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                # Publish complete files atomically when parallel tests initialize data.
                with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as temp:
                    temporary = Path(temp.name)
                    try:
                        temp.write(bundle.read(member))
                    except BaseException:
                        temporary.unlink()
                        raise
                try:
                    os.link(temporary, target)
                    wrote = True
                except FileExistsError:
                    pass
                finally:
                    temporary.unlink()
        if wrote:
            action_log.say(f"PSDC files extracted from {archive.name} into {folder.name}/")


def _psdc_source_files(folder: Path) -> list[Path]:
    """Read current data exports, excluding archive metadata and superseded copies."""
    files = [
        path for path in sorted(folder.rglob("*"))
        if path.is_file() and path.suffix.lower() in (".tsv", ".txt")
        and not any(part.startswith(".") or part == "__MACOSX"
                    or "superseded" in part.lower() for part in path.relative_to(folder).parts)
    ]
    # The supplied PLCO bundle includes both February and final March participant exports.
    if any(path.name == "PLCO_participant_data_20260305_final_151383_records.txt" for path in files):
        files = [path for path in files if path.name != "5PLCO_participant_data_uberon_02262026_valid.txt"]
    return files


def psdc_node_for_filename(file_name: str) -> Optional[str]:
    """Recognize template names, including study.tsv.txt and transfer manifests."""
    name = Path(file_name).name.lower()
    if "file_transfer_manifest" in name:
        return "file"
    for node in sorted(PSDC_NODE_INDEX, key=len, reverse=True):
        if re.search(rf"(^|[\s_.-]){node}([\s_.-]|$)", name):
            return node
    return None


def load_psdc_merged_frames(tsv_root: Path) -> dict[str, pd.DataFrame]:
    """Load named study bundles, preserving study-scoped participant and file IDs.

    Existing dated releases remain supported for older local datasets.
    """
    tsv_root = Path(tsv_root)
    if not tsv_root.is_dir():
        raise RuntimeError(f"PSDC TSV folder not found: {tsv_root}")
    ensure_psdc_zips_extracted(tsv_root)
    versions = date_release_folders(tsv_root)
    studies = {version.parent.name for version in versions}
    versions.extend(folder for folder in sorted(tsv_root.iterdir())
                    if folder.is_dir() and not folder.name.startswith(".")
                    and not is_date_folder(folder.name) and folder.name not in studies
                    and _psdc_source_files(folder))
    if not versions:
        raise RuntimeError(
            f"No PSDC source data under {tsv_root}. "
            "Add <STUDY>.zip or extracted TSV/TXT files under <STUDY>/."
        )
    frames = {}
    for version in versions:
        study = version.parent.name if is_date_folder(version.name) else version.name
        seen = set()
        for path in _psdc_source_files(version):
            node = psdc_node_for_filename(path.name)
            if node is None:
                raise ValueError(f"Unrecognized PSDC node file: {path}")
            try:
                df = pd.read_csv(path, sep="\t", dtype=str, keep_default_na=False, encoding="utf-8-sig")
            except UnicodeDecodeError:
                # Publication exports in the supplied PBCS/PLCO bundles use Windows text encoding.
                df = pd.read_csv(path, sep="\t", dtype=str, keep_default_na=False, encoding="cp1252")
            df.columns = df.columns.str.strip()
            key = PSDC_NODE_INDEX[node]
            if key not in df.columns:
                raise ValueError(f"PSDC {path.name} is missing key column {key!r}")
            if df[key].str.strip().eq("").any():
                raise ValueError(f"PSDC {path.name} contains blank {key} values")
            if node == "study":
                keys = [key]
                if not df[key].eq(study).all():
                    raise ValueError(f"PSDC study values in {path} must match folder {study!r}")
            else:
                # The NLST participant export omits the study relationship.
                relationship = "study.study_short_name"
                if relationship not in df.columns:
                    df[relationship] = study
                df[relationship] = df[relationship].replace("", study)
                if not df[relationship].eq(study).all():
                    raise ValueError(f"PSDC study values in {path} must match folder {study!r}")
                keys = [relationship, key]
            if df.duplicated(keys).any():
                raise ValueError(f"Duplicate PSDC {node} keys in {path}")
            # Reject overlapping source files within a release; don't let an old
            # export silently overwrite another export of the same records.
            identities = {(node, tuple(row)) for row in df[keys].itertuples(index=False, name=None)}
            if seen.intersection(identities):
                raise ValueError(f"Overlapping PSDC {node} files in release {version}")
            seen.update(identities)
            if node in frames:
                df = pd.concat([frames[node], df], ignore_index=True).drop_duplicates(keys, keep="last")
            frames[node] = df
        action_log.say(f"PSDC TSV loaded from: {version.relative_to(tsv_root)}")
    if "study" not in frames or frames["study"].empty:
        raise ValueError("PSDC releases must include a nonempty study TSV")
    return frames


class PsdcTsvSource(TsvSourceBackend):
    """Run the same Excel TabQuery / StatQuery flow used by CTDC."""

    def __init__(self, tsv_root: str = "", tab_row_limit: Optional[int] = None):
        root = Path(tsv_root or "InputFiles/PSDC")
        self._tsv_root = root if root.is_absolute() else ROOT / root
        self._tab_row_limit = tab_row_limit
        self._conn = None

    def _ensure_sqlite(self) -> sqlite3.Connection:
        if self._conn is None:
            frames = load_psdc_merged_frames(self._tsv_root)
            conn = sqlite3.connect(":memory:")
            try:
                for node, frame in frames.items():
                    frame.to_sql(PSDC_NODE_TABLE[node], conn, index=False, if_exists="replace")
            except Exception:
                conn.close()
                raise
            self._conn = conn
        return self._conn

    def run_sql_as_table(self, sql: str, query_label: str = "tab query from tsv") -> Table:
        action_log.memgraph_query(query_label, sql)
        cur = self._ensure_sqlite().execute(sql)
        table = Table(
            header=[column[0] for column in cur.description] if cur.description else [],
            rows=[[format_db_cell(value) for value in row] for row in cur.fetchall()],
        )
        action_log.memgraph_db_table(table.header, table.rows)
        return table

    def fetch_tab_table(self, query_file: QueryFile, tab_key: str,
                        tab_display_name: Optional[str] = None, apply_row_limit: bool = True) -> Table:
        sql = query_file.query_for_tab(tab_key)
        if apply_row_limit:
            sql = apply_tab_row_limit(sql, self._tab_row_limit)
        return self.run_sql_as_table(sql, tsv_tab_query_label(tab_key, tab_display_name))

    def fetch_stat_bar_table(self, query_file: QueryFile) -> Table:
        if not query_file.stat_bar_query:
            raise ValueError(f"{query_file.path.name} has no StatQuery")
        return self.run_sql_as_table(query_file.stat_bar_query, "Stat bar query from tsv")

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None
