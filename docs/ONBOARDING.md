# Developer onboarding

Playwright and pytest test NCI Data Commons portals. Excel testcase workbooks define UI steps; separate input workbooks supply queries or expected static content.

## 1. Set up your workspace

Python 3.12 is recommended. Run commands from the repository root and confirm access to the target portal and data source, including VPN access when required.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium
cp .env.example .env
```

Copy `.env.example` only for a new setup. Set the required passwords, such as `GC_DB_PASSWORD_QA`. `.env` loads automatically; shell variables take precedence. Never commit credentials.

Check [environment configuration](../Config/environments.yaml) for URLs and connections. GC/C3DC use Memgraph; ICDC/Bento use Neo4j; CTDC/INS/PSDC use TSV releases with SQL. Obtain the matching release before testing. PSDC automatically extracts missing files from `InputFiles/PSDC/<STUDY>.zip` into the matching `<STUDY>/` folder, preserving filenames and nested folders. Existing files are reused; dated folders are not required. Superseded subfolders and the older PLCO participant export are excluded from comparisons when the final export is present. To replace existing extracted data with an updated ZIP, remove the old study folder before running.

## 2. Make your first run

```bash
# Check the framework without a browser or database.
python -m pytest -m unit -q

# Run one static-content case on GC QA.
python -m pytest Testcases/GC/static/TC01_GC_StaticData.xlsx --env qa

# Start small before running a full regression.
python -m pytest -m "gc and quickrun" --env qa
python -m pytest -m "gc and regression" --env qa
```

To watch locally, append `--headed --slowmo 500`. Quote paths containing spaces. Select the environment explicitly.

## 3. Know where changes belong

The execution flow is **Excel steps → runner → app adapter → UI and expected-data source → comparison and report**.

| Location | Responsibility |
| --- | --- |
| [Testcases/](../Testcases/) | `TC*.xlsx` workbooks describing test steps |
| [InputFiles/](../InputFiles/) | Cypher/SQL workbooks, static expectations and source data |
| [ObjectRepository/](../ObjectRepository/) | App-specific YAML locators and filter values |
| [Commons/apps/](../Commons/apps/) | App adapters and feature helpers |
| [Commons/excel_testcase/](../Commons/excel_testcase/README.md) | Excel action dispatch and app profiles |
| [Config/](../Config/) | Environments, tab settings and suite membership |

Keep portal behavior in its app package. Shared-code changes need a cross-app reason and focused unit tests.

## 4. Add or update a testcase

1. Copy a passing case from the same app and feature.
2. Use the `Steps` columns: `Input Excel`, `Action`, `Page`, `Params`, `Filter`. Row 2 identifies the input workbook; actions begin at row 3.
3. Reuse registered actions and YAML filter tokens. Put reusable behavior in app helpers.
4. Match query columns and ordering to the UI. Derive expectations from the configured source; validate query plans and timing. Never hardcode observed totals.
5. End comparison cases with `assert_no_failures`. Verify collection and suite membership in [suites.yaml](../Config/suites.yaml).
6. Run the case and inspect its output. On renames, update paired filenames, input references and stored output names. Preserve formatting and gridlines.

Consult the [project rules](../.cursor/rules/) and [query skills](../.cursor/skills/) for app-specific conventions.

### Shared global search and the first C3DC testcase

`Commons/global_search.py` owns UI submission, matching-response synchronization, category selection, all-page collection, exact record comparison and per-query evidence. It uses a configured control specification, including normal/hash routes, rather than application-name branches. An adapter supplies its request predicate, card reader, independent expected records and destination checks. Other portals require their own adapters and tests before coverage is claimed.

`Commons/apps/c3dc/global_search.py` implements Participants search. Run `python3 -m pytest Testcases/C3DC/global_search/TC01_C3DC_Verify_Global_Search_Participants.xlsx --env qa`. The paired query workbook in `InputFiles/C3DC/` contains a parameterized exact-ID lookup. It verifies PBBWYT, lowercase search, a source-absent identifier, recovery after no matches, and View in Explore Dashboard. Participant ID, sex and associated study accessions are compared with Memgraph. Navigation must retain the configured environment, `p_id` filter and the single expected participant row. This does not assert broad fuzzy-search membership or clinical-card fields beyond those listed.

The lookup uses the participant-ID property index, confirmed through EXPLAIN on QA. The initial execution took approximately 0.02 seconds and an independent identity count confirmed one matching source participant. `LIMIT 2` bounds the exact lookup while allowing a duplicate-identity defect to fail; it is not a general search-result limit. Search GraphQL responses synchronize the UI and detect backend errors; they never supply expected records. Runtime parameters are applied to a copy of the query workbook configuration.

The case is registered under `global_search/` and included in C3DC regression. It writes `Output_<testcase>.xlsx` and `.json` under `OutputFiles/C3DC/<ENV>/`, including expected/actual records, query text, status, errors and destination URL. GC, CTDC, ICDC, PSDC, INS and Bento were inspected for header controls and use different selectors and/or routes; their global-search adapters remain future work. Shared participant behavior now lives in `ParticipantGlobalSearch`, with small C3DC and CCDI adapters supplying portal differences.

### CCDI federated participant search and C3DC handoff

`functional/TC15_CCDI_Verify_Global_Search_Participants.xlsx` uses the same shared participant workflow as C3DC. It checks PBBWYT, lowercase input, a source-absent identifier and recovery, comparing participant ID, sex and study accessions. Its paired input workbook is in `InputFiles/CCDI/`. Expectations come explicitly from the configured C3DC Memgraph source in the same environment, because the Hub obtains these participant records from C3DC. The Hub's Neo4j connection is not used for this flow. Each owned C3DC connection is closed even when fetching expectations fails.

`Commons/apps/ccdi/global_search.py` configures the Hub's study buttons, federated operation names, early Participants-tab selection and popup navigation. Zero-match searches synchronize with the C3DC counts response because the Hub need not request participant cards when the count is zero. Positive searches wait for the participant-card response. Both paths verify the displayed count and records against independent data.

View in Explore Dashboard must open C3DC in a new tab in the expected environment, retain the selected `p_id`, and display exactly that participant. The destination warning banner is dismissed when present; the original Hub search tab is preserved and the popup is closed afterward. JSON evidence identifies CCDI as the application and C3DC as its expected-data source, with per-query records and destination details. The case is automatically included in CCDI regression. It covers exact participant-ID search, not broad fuzzy matching or the remaining entity tabs.

The existing About-search testcase retains its Markdown-based expectations and current helper. In CCDI Excel steps, a populated Page such as `Participants` routes `verify_global_search_results` to the shared adapter; the existing blank-Page About steps keep their original meaning.

### Additional CCDI entity searches, actions and accessible controls

Functional cases `TC16`–`TC25` extend the shared workflow:

| Case | Validation |
|---|---|
| TC16 | Study ID and case variants, source title/status, no matches, recovery and View Study destination |
| TC17 | Sample ID and case variants, participant/study/status metadata, no matches, recovery and the selected Samples destination |
| TC18 | All files associated with a participant, filename/type membership across every page, no matches, recovery and preserved file-selection context |
| TC19 | Data Model no-match state and successful backend response; positive model matching requires a reviewed model-search source |
| TC20 | Complete participant membership for a partial ID, lowercase handling and pagination |
| TC21 | A clinical keyword across participant, sample and derived-sample diagnoses and diagnosis categories, using 100 results per page |
| TC22 | CPI modal rows, original Memgraph synonyms, federated CPI enrichment and the complete alternative-identifiers CSV |
| TC23 | Searches at 390px, 768px and 1920px, visible result identity, input/result bounds and the labelled native mobile category selector |
| TC24 | Header Tab reachability, Enter submission, ArrowRight/Enter category operation and selected-tab/panel relationships |
| TC25 | Computed accessible names and input roles in the browser accessibility tree |

These cases share `InputFiles/CCDI/CCDI_GlobalSearch_Queries.xlsx` instead of duplicating the same queries into ten input workbooks. Its named rows separate exact entities, participant-prefix and keyword cohorts, and synonyms. The keyword cohort follows the documented search-index traversal through participant diagnoses, sample diagnoses and cell-line/PDX-derived sample diagnoses, including diagnosis-category matches. File expectations include participant-level files, direct sample files and derived sample files through typed relationships. Queries were checked with EXPLAIN, timed, and compared with complete source result sets; representative QA timings were approximately 0.04–0.22 seconds after connection startup. A 1001-row sentinel fails broad expectations rather than silently truncating them.

The QA scenarios initially contain 11 prefix matches, 274 keyword matches and 55 files; these counts are diagnostic observations, never stored expected totals. Runtime counts and metadata come from the source. File cards can abbreviate names with an ellipsis; the reader resolves one only when exactly one independent source filename of the same type matches its visible prefix/suffix. Unknown and ambiguous abbreviations fail, and the displayed/full mapping is retained in JSON. Characters hidden by an abbreviation are not independently inspected as visible text.

Entity navigation checks do not click another result tab or reapply missing filters to compensate for the destination. A sample action must arrive with Samples selected and its sample present; a file action must retain selection context and its file. Destination URLs and available tabs are retained on failures. CPI expectations use the separate C3DC participantOverview reference, require all original Memgraph synonyms to remain present, and then compare the modal and CSV with the full enriched mapping set. Associated IDs are keyed together with their repository because the same participant ID can legitimately appear in several repositories.

Presentation behavior is separated into `search_presentation.py`; result actions are in `search_actions.py`. All cases write comparison workbook/JSON evidence before the final failure assertion and are included by the existing CCDI regression glob. Accessible-name checks inspect browser-exposed semantics; complete VoiceOver/NVDA sessions remain manual. The Data Model case provides negative coverage only until its positive source and supported release behavior are confirmed. Backend HTTP errors remain failures even when the UI displays No data.

### CCDI News release-note content

`Testcases/CCDI/static/TC04_CCDI_Verify_News_ReleaseNotes_Data.xlsx` compares every News release card with `InputFiles/CCDI/news/releaseNotesData.md`. The Markdown is a local input, not a live download from the moving GitHub `dev` branch. Its original source URL and SHA-256 are recorded in `releaseNotesData.source.json`. If the input changes, the test prints an informational notice and continues comparing the current Markdown with the UI. JSON evidence records both hashes and whether the input changed. Release IDs, versions, dates and expected counts come from the current input; the test does not query a database or interpret historical release descriptions as current behavior requirements.

For a content release, replace the Markdown with the approved deployed version and review its diff. You can run immediately; a hash difference does not block comparison. After approval, optionally acknowledge the reviewed version by updating the recorded hash from the repository root:

```bash
python3 -c 'from pathlib import Path; import hashlib,json; p=Path("InputFiles/CCDI/news/releaseNotesData.md"); m=p.with_suffix(".source.json"); d=json.loads(m.read_text()); d["sha256"]=hashlib.sha256(p.read_bytes()).hexdigest(); m.write_text(json.dumps(d,indent=2)+"\n")'
python3 -m pytest Testcases/CCDI/static/TC04_CCDI_Verify_News_ReleaseNotes_Data.xlsx --env qa
```

Review the per-release `Comparison` sheet and JSON evidence in `OutputFiles/CCDI/<ENV>/Output_TC04_CCDI_Verify_News_ReleaseNotes_Data.*`. A text mismatch identifies the release title/version, ID, field, differing words and surrounding text from Markdown and UI. Full expected/actual values are retained, and JSON includes every word difference. Body checks include the full scrollable article and numbered lists; links are checked by text and destination. Invalid Markdown or missing required metadata still fails source validation. This content case does not click Read More, open PDFs, or exercise the release-history page; those remain separate functional cases.

### CCDI News articles and controls

News cases use `InputFiles/CCDI/news/newsData.md`, copied from the supplied QA branch, with provenance in `newsData.source.json`. Keep the Markdown and its metadata together. HTML-commented articles are excluded; invalid IDs, duplicate IDs and malformed article metadata fail source validation. As with Release Notes, a changed hash is informational and the current local input supplies expectations.

The static `TC05_CCDI_Verify_News_Articles_Data` and `TC06_CCDI_Verify_News_ApplicationUpdates_Data` cases compare every active source article with all UI pages. Articles are matched by category and exact normalized title, so changing a title still fails membership validation. They verify membership, date, category, full text, headings, links, image destination and image loading. Source/UI ID differences are recorded as INFO rather than content failures. Word mismatches identify the article, differing words and surrounding text. Input/UI differences must be reviewed; the tests never accept UI content as an updated baseline automatically.

Functional cases `TC04`–`TC07` cover Data Updates controls, category filtering, pagination, and article links respectively. Category filtering verifies that All equals the four category lists and that selecting a category preserves article fields. Pagination checks every page forward and backward, page sizes, stable counts, repeated articles, and reset to page 1 after switching categories. The article-link case clicks one source-defined web link in News and Application Updates and observes its navigation request; it does not assert availability or content of the third-party destination.

The supplied QA Markdown contains no active Data Updates articles, although the QA UI displays them. Its controls case therefore verifies labels, card completeness and images without claiming exact content validation. Source-defined link navigation for that category is recorded as `NOT COVERED`. Add the reviewed deployed articles to the input before enabling exact Data Updates content checks. DOM IDs are diagnostic only: different articles may reuse them without failing filtering or pagination. These checks compare category/title identities and complete content records with multiplicity, so missing, repeated or changed articles still fail. Reused IDs are retained in JSON diagnostics. The source HTML parser removes syntactically invalid attributes ignored by browsers before rendering Markdown; for example, an extra `}` after a link attribute no longer becomes expected visible text. Such repairs are recorded in source evidence, and the original Markdown and source hash are preserved. Link labels and destinations remain checked exactly.

Run News cases with `python3 -m pytest Testcases/CCDI -k News --env qa`. Each new case writes its own `Output_<testcase>.xlsx` and `.json` under `OutputFiles/CCDI/<ENV>/`. JSON retains the source hashes, observed articles, all comparison checks, and the last collection if a later validation fails. News and Release Notes share the rendered-card reader; locators and named behavior remain in Python. Excel files retain the standard Steps schema, readable row heights and visible gridlines.

### CCDI resource content snapshots

Static cases `TC07`–`TC18` extend the reviewed Markdown comparisons to Publications, MCI content, MCI enrollment, FAQs, Events, Tools, Participant Index, Federation, Rare Cancer Study, Data Usage Policies, Pediatric Molecular Target Lists, and the MCI JSON2TSV help page. Inputs are in `InputFiles/CCDI/content/`; each original file has a `.source.json` sidecar recording its QA-branch URL and SHA-256. Replace snapshots only with reviewed content. A hash change is informational, and UI observations never replace expected text.

`content_sources.py` parses the input independently of the UI. `content_pages.py` compares the complete visible content area and section order, link labels and full destinations, configured image URLs and loaded images, and the page route. It preserves literal angle-bracket placeholders and recognizes explicit bare web URLs as the site does. Metadata tables, hidden responsive duplicates, and separately tested custom widgets do not become expected prose. Front-matter configuration is retained in JSON; unused configuration titles are not assumed to be visible headings or document titles. Lazy images are scrolled into view before a bounded load check.

Dedicated readers keep page-specific behavior separate:

- `publication_content.py` compares all cards across every page and category, including dates, citation/PMID, tags and Read More destinations. Title plus date distinguishes publications with the same title. A displayed abstract must equal the source or be its exact prefix with the UI's explicit ellipsis; content beyond the displayed excerpt is not validated.
- `faq_content.py` checks every question and full answer, opens and closes its accordion, compares links, and verifies every category's membership/count plus reset to All.
- `mci_content.py` verifies all assay cells, the complete gene list, diagnosis counts and reporting dates. Keyboard traversal reads all populated state-map markers; zero-enrollment states must not appear as populated markers. These checks validate the displayed snapshot against the supplied monthly source, not independently against COG reporting.

The Rare Cancer static case checks that the contact-form download control is present. Gene search and PDF download behavior have dedicated functional cases below. Third-party application behavior, live CPI statistics, and chart exports require additional functional coverage. Source-defined resource links are validated as rendered labels/destinations; these static cases do not navigate every external website.

Run the static cases with `python3 -m pytest Testcases/CCDI/static --env qa`. Every case writes its own `Output_<testcase>.xlsx` and `.json` under `OutputFiles/CCDI/<ENV>/`, including full expected/actual values, word/context differences and source provenance. The cases use the existing Steps workbook schema, visible gridlines and automatic regression-suite collection without initializing a database.

### CCDI gene search, PDF controls and release history

Functional cases `TC08`–`TC11` reuse the existing reviewed inputs and comparison writer:

- `TC08_CCDI_Verify_MCI_Gene_Search` verifies the complete initial list, uppercase/lowercase queries, prefix and substring queries, no matches, and the actual Clear control. Expected matches and ordering come from the Markdown gene list, never from previous UI results.
- `TC09_CCDI_Verify_RareCancer_ContactForm_Download` clicks the contact-form control, observes the request to `RCI_DOWNLOAD_CONFIG.url`, verifies its response and configured filename, and compares downloaded bytes with the browser's source response. The saved PDF must identify the study and retain fillable fields. Permission-protected PDFs that open with an empty password are supported; files requiring an opening password fail. Install the `pypdf[crypto]` requirement for encrypted-form support.
- `TC10_CCDI_Verify_News_ReleaseNotes_PDF_Download` clicks View PDF on the newest release and an older release beyond the first News page when available. These controls open the shared cumulative PDF. Because headless Chromium may expose a native PDF tab without normal HTML, the test observes the real navigation request and retrieves that same URL in the browser context. It validates HTTP/MIME/PDF structure, every source release's title/date/order, and the complete newest/older release bodies. Comparison ignores only PDF layout spacing and bullet glyphs; meaningful words, numbers and case remain significant.
- `TC11_CCDI_Verify_News_ReadMore_ReleaseHistory` verifies that Read More opens the selected article's history URL, then compares its complete title/date/text/links. It verifies the full version list and selects a source-defined release in each year, exercising collapsed year groups. A second News article exercises Read More from another results page.

Python locators and behavior are in `resource_controls.py` and `news_controls.py`; PDF validation and section extraction are in `pdf_controls.py`. Each helper uses the three-line separator-comment style. Downloads retain their original filenames under `OutputFiles/CCDI/<ENV>/downloads/`, with release-version subfolders to prevent overwrites. Per-case workbook/JSON evidence includes source provenance, complete comparison values, document hashes, page counts, field names and saved paths. Reports are written before the final `assert_no_failures` step.

### CCDI resource navigation and Global Search About results

`functional/TC12_CCDI_Verify_Resource_Section_Navigation.xlsx` reads the existing reviewed resource snapshots for MCI, Tools, Participant Index, Federation, Rare Cancer Study, Data Usage Policies, PMTL, JSON2TSV and Events. Navigation order comes from `navTitles` where configured, otherwise from the top-level Markdown headings. The case verifies every sidebar item, its selected state, the visible destination section and Back to Top on every page. Long sidebar links are scrolled into view and hit-tested before a real pointer click; no JavaScript click bypasses are used. Heading comparisons use underlying DOM text so CSS uppercase presentation does not become a content mismatch. Evidence also retains displayed text, target IDs, heading bounds and scroll positions.

`functional/TC13_CCDI_Verify_Global_Search_About_Results.xlsx` uses the supplied QA `content/aboutSearchContent.md` snapshot and its provenance sidecar. It submits searches through real UI controls and explicitly selects the About tab. Literal title/paragraph matches from the source must appear; additional fuzzy matches are allowed when their title, destination and displayed excerpt fragments are supported by that same source. The test traverses all About result pages, checks unique destinations and page sizes, compares case-only query membership, clicks expected Tools/MCI results, checks the explicit `No data` state with no stale cards (the numeric counter is absent in this state), and searches again afterward. It does not assert fuzzy ranking or independently validate Participants/Studies/Samples/Files/Data Model results, which require other expected-data sources.

Resource navigation behavior remains in `resource_controls.py`; Global Search behavior and locators are in `search_controls.py`. Pure source readers and expectation helpers are in `content_sources.py`. Both cases use the standard comparison workbook/JSON writer and automatic regression collection. They keep source data independent of UI observations and write failures before the final assertion.

### CCDI publication link navigation

`functional/TC14_CCDI_Verify_Publication_Link_Navigation.xlsx` clicks every Read More control across all Publications pages. Expected URLs come from the reviewed `content/publicationsData.md`, matched by title and date. It checks the complete href, the new-tab target, a real browser navigation request and preservation of the Hub tab. Pagination checks retain complete membership, unique cards and stable page sizes. Individual link failures do not prevent subsequent cards from being checked or the comparison evidence from being written.

Evidence includes each publication's expected URL, observed href/target, requested URL and popup URLs available at cleanup. URL fragments are compared in the href and excluded from the network-request comparison because browsers do not send them over HTTP. This case verifies the Hub's navigation handoff; it does not validate the publisher's final page content, fragment rendering, redirects, paywalls, bot challenges or HTTP availability. The same comparison workbook/JSON writer and automatic regression collection apply.

## 5. Review results and run in CI

Open `Reports/latest.html`. Comparison workbooks and functional evidence are in `OutputFiles/<APP>/<ENV>/`; failure screenshots are in `Reports/screenshots/`.

For mismatches, inspect output columns and values before changing expectations. For locator timeouts, inspect the UI. Use `--collect-only -q` for missing tests and `--trace-actions` for action logs.

CI uses the same commands headlessly. Install dependencies and Chromium, inject credentials through CI secrets, and retain `Reports/` and `OutputFiles/` as artifacts. Parallel runs (`-n`) skip custom HTML; use `--junitxml=Reports/junit.xml`, or omit `-n` when HTML is required.
