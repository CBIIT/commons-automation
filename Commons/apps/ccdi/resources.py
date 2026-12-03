"""Functional checks for links in the CCDI Resources dropdown."""

from Commons import excel_writer


class ResourcesPageControls:
    """Resources dropdown actions and navigation evidence for Excel test cases."""

    # ---------------------------------------------------------------------------
    # Resources dropdown navigation
    # ---------------------------------------------------------------------------

    def verify_resource_link_navigation(self, key, expected_url):
        """Open the menu as needed and reuse the shared destination checks.

        Static/ResourcesPage locators are shared with the label/href test;
        this action additionally clicks each link and checks its destination.
        """
        source, expected = self._control_destinations(expected_url)

        def check():
            target = self.ui.loc(self.repo.xpath(key)).first
            if not target.is_visible():
                self.ui.loc(self.repo.xpath("Navbar/Resources-Btn")).first.click(
                    timeout=self.CONTROL_TIMEOUT_MS)
            target.wait_for(state="visible", timeout=self.CONTROL_TIMEOUT_MS)
            return self._click_control_link(key, expected, source=source)

        display = f"{source} => {expected}" if source != expected else expected
        self._run_control_check(key, display, check)

    # ---------------------------------------------------------------------------
    # Resources navigation evidence
    # ---------------------------------------------------------------------------

    def write_resource_control_results(self):
        """Keep Resources outcomes separate from Home controls evidence."""
        excel_writer.write_sheet(
            self.output_dir / "Output_TC03_CCDI_Verify_ResourcesPage_Controls.xlsx", "Controls",
            ["Control", "Expected", "Actual", "Result", "Detail"],
            getattr(self, "_control_checks", []),
        )
