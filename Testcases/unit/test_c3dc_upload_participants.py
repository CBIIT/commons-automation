"""Upload input contracts and executable Excel action wiring."""
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from Commons.apps.c3dc.app import C3DC
from Commons.apps.c3dc import upload_participants as upload
from Commons.excel_testcase.runner import run_testcase_excel

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[2]


def test_typed_ids_preserve_leading_zeros_and_separator():
    app = Mock()
    with patch.object(upload, '_dialog'), patch.object(upload, '_control') as control:
        upload.type_participant_ids(app, ['001A', '002B'], separator=', ')
    control.return_value.fill.assert_called_once_with('001A, 002B')


def test_literal_input_preserves_whitespace_for_validation():
    app = Mock()
    with patch.object(upload, '_dialog'), patch.object(upload, '_control') as control:
        upload.type_participant_ids(app, ' 001A,\n002B,')
    control.return_value.fill.assert_called_once_with(' 001A,\n002B,')


def test_missing_file_fails_before_browser_action(tmp_path):
    with pytest.raises(FileNotFoundError):
        upload.attach_participant_file(Mock(), tmp_path / 'missing.tsv')


def test_preview_rejects_wrong_membership_even_with_equal_counts():
    app = Mock()
    expected = upload.ParticipantUpload(('001A',), ('UNKNOWN',))
    with patch.object(upload, '_dialog'), patch.object(upload, 'expect'), patch.object(upload, 'read_upload_summary', side_effect=[('WRONG',), ('UNKNOWN',)]):
        with pytest.raises(AssertionError, match='matched preview:'):
            upload.verify_upload_preview(app, expected)


def test_tc01_dispatches_dynamic_baseline_and_exact_result_checks():
    app = Mock(spec=C3DC)
    path = ROOT / 'Testcases/C3DC/upload_participants/TC01_C3DC_Verify_Upload_Participants_TypedIDs.xlsx'
    run_testcase_excel(app, path)
    app.prepare_participant_upload.assert_called_once_with(2, 1)
    app.type_participant_ids.assert_called_once_with(None)
    app.verify_upload_preview.assert_called_once_with()
    app.submit_participant_upload.assert_called_once_with()
    app.verify_uploaded_participants.assert_called_once_with(path.name)
    app.assert_no_failures.assert_called_once_with()


def test_reading_open_summary_does_not_toggle_it_closed():
    details = Mock()
    details.is_visible.return_value = True
    details.inner_text.return_value = 'Submitted Participant ID\n001A\n002B'
    count = Mock()
    count.inner_text.return_value = '2'
    heading = Mock()
    controls = {'MatchedCount': count, 'MatchedTable': details, 'Matched': heading}
    with patch.object(upload, '_dialog'), patch.object(upload, 'expect'), patch.object(upload, '_control', side_effect=lambda app, key, scope: controls[key]):
        assert upload.read_upload_summary(Mock(), 'matched') == ('001A', '002B')
    heading.click.assert_not_called()


def test_text_file_preserves_ids_and_newlines(tmp_path):
    path = upload.write_participant_file(tmp_path / 'nested' / 'participants.txt', ('001A', '002B', 'UNMATCHED'))
    assert path.read_text(encoding='utf-8') == '001A\n002B\nUNMATCHED\n'


def test_file_writer_rejects_single_string_instead_of_writing_characters(tmp_path):
    with pytest.raises(TypeError, match='sequence of IDs'):
        upload.write_participant_file(tmp_path / 'participants.txt', '001A')


@pytest.mark.parametrize('case_name,filename,count', [
    ('TC02_C3DC_Verify_Upload_Participants_TextFile_Small.xlsx', 'small_upload_participants_set_100.txt', 100),
    ('TC03_C3DC_Verify_Upload_Participants_CsvFile_Small.xlsx', 'small_upload_participants_set_100.csv', 100),
    ('TC04_C3DC_Verify_Upload_Participants_TextFile_Large.xlsx', 'large_upload_participants_set_4500.txt', 4500),
    ('TC05_C3DC_Verify_Upload_Participants_CsvFile_Large.xlsx', 'large_upload_participants_set_4500.csv', 4500),
])
def test_file_case_loads_and_attaches_supplied_fixture(case_name, filename, count):
    app = Mock(spec=C3DC)
    path = ROOT / 'Testcases/C3DC/upload_participants' / case_name
    run_testcase_excel(app, path)
    app.load_participant_upload_file.assert_called_once_with(filename, count)
    app.create_participant_upload_file.assert_not_called()
    app.attach_participant_file.assert_called_once_with(None)
    app.type_participant_ids.assert_not_called()
    app.verify_upload_preview.assert_called_once_with()
    if count == 4500:
        app.verify_uploaded_participant_filter.assert_called_once_with(path.name)
    else:
        app.verify_uploaded_participants.assert_called_once_with(path.name)
    fixture = ROOT / 'InputFiles/C3DC/UploadParticipantsSets' / filename
    assert len(upload.read_participant_upload_file(fixture, count).matched) == count


def test_csv_file_has_comma_delimited_ids_and_preserves_leading_zeros(tmp_path):
    import csv
    ids = ('001A', '002B', 'UNMATCHED')
    path = upload.write_participant_file(tmp_path / 'participants.csv', ids)
    assert path.read_text(encoding='utf-8').strip() == '001A,002B,UNMATCHED'
    with path.open(encoding='utf-8', newline='') as stream:
        assert list(csv.reader(stream)) == [list(ids)]


def test_uploaded_filter_waits_for_filtered_participant_response(tmp_path):
    app = Mock(output_dir=tmp_path, results=[])
    app.ui.timeout_ms = 1000
    response = Mock(ok=True)
    response.json.return_value = {'data': {'participantOverview': []}}
    app._cohort_participant_response = (Mock(), {'first': 50})

    def load_results(_ms):
        app._cohort_participant_response = (response, {'participant_ids': ['002B', '001A']})

    app.page.wait_for_timeout.side_effect = load_results
    with patch.object(upload, 'verify_uploaded_participant_count') as count:
        upload.verify_uploaded_participant_filter(app, ('001A', '002B'), 'upload.xlsx')

    count.assert_called_once_with(app, 2)
    app.page.wait_for_timeout.assert_called_once()
    response.json.assert_called_once_with()
    assert app.results[0]['status'] == 'PASSED'


def test_update_fixture_captures_disjoint_sets_before_filtering():
    pool = upload.ParticipantUpload(('001A', '002B', '003C', '004D'), ('UNKNOWN1', 'UNKNOWN2'))
    with patch.object(upload, 'prepare_participant_upload', return_value=pool) as prepare:
        original, replacement = upload.prepare_participant_upload_update(Mock(), 2, 1)
    assert original == upload.ParticipantUpload(('001A', '002B'), ('UNKNOWN1',))
    assert replacement == upload.ParticipantUpload(('003C', '004D'), ('UNKNOWN2',))
    assert set(original.submitted).isdisjoint(replacement.submitted)
    assert prepare.call_args.args[1:] == (4, 2)


def test_tc07_verifies_retained_input_and_both_result_sets():
    app = Mock(spec=C3DC)
    path = ROOT / 'Testcases/C3DC/upload_participants/TC07_C3DC_Verify_View_Update_Participants_Set.xlsx'
    run_testcase_excel(app, path)
    app.prepare_participant_upload_update.assert_called_once_with(2, 1)
    app.use_replacement_participant_upload.assert_called_once_with()
    assert app.verify_participant_upload_draft.call_count == 2
    assert app.verify_uploaded_participants.call_count == 2
    assert app.submit_participant_upload.call_count == 2
    app.cancel_participant_upload.assert_called_once_with()


def test_limit_case_dispatches_supplied_csv_and_current_maximum():
    app = Mock(spec=C3DC)
    path = ROOT / 'Testcases/C3DC/upload_participants/TC06_C3DC_Verify_Upload_Participants_Limit.xlsx'
    run_testcase_excel(app, path)
    app.verify_participant_upload_limit.assert_called_once_with(
        'large_upload_participants_set_over_limit.csv', 5000, path.name)
    app.submit_participant_upload.assert_not_called()
    app.assert_no_failures.assert_called_once_with()


def test_limit_check_rejects_invalid_configuration():
    with pytest.raises(ValueError, match='positive limit'):
        upload.verify_participant_upload_limit(Mock(), Path('over_limit.csv'), 0, 'boundary')


def test_over_limit_upload_checks_feedback_and_disabled_submit(tmp_path):
    app = Mock(output_dir=tmp_path, results=[])
    path = Path('over_limit.csv')
    feedback, submit, count = Mock(), Mock(), Mock()
    count.inner_text.return_value = '5,003'
    controls = {'LimitFeedback': feedback, 'Submit': submit, 'MatchedCount': count}
    feedback_expect, submit_expect = Mock(), Mock()
    with (
        patch.object(upload, 'open_participant_upload'),
        patch.object(upload, 'attach_participant_file') as attach,
        patch.object(upload, '_control', side_effect=lambda app, name, dialog: controls[name]),
        patch.object(upload, 'expect', side_effect={feedback: feedback_expect, submit: submit_expect}.__getitem__),
    ):
        upload.verify_participant_upload_limit(app, path, 5000, 'boundary.xlsx')
    attach.assert_called_once_with(app, path)
    feedback_expect.to_be_visible.assert_called_once()
    feedback_expect.to_have_text.assert_called_once_with(
        'Total number of participants exceeds the maximum of 5000 participants.')
    feedback_expect.to_have_css.assert_called_once_with('color', 'rgb(255, 0, 0)')
    submit_expect.to_be_disabled.assert_called_once_with()
    submit.click.assert_not_called()


def test_tc08_checks_cancel_close_clear_and_chip_removal():
    app = Mock(spec=C3DC)
    path = ROOT / 'Testcases/C3DC/upload_participants/TC08_C3DC_Verify_Participants_Set_Clear_Cancel_Remove.xlsx'
    run_testcase_excel(app, path)
    app.remember_participant_upload_baseline.assert_called_once_with()
    app.cancel_participant_upload.assert_called_once_with()
    app.close_participant_upload.assert_called_once_with()
    app.clear_participant_upload.assert_called_once_with()
    app.remove_participant_upload.assert_called_once_with()
    app.verify_participant_upload_empty.assert_called_once_with()
    actions = [call[0] for call in app.method_calls]
    clear = actions.index('clear_participant_upload')
    assert actions[clear + 1:clear + 4] == [
        'verify_participant_upload_empty', 'verify_participant_upload_cleared', 'type_participant_ids',
    ]
    assert app.verify_participant_upload_cleared.call_count == 2
    assert app.verify_uploaded_participants.call_count == 3


def test_cancel_draft_does_not_replace_the_original_expected_set():
    app = C3DC.__new__(C3DC)
    app._participant_upload = upload.ParticipantUpload(('001A',))
    app._participant_upload_replacement = upload.ParticipantUpload(('002B',))
    with patch.object(upload, 'type_participant_ids') as type_ids:
        app.type_replacement_participant_ids()
    assert app._participant_upload.matched == ('001A',)
    type_ids.assert_called_once_with(app, ('002B',))


def test_remove_upload_refuses_to_clear_other_active_filters():
    app = Mock()
    app.page.url = 'https://example.test/exploreParticipants?u=001A&race=Asian'
    with patch.object(upload, '_control') as control:
        with pytest.raises(AssertionError, match='other active filters'):
            upload.remove_participant_upload(app)
    control.assert_not_called()


def test_tc09_dispatches_documented_unmatched_scenario():
    app = Mock(spec=C3DC)
    name = 'TC09_C3DC_Verify_Unmatched_Participants.xlsx'
    run_testcase_excel(app, ROOT / 'Testcases/C3DC/upload_participants' / name)
    app.verify_unmatched_participants.assert_called_once_with(3, name)
    app.assert_no_failures.assert_called_once_with()


@pytest.mark.parametrize('disabled_on_open,disabled_after_preview,errors', [
    (True, True, 0),
    (False, True, 1),
    (True, False, 1),
    (False, False, 2),
])
def test_unmatched_preview_checks_submit_before_and_after_entry(
        disabled_on_open, disabled_after_preview, errors, tmp_path):
    app = Mock(output_dir=tmp_path, results=[])
    submit, summary = Mock(), Mock()
    submit.is_disabled.side_effect = [disabled_on_open, disabled_after_preview]
    summary.inner_text.return_value = '3 submitted Participant IDs mapped to 0 unique CCDI Participant IDs'
    controls = {'Submit': submit, 'Summary': summary}

    def preview(_app, expected):
        submit.is_disabled.assert_called_once()
        assert not expected.matched
        return {'matched': (), 'unmatched': expected.submitted}

    with (
        patch.object(upload, 'open_participant_upload'),
        patch.object(upload, 'expect'),
        patch.object(upload, '_control', side_effect=lambda app, name, dialog: controls[name]),
        patch.object(upload, 'type_participant_ids') as enter,
        patch.object(upload, 'verify_upload_preview', side_effect=preview) as verify,
        patch.object(upload, 'submit_participant_upload') as submit_upload,
    ):
        upload.verify_unmatched_participants(app, 3, 'case.xlsx')
    entered = enter.call_args.args[1]
    assert len(set(entered)) == 3
    assert verify.call_args.args[1].unmatched == entered
    assert submit.is_disabled.call_count == 2
    submit.click.assert_not_called()
    submit_upload.assert_not_called()
    assert app._fail.call_count == errors


def test_unmatched_count_must_be_positive():
    with pytest.raises(ValueError, match='at least one'):
        upload.verify_unmatched_participants(Mock(), 0, 'case.xlsx')


def test_formatted_ids_preserve_case_zeros_and_deliberate_duplicates():
    assert upload.format_participant_ids(('001Ab', '002CD')) == ' 001Ab ,\n 002CD ,\n 001Ab ,\n 002CD ,\n'
    assert upload.format_participant_ids(('001A',), separator=';', repetitions=1, padding='', trailing_separator=False) == '001A'


def test_tc10_submits_formatted_ids_against_unique_baseline():
    app = Mock(spec=C3DC)
    name = 'TC10_C3DC_Verify_Participants_Set_Duplicates_Formatting.xlsx'
    run_testcase_excel(app, ROOT / 'Testcases/C3DC/upload_participants' / name)
    app.prepare_participant_upload.assert_called_once_with(2, 0)
    app.type_formatted_participant_ids.assert_called_once_with(2)
    app.verify_upload_preview.assert_called_once_with()
    app.submit_participant_upload.assert_called_once_with()
    app.verify_uploaded_participants.assert_called_once_with(name)
    app.assert_no_failures.assert_called_once_with()


def test_formatted_typing_does_not_mutate_expected_upload():
    app = C3DC.__new__(C3DC)
    expected = app._participant_upload = upload.ParticipantUpload(('001A', '002B'))
    with patch.object(upload, 'type_participant_ids') as type_ids:
        app.type_formatted_participant_ids(2)
    type_ids.assert_called_once_with(app, ' 001A ,\n 002B ,\n 001A ,\n 002B ,\n')
    assert app._participant_upload == expected
