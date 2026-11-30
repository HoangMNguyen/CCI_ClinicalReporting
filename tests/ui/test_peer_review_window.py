"""Peer Review Automation's window: one workflow page on the cci_ui kit.

The review itself is replaced by a stand-in here (it has its own tests in
``tests/unit/test_sds_review.py`` and ``tests/unit/test_schedule_review.py``);
these tests check what the window asks for and what it hands the review.
"""

from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from cci_ui.theme.manager import DENSITY_KEY
from cci_ui.widgets import workflow_page
from clinical_reporting.workflow import OutputFile
from peer_review_automation import app as review_app
from peer_review_automation import sds

SDS = "C:/Downloads/STUDY01-Design_Specifications_010120261200.zip"
#: Where a long, deep save goes: its message takes several lines.
SAVED_IN = "C:/Users/coordinator/Dropbox/Current Work/Studies/STUDY01/Reviews"


@pytest.fixture
def window(tool_window):
    return tool_window(review_app)


def test_it_is_one_page_with_two_options(window):
    assert window.windowTitle() == "Peer Review Automation"
    assert window.shell.sidebar is None
    assert window.page.title() == "SDS peer review"
    assert list(window.page.rows) == [
        "SDS ZIP",
        "Validation report",
        "Output folder",
        "File name",
        "Check naming conventions",
        "Only review the schedule shell",
    ]
    assert window.schedule_only.accessibleName() == "Only review the schedule shell"
    assert not window.schedule_only.isChecked()
    assert window.focusWidget() is window.sds_file.button


def test_choosing_the_sds_suggests_a_file_name(window):
    window.sds_file.set_path(SDS)

    assert window.page.file_name.placeholderText() == (
        "STUDY01 Peer Review Automation Output"
    )


def test_run_asks_for_the_sds_first(window):
    window.page.run_button.click()

    assert window.page.banner.text() == "Choose the SDS ZIP first."


@pytest.mark.parametrize("schedule_only", [False, True])
@pytest.mark.parametrize("with_validation", [False, True])
def test_a_run_hands_the_review_what_was_chosen(
    window, monkeypatch, tmp_path, settle, with_validation, schedule_only
):
    calls = []

    def review(path, **options):
        calls.append((path, options))
        return OutputFile("Review 260101_000000.xlsx", b"PK review")

    monkeypatch.setattr(sds, "run", review)
    window.sds_file.set_path(SDS)
    if with_validation:
        window.validation_file.set_path("C:/Downloads/Validations_STUDY01.zip")
    window.check_naming.setChecked(True)
    window.schedule_only.setChecked(schedule_only)
    window.page.output_folder.set_path(str(tmp_path))

    window.page.run_button.click()
    settle(window.task_runner)

    assert calls == [
        (
            SDS,
            {
                "validation": "C:/Downloads/Validations_STUDY01.zip"
                if with_validation
                else None,
                "check_naming": True,
                "schedule_only": schedule_only,
                "file_name": "STUDY01 Peer Review Automation Output",
            },
        )
    ]
    assert window.shell.busy.message() == (
        "Reviewing the schedule shell…"
        if schedule_only
        else "Reviewing the SDS workbook…"
    )
    assert (tmp_path / "Review 260101_000000.xlsx").read_bytes() == b"PK review"
    assert window.page.banner.kind() == "success"


@pytest.mark.parametrize("density", ["comfortable", "compact"])
def test_the_first_size_fits_the_page_and_a_message(
    tool_window, ini_settings, monkeypatch, tmp_path, settle, density
):
    """Even a three-line message: the saved file in a long, deep folder."""
    ini_settings.setValue(DENSITY_KEY, density)
    window = tool_window(review_app)
    monkeypatch.setattr(
        sds,
        "run",
        lambda path, **options: OutputFile(
            "STUDY01 Peer Review Automation Output 260101_000000.xlsx", b"PK"
        ),
    )
    # The message names the folder; a fixed one keeps its length the same on
    # every machine (pytest's own folders are much longer on some).
    monkeypatch.setattr(
        workflow_page,
        "save_output",
        lambda output, folder: Path(SAVED_IN) / output.name,
    )
    window.sds_file.set_path(SDS)
    window.page.output_folder.set_path(str(tmp_path))
    window.page.run_button.click()
    settle(window.task_runner)
    QApplication.processEvents()
    QApplication.processEvents()

    assert window.page.banner.kind() == "success"
    assert window.page.scroll_area.verticalScrollBar().maximum() == 0
