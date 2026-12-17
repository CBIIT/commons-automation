"""
INS (Index of NCI Studies): https://studycatalog.cancer.gov

Programs or Datasets explore: stat bar + result tabs (Programs, Projects, Grants, Publications).
Expected data comes from TSV with SQL or Neo4j with Cypher, selected in the environment config.
"""
from collections import Counter

from Commons import action_log, excel_writer
from Commons.result_tabs import ResultTabsApp
from Commons.apps.ins.result_tabs import INSResultTabs
from Commons.base_app import BaseApp, StatSpec, TabSpec
from Commons.compare import compare_tables
from Commons.apps.ins.tsv_source import InsTsvSource, read_ins_datasets_page_table

# ---------------------------------------------------------------------------
# Tab wiring (workbook TabQuery keys ↔ ResultTabs locators)
# ---------------------------------------------------------------------------


def _tab(name: str, input_tab: str, stat: str, ui: str, db: str, max_pages: int = 10) -> TabSpec:
    return TabSpec(
        name=name,
        tab=f"ResultTabs/{name}-Tab",
        table=f"ResultTabs/{name}-Tbl",
        header=f"ResultTabs/{name}-TblHdr",
        next="ResultTabs/All_Tabs_Next-Btn",
        input_tab=input_tab,
        stat=stat,
        ui_sheet=ui,
        db_sheet=db,
        max_pages=max_pages,
        label=name,
    )


# ---------------------------------------------------------------------------
# App adapter
# ---------------------------------------------------------------------------


class INS(ResultTabsApp, BaseApp):
    RESULT_TABS_CLASS = INSResultTabs
    NAME = "INS"
    BANNER_KEYS = ["Navbar/WarningBan_Continue_Btn"]
    STATIC_DATA_EXCEL = "INS_StaticData.xlsx"

    # --- Stat bar and result tabs ---

    STATS = [
        StatSpec("Programs", "Statbar/Statbar-Programs"),
        StatSpec("Projects", "Statbar/Statbar-Projects"),
        StatSpec("Grants", "Statbar/Statbar-Grants"),
        StatSpec("Publications", "Statbar/Statbar-Publications"),
    ]

    TABS = {
        "Programs": _tab("Programs", "ProgramsTab", "Programs", "UI_Programs", "DB_Programs"),
        "Projects": _tab("Projects", "ProjectsTab", "Projects", "UI_Projects", "DB_Projects"),
        "Grants": _tab("Grants", "GrantsTab", "Grants", "UI_Grants", "DB_Grants"),
        "Publications": _tab(
            "Publications", "PublicationsTab", "Publications", "UI_Publications", "DB_Publications"
        ),
    }

    STANDARD_VERIFY_TABS: tuple = (
        "Programs",
        "Projects",
        "Grants",
        "Publications",
    )

    def load_query_file(self, file_name: str):
        sheet = "Neo4j" if self.settings.db.expected_source == "neo4j" else None
        return super().load_query_file(file_name, sheet_name=sheet)

    # --- Explore navigation ---

    def open_programs(self):
        """Open Programs explore via navbar (Katalon: INS/Navbar/Programs-Btn)."""
        self.click("Navbar/Programs-Btn", ui_message="INS Programs page opened successfully.")

    def open_datasets(self):
        """Open Datasets explore via navbar (Katalon: INS/Navbar/Datasets-Btn)."""
        self.click("Navbar/Datasets-Btn", ui_message="INS Datasets page opened successfully.")

    def read_statbar(self):
        # Give INS one extra second to refresh counts before reading the stat bar.
        self.page.wait_for_timeout(1000)
        return super().read_statbar()

    def verify_datasets(self):
        """Compare all displayed dataset cards with the configured expected data."""
        if self.query_file is None:
            raise RuntimeError("Call load_query_file() first")
        base = self.output_dir / self.query_file.name
        action_log.ui_action("Reading INS Datasets cards from UI.")
        ui_table = read_ins_datasets_page_table(
            self.ui, self.repo, diagnostics_path=base.with_name(base.name + "_dataset_pages.json"),
        )
        source = self.connected_source()
        if isinstance(source, InsTsvSource):
            expected = source.fetch_ins_datasets_table(self.query_file)
        else:
            expected = source.fetch_tab_table(self.query_file, "DatasetsTab", apply_row_limit=False)
        # HTML collapses runs of whitespace in dataset titles.
        for table in (ui_table, expected):
            for row in table.rows:
                row[0] = " ".join(row[0].split())
        ui_table.rows.sort(key=lambda row: [str(c).strip() if c is not None else "" for c in row])
        expected.rows.sort(key=lambda row: [str(c).strip() if c is not None else "" for c in row])
        action_log.compare_step("UI_Datasets", "DB_Datasets")
        cmp = compare_tables(ui_table.rows, expected.rows, ui_table.header, expected.header)
        if not cmp.passed:
            # Report stable Source IDs as well as shifted row positions. One
            # missing card can otherwise cause hundreds of highlighted rows.
            ui_records = Counter(tuple(row) for row in ui_table.rows)
            expected_records = Counter(tuple(row) for row in expected.rows)
            for label, differences in (("UI only", ui_records - expected_records),
                                       ("Expected only", expected_records - ui_records)):
                for row in list(differences.elements())[:5]:
                    cmp.problems.append(
                        f"{label}: Source ID={row[1]!r}, Title={row[0]!r}, "
                        f"Primary Disease={row[2]!r}, Sample Count={row[3]!r}"
                    )
        ui_cols = len(ui_table.header) or max((len(r) for r in ui_table.rows), default=0)
        exp_cols = len(expected.header) or max((len(r) for r in expected.rows), default=0)
        ui_hi, db_hi = excel_writer.highlight_sets_from_comparison(cmp, ui_cols, exp_cols)
        excel_writer.write_sheet(
            base.with_name(base.name + "_UI.xlsx"),
            "UI_Datasets",
            ui_table.header,
            ui_table.rows,
            highlight_cells=ui_hi,
        )
        excel_writer.write_sheet(
            base.with_name(base.name + "_DB.xlsx"),
            "DB_Datasets",
            expected.header,
            expected.rows,
            highlight_cells=db_hi,
        )
        self._record("Datasets", cmp, ui_count=len(ui_table.rows), exp_count=len(expected.rows))

    # -----------------------------------------------------------------------
    # Result-table sorting: reuse discovery, both directions, and row retention
    # -----------------------------------------------------------------------

    def result_tab_sorting_options(self, tab):
        from Commons.apps.ins.table_sorting import sorting_options
        return sorting_options(self, tab)
