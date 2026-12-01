"""PSDC release merging and SQL integration without a browser or live data."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from zipfile import ZipFile

import pytest

from Commons.apps.psdc.tsv_source import (
    PsdcTsvSource, ensure_psdc_zips_extracted, load_psdc_merged_frames, psdc_node_for_filename,
)
from Commons.query_reader import QueryFile
from Commons.tsv_source import TsvSource

pytestmark = pytest.mark.unit


def _release(root, study, date, participants):
    folder = root / study / date
    folder.mkdir(parents=True)
    (folder / "study.tsv.txt").write_text(f"study_short_name\tstudy_name\n{study}\tStudy {study}\n")
    (folder / "participant.tsv").write_text("participant_id\trace\n" + participants)
    return folder


def test_merge_keeps_study_scoped_ids_and_latest_release(tmp_path):
    _release(tmp_path, "NLST", "2026-01-01", "001\tUnknown\n002\tWhite\n")
    _release(tmp_path, "NLST", "2026-02-01", "001\tAsian\n")
    _release(tmp_path, "PBCS", "2026-01-01", "001\tWhite\n")
    frame = load_psdc_merged_frames(tmp_path)["participant"]
    actual = frame.set_index(["study.study_short_name", "participant_id"])["race"].to_dict()
    assert actual == {("NLST", "001"): "Asian", ("NLST", "002"): "White", ("PBCS", "001"): "White"}


def test_overlapping_release_files_are_rejected(tmp_path):
    folder = _release(tmp_path, "NLST", "2026-01-01", "001\tWhite\n")
    (folder / "old_participant.txt").write_text("participant_id\trace\n001\tAsian\n")
    with pytest.raises(ValueError, match="Overlapping PSDC participant"):
        load_psdc_merged_frames(tmp_path)


def test_missing_data_and_missing_key_have_clear_errors(tmp_path):
    with pytest.raises(RuntimeError, match="No PSDC source data"):
        load_psdc_merged_frames(tmp_path)
    folder = _release(tmp_path, "NLST", "2026-01-01", "001\tWhite\n")
    (folder / "participant.tsv").write_text("wrong_id\trace\n001\tWhite\n")
    with pytest.raises(ValueError, match="missing key column 'participant_id'"):
        load_psdc_merged_frames(tmp_path)


@pytest.mark.parametrize("prefix", ["PBCS/", ""])
def test_zip_loads_without_dates_and_reuses_existing_files(tmp_path, prefix):
    with ZipFile(tmp_path / "PBCS.zip", "w") as archive:
        archive.writestr(prefix + "Data Loading Files/study.tsv", "study_short_name\nPBCS\n")
        archive.writestr(prefix + "Data Loading Files/participant.tsv", "participant_id\trace\n001\tWhite\n")
        archive.writestr("__MACOSX/._study.tsv", "metadata")
        archive.writestr(prefix + ".DS_Store", "metadata")
    assert len(load_psdc_merged_frames(tmp_path)["participant"]) == 1
    participant = tmp_path / "PBCS/Data Loading Files/participant.tsv"
    participant.write_text("participant_id\trace\n001\tAsian\n")
    before = participant.stat().st_mtime_ns
    # Repair a partially extracted folder without overwriting local data.
    (participant.parent / "study.tsv").unlink()
    frames = load_psdc_merged_frames(tmp_path)
    assert frames["participant"]["race"].tolist() == ["Asian"]
    assert participant.stat().st_mtime_ns == before
    assert (participant.parent / "study.tsv").exists()
    assert not (tmp_path / "PBCS/PBCS").exists()
    assert not (tmp_path / "__MACOSX").exists()


def test_extracted_study_folder_needs_no_zip_or_date(tmp_path):
    folder = tmp_path / "NLST"
    folder.mkdir()
    (folder / "study.tsv").write_text("study_short_name\nNLST\n")
    (folder / "publication.tsv").write_bytes("publication_record_id\tauthor\n1\tGarcía\n".encode("cp1252"))
    frames = load_psdc_merged_frames(tmp_path)
    assert frames["study"]["study_short_name"].tolist() == ["NLST"]
    assert frames["publication"]["author"].tolist() == ["García"]


def test_bundle_ignores_superseded_files_and_older_plco_participants(tmp_path):
    folder = tmp_path / "PLCO"
    folder.mkdir()
    (folder / "study.tsv").write_text("study_short_name\nPLCO\n")
    (folder / "5PLCO_participant_data_uberon_02262026_valid.txt").write_text("participant_id\trace\n001\tWhite\n")
    (folder / "PLCO_participant_data_20260305_final_151383_records.txt").write_text("participant_id\trace\n001\tAsian\n")
    stale = folder / "Superseded or Depracated"
    stale.mkdir()
    (stale / "study.tsv").write_text("invalid\nold\n")
    assert load_psdc_merged_frames(tmp_path)["participant"]["race"].tolist() == ["Asian"]


def test_zip_cannot_extract_outside_its_study_folder(tmp_path):
    with ZipFile(tmp_path / "PBCS.zip", "w") as archive:
        archive.writestr("../outside.tsv", "data")
    with pytest.raises(ValueError, match="Invalid PSDC ZIP path"):
        ensure_psdc_zips_extracted(tmp_path)
    assert not (tmp_path.parent / "outside.tsv").exists()


def test_finder_zip_preserves_unicode_filenames_without_utf8_flag(tmp_path):
    archive = tmp_path / "PBCS.zip"
    name = "PBCS/PBCS_File_Transfer_Manifest – study files.tsv"
    with ZipFile(archive, "w") as bundle:
        bundle.writestr(name, "data_file_name\nexample.tsv\n")
    # Finder writes UTF-8 filename bytes but can omit bit 11 in both ZIP headers.
    data = bytearray(archive.read_bytes())
    for signature, offset in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
        start = data.index(signature) + offset
        flags = int.from_bytes(data[start:start + 2], "little") & ~0x800
        data[start:start + 2] = flags.to_bytes(2, "little")
    archive.write_bytes(data)
    ensure_psdc_zips_extracted(tmp_path)
    assert (tmp_path / name).read_text() == "data_file_name\nexample.tsv\n"
    assert len(list((tmp_path / "PBCS").iterdir())) == 1


def test_parallel_loaders_can_extract_the_same_zip(tmp_path):
    with ZipFile(tmp_path / "PBCS.zip", "w") as bundle:
        bundle.writestr("PBCS/study.tsv", "study_short_name\nPBCS\n")
        bundle.writestr("PBCS/participant.tsv", "participant_id\n" + "\n".join(map(str, range(1000))) + "\n")
    with ThreadPoolExecutor(max_workers=4) as pool:
        frames = list(pool.map(load_psdc_merged_frames, [tmp_path] * 4))
    assert all(len(frame["participant"]) == 1000 for frame in frames)


def test_excel_sql_and_factory_use_psdc_source(tmp_path):
    _release(tmp_path, "NLST", "2026-01-01", "001\tWhite\n002\tAsian\n")
    source = TsvSource(app="PSDC", tsv_root=str(tmp_path), tab_row_limit=1)
    assert isinstance(source, PsdcTsvSource)
    try:
        query = QueryFile(path=Path("TC01_PSDC.xlsx"))
        query.stat_bar_query = 'SELECT COUNT(*) AS "Participants" FROM df_participant'
        query.queries_by_tab["StudiesTab"] = "SELECT participant_id FROM df_participant ORDER BY participant_id"
        assert source.fetch_stat_bar_table(query).rows == [["2"]]
        assert source.fetch_tab_table(query, "StudiesTab").rows == [["001"]]
        assert source.fetch_tab_table(query, "StudiesTab", apply_row_limit=False).rows == [["001"], ["002"]]
    finally:
        source.close()


@pytest.mark.parametrize("name,node", [
    ("PBCS_Data_Loading_Template - study.tsv.txt", "study"),
    ("PLCO_Data_Loading_Template - study_country.tsv", "study_country"),
    ("NLST_File_Transfer_Manifest - study files.tsv", "file"),
    ("PLCO_participant_data_final.txt", "participant"),
])
def test_loading_template_names(name, node):
    assert psdc_node_for_filename(name) == node
