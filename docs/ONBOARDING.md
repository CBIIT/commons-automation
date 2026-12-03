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

## 5. Review results and run in CI

Open `Reports/latest.html`. Comparison workbooks and functional evidence are in `OutputFiles/<APP>/<ENV>/`; failure screenshots are in `Reports/screenshots/`.

For mismatches, inspect output columns and values before changing expectations. For locator timeouts, inspect the UI. Use `--collect-only -q` for missing tests and `--trace-actions` for action logs.

CI uses the same commands headlessly. Install dependencies and Chromium, inject credentials through CI secrets, and retain `Reports/` and `OutputFiles/` as artifacts. Parallel runs (`-n`) skip custom HTML; use `--junitxml=Reports/junit.xml`, or omit `-n` when HTML is required.
