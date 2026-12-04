"""C3DC configuration for the shared participant-search workflow."""

from Commons.global_search import GlobalSearchControls, ParticipantGlobalSearch


class C3DCGlobalSearch(ParticipantGlobalSearch):
    CONTROLS = GlobalSearchControls(
        header_input='#search_desktop', results_input='#global_search_input',
        result_count='#global_search_results_count', page_size='#pageSizeBlock',
    )

    # ---------------------------------------------------------------------------
    # C3DC Explore destination controls
    # ---------------------------------------------------------------------------

    def destination_url(self):
        return self.app.settings.url

    def destination_table(self, page):
        return page.locator(self.app.repo.xpath('ResultTabs/Participants-Tbl'))
