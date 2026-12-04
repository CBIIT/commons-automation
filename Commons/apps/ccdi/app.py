"""
CCDI Hub: https://ccdi.cancer.gov

Hub-specific static and functional checks. Navbar Explore opens C3DC Explore Participants —
there is no CCDI-specific Explore or result tabs.
"""
from Commons.base_app import BaseApp, StatSpec
from Commons.global_search import GlobalSearchApp
from Commons.apps.ccdi.global_search import CCDIGlobalSearch
from Commons.apps.ccdi.aboutpage import AboutPage
from Commons.apps.ccdi.homepage import HomePageControls
from Commons.apps.ccdi.publications import PublicationsPage
from Commons.apps.ccdi.resources import ResourcesPageControls
from Commons.apps.ccdi.news import NewsPage
from Commons.apps.ccdi.search_controls import GlobalSearchControls
from Commons.apps.ccdi.resource_controls import ResourceFunctionalControls
from Commons.apps.ccdi.news_controls import NewsFunctionalControls
from Commons.apps.ccdi.content_pages import StaticContentPages
from Commons.apps.ccdi.faq_content import FAQContentPages
from Commons.apps.ccdi.publication_content import PublicationContentPages
from Commons.apps.ccdi.mci_content import MCIContentPages
from Commons.apps.ccdi.release_notes import ReleaseNotesPage

# ---------------------------------------------------------------------------
# App adapter (static pages + handoff to C3DC Explore)
# ---------------------------------------------------------------------------


class CCDI(GlobalSearchApp, GlobalSearchControls, ResourceFunctionalControls, NewsFunctionalControls, StaticContentPages, FAQContentPages, PublicationContentPages, MCIContentPages, NewsPage, HomePageControls, AboutPage, PublicationsPage, ResourcesPageControls, ReleaseNotesPage, BaseApp):
    GLOBAL_SEARCH_CLASS = CCDIGlobalSearch
    NAME = "CCDI"
    BANNER_KEYS = ["Navbar/WarningBan_Continue_Btn"]
    STATIC_DATA_EXCEL = "CCDI_StaticData.xlsx"
    TABS = {}  # Hub has no Explore result tabs

    # --- Stat bar (where static / cross-portal tests read counts) ---

    STATS = [
        StatSpec("Studies", "Statbar/Studies_Cnt"),
        StatSpec("Participants", "Statbar/Participants_Cnt"),
        StatSpec("Samples", "Statbar/Samples_Cnt"),
        StatSpec("Files", "Statbar/Files_Cnt"),
    ]

    # --- Navigation ---

    def open_explore(self):
        """Explore menu → C3DC Explore Participants (not a CCDI explore URL)."""
        self.click(
            "Navbar/Explore_Menu",
            ui_message="C3DC Explore Participants opened from CCDI Explore.",
        )
