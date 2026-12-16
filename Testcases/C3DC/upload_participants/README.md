# Upload Participants Set

TC01 types comma-separated participant IDs, verifies both preview lists, submits,
and compares the complete Explore participant list and stat count with the input
baseline. Valid IDs come from the current Explore page; the unmatched ID is unique
to the run. No fixed study, participant ID or expected participant total is stored.

The four file upload cases use the supplied fixtures in
`InputFiles/C3DC/UploadParticipantsSets/`. Each requires the exact number of
unique IDs, verifies every ID in the match preview, and checks the applied count.

| Case | Format | Participants | Explore verification |
| --- | --- | ---: | --- |
| TC02 | TXT | 100 | Exact result table membership |
| TC03 | CSV | 100 | Exact result table membership |
| TC04 | TXT | 4,500 | Exact applied participant filter |
| TC05 | CSV | 4,500 | Exact applied participant filter |

The large cases compare all uploaded IDs with the filter in the Participants
results request after Explore shows the applied count.

TC06 uploads `large_upload_participants_set_over_limit.csv` from the same
input folder. It verifies that the preview exceeds 5,000 matched participants,
the exact limit error appears in red, and Submit is disabled. Evidence is
saved as `limit_validation.json` under TC06's output folder.

TC07 submits an initial set, reopens and verifies its retained input and match
lists, then replaces it with a disjoint set captured before filtering. It checks
exact Explore membership after each submission and reopens the replacement set
to verify the updated input is retained.

TC08 clears an unsubmitted draft and verifies empty inputs, then applies a set
and verifies Cancel and X preserve its exact membership after unsaved edits.
Finally it uses Clear Query to remove the uploaded set (the sole active filter)
and checks that the original Explore
total and Upload Participants Set control return.

TC09 checks [C3DC-2565](https://tracker.nci.nih.gov/browse/C3DC-2565). Submit must
be disabled when the empty dialog opens and after the user types three unknown
IDs. The test verifies the zero-match summary and every ID in the Unmatched
preview. Evidence is saved as `unmatched_participants.json`.

TC10 repeats dynamically selected valid IDs with surrounding spaces, line breaks
and a trailing comma. It checks that the preview contains only the unique IDs,
then submits and verifies exact Explore membership and its participant count.
ID case is preserved; case-insensitive matching is not assumed.

```bash
pytest Testcases/C3DC/upload_participants/TC01_C3DC_Verify_Upload_Participants_TypedIDs.xlsx --env qa --headed --slowmo 500
```

Reusable functions live in `Commons/apps/c3dc/upload_participants.py`; locators
live in `ObjectRepository/C3DC/upload_participants.yaml`. The public functions
accept an app plus explicit IDs, file paths or expected sets:

```python
from Commons.apps.c3dc import upload_participants as upload

expected = upload.ParticipantUpload(tuple(valid_ids), tuple(unknown_ids))
upload.open_participant_upload(app)
upload.type_participant_ids(app, expected.submitted)
upload.verify_upload_preview(app, expected)
upload.submit_participant_upload(app)
upload.verify_uploaded_participants(app, expected.matched, report_name)
```

`attach_participant_file(app, path)` selects a file. Clear empties the draft
and keeps the dialog open. Helpers do not navigate automatically, so callers can reuse them after
cohort or Analyzer workflows return to Explore.

TC01 uses uppercase source-style participant IDs from the current page. CPI IDs
shown in Explore may have different upload matching semantics; CPI mapping is
not asserted by this happy-path case. Exact source and result membership are
saved in `OutputFiles/C3DC/<ENV>/<testcase>/participant_upload.json`.
