"""Peer Review Automation's schedule review, check by check (made-up schedules)."""

import pandas as pd
import pytest

from peer_review_automation import schedule

NONE = float("nan")


def _group(label, name, *, type="EDC", rule="", external_id=None, **cells):
    """A group row of the Schedule - Tree sheet."""
    return {
        schedule.GROUP: label,
        schedule.GROUP_NAME: name,
        schedule.TYPE: type,
        schedule.DYNAMIC_RULE: rule,
        schedule.EXTERNAL_ID: name if external_id is None else external_id,
        **cells,
    }


def _event(group, label, name, *, type="EDC", rule="", short_label=None, **cells):
    """An event row under *group* (a :func:`_group` row), as Medidata writes it."""
    return {
        schedule.GROUP: group[schedule.GROUP],
        schedule.GROUP_NAME: group[schedule.GROUP_NAME],
        schedule.EVENT: label,
        schedule.EVENT_NAME: name,
        schedule.TYPE: type,
        schedule.DYNAMIC_RULE: rule,
        schedule.EXTERNAL_ID: name,
        schedule.SHORT_LABEL: label if short_label is None else short_label,
        schedule.OFFSET_TYPE: "",
        schedule.OVERDUE_DAYS: "10",
        schedule.NO_FUTURE_DATE: "Yes",
        **cells,
    }


def _form(event, form):
    """A form row under *event*: not part of the shell, never reviewed."""
    return {
        **event,
        schedule.FORM: form,
        schedule.NO_FUTURE_DATE: "",
        schedule.OVERDUE_DAYS: "",
    }


def _review(*rows, check_naming=False):
    """The findings for a sheet of *rows* (blank cells as ""), as lists."""
    tree = pd.DataFrame(rows, columns=schedule.TREE_COLUMNS).fillna("")
    return schedule.review_schedule(tree, check_naming=check_naming).values.tolist()


#: A schedule as CCI builds it, with every exception the checks allow.
DELIVERABLE = _group("Deliverable 1", "eg_DELIV", type="Unscheduled")
STATUS = _group("Subject Status", "eg_STATUS")
FOLLOW_UP = _group("Follow-up", "eg_FUP", rule="S_ADDEG_egFUP")
LOGS = _group("Common Forms", "eg_LOGS", rule="S_ADDEG_egLOGS")
UNSCHEDULED = _group("Unscheduled Visit", "eg_UNSCE", type="Unscheduled")


def _clean_rows():
    month_3 = _event(FOLLOW_UP, "Month 3", "ev_FUPM3", rule="S_ADDEV_FUPM3")
    return [
        {},  # The casebook row (only its number).
        DELIVERABLE,  # Unscheduled, before the first scheduled group.
        _event(DELIVERABLE, "Deliverable 1", "ev_DELIV"),
        STATUS,  # The first scheduled group: not dynamic.
        _event(STATUS, "Subject Status", "ev_STATUS", type="Enrolled"),
        FOLLOW_UP,
        month_3,
        _form(month_3, "Physical Exam"),
        _event(
            FOLLOW_UP,
            "Month 6",
            "ev_FUPM6",
            rule="S_ADDEV_FUPM6",
            **{schedule.OFFSET_TYPE: "None", schedule.OVERDUE_DAYS: "10.0"},
        ),
        LOGS,
        _event(
            LOGS, "Common Forms", "ev_LOGS", type="Log", **{schedule.OVERDUE_DAYS: ""}
        ),
        {},  # A blank row.
        UNSCHEDULED,  # Added by the site: not dynamic.
        _event(UNSCHEDULED, "Unscheduled Visit", "ev_UNSCE"),
    ]


def test_a_schedule_as_cci_builds_it_has_no_findings():
    assert _review(*_clean_rows()) == []
    assert _review(*_clean_rows(), check_naming=True) == []


def test_the_findings_sheet_has_its_columns_even_when_empty():
    tree = pd.DataFrame(_clean_rows(), columns=schedule.TREE_COLUMNS).fillna("")

    findings = schedule.review_schedule(tree)

    assert list(findings.columns) == [
        "Event Group",
        "Event",
        "Type of Error",
        "Details",
    ]


def test_an_event_needs_offset_type_none():
    event = _event(
        STATUS,
        "Subject Status",
        "ev_STATUS",
        **{schedule.OFFSET_TYPE: "Previous Event"},
    )

    assert _review(STATUS, event) == [
        [
            "Subject Status",
            "Subject Status",
            "Event Offset Type is not None",
            "Event Name: ev_STATUS | Offset Type: Previous Event",
        ]
    ]


@pytest.mark.parametrize(
    ("days", "shown"),
    [("", "blank"), ("5", "5"), ("ten", "ten"), ("nan", "nan"), ("inf", "inf")],
)
def test_an_event_needs_10_overdue_days(days, shown):
    event = _event(
        STATUS, "Subject Status", "ev_STATUS", **{schedule.OVERDUE_DAYS: days}
    )

    assert _review(STATUS, event) == [
        [
            "Subject Status",
            "Subject Status",
            "Event Overdue Days is not 10",
            f"Event Name: ev_STATUS | Overdue Days: {shown}",
        ]
    ]


@pytest.mark.parametrize("days", ["10", "10.0", " 10 ", "1e1"])
def test_10_overdue_days_however_written_pass(days):
    event = _event(
        STATUS, "Subject Status", "ev_STATUS", **{schedule.OVERDUE_DAYS: days}
    )

    assert _review(STATUS, event) == []


@pytest.mark.parametrize(("value", "shown"), [("No", "No"), ("", "blank")])
def test_an_event_needs_no_future_date_yes(value, shown):
    event = _event(
        STATUS, "Subject Status", "ev_STATUS", **{schedule.NO_FUTURE_DATE: value}
    )

    assert _review(STATUS, event) == [
        [
            "Subject Status",
            "Subject Status",
            "Event No Future Date is not Yes",
            f"Event Name: ev_STATUS | No Future Date: {shown}",
        ]
    ]


def test_a_log_event_needs_no_overdue_days_but_the_rest():
    event = _event(
        LOGS,
        "Common Forms",
        "ev_LOGS",
        type="Log",
        **{
            schedule.OFFSET_TYPE: "Previous Event",
            schedule.OVERDUE_DAYS: "",
            schedule.NO_FUTURE_DATE: "No",
        },
    )

    assert _review(
        STATUS, _event(STATUS, "Subject Status", "ev_STATUS"), LOGS, event
    ) == [
        [
            "Common Forms",
            "Common Forms",
            "Event Offset Type is not None",
            "Event Name: ev_LOGS | Offset Type: Previous Event",
        ],
        [
            "Common Forms",
            "Common Forms",
            "Event No Future Date is not Yes",
            "Event Name: ev_LOGS | No Future Date: No",
        ],
    ]


def test_every_scheduled_group_after_the_first_is_dynamic():
    static = _group("Screening", "eg_SCR")

    assert _review(
        STATUS,
        _event(STATUS, "Subject Status", "ev_STATUS"),
        static,
        _event(static, "Screening", "ev_SCR"),
        UNSCHEDULED,
        _event(UNSCHEDULED, "Unscheduled Visit", "ev_UNSCE"),
    ) == [
        [
            "Screening",
            "n/a",
            "Event Group is not dynamic",
            "Event Group Name: eg_SCR has no Dynamic Rule",
        ]
    ]


def test_the_first_scheduled_group_is_not_dynamic():
    dynamic = _group("Subject Status", "eg_STATUS", rule="S_ADDEG_egSTATUS")

    assert _review(
        DELIVERABLE,
        _event(DELIVERABLE, "Deliverable 1", "ev_DELIV"),
        dynamic,
        _event(dynamic, "Subject Status", "ev_STATUS"),
    ) == [
        [
            "Subject Status",
            "n/a",
            "First Event Group is dynamic",
            "Event Group Name: eg_STATUS is the first event group but has Dynamic Rule "
            "S_ADDEG_egSTATUS",
        ]
    ]


@pytest.mark.parametrize(
    "group", [FOLLOW_UP, _group("Repeat Visit", "eg_RPT", type="Unscheduled")]
)
def test_each_event_of_a_group_of_several_is_dynamic(group):
    rows = [
        STATUS,
        _event(STATUS, "Subject Status", "ev_STATUS"),
        group,
        _event(group, "Day 1", "ev_DAY1"),
        _event(group, "Day 4", "ev_DAY4", rule="S_ADDEV_DAY4"),
    ]

    assert _review(*rows) == [
        [
            group[schedule.GROUP],
            "Day 1",
            "Event is not dynamic",
            f"Event Name: ev_DAY1 is 1 of 2 events in {group[schedule.GROUP_NAME]} but has "
            "no Dynamic Rule",
        ]
    ]


def test_external_ids_match_the_names():
    group = _group("Subject Status", "eg_STATUS", external_id="eg_STAT")
    event = _event(group, "Subject Status", "ev_STATUS", **{schedule.EXTERNAL_ID: ""})

    assert _review(group, event) == [
        [
            "Subject Status",
            "n/a",
            "Event Group Name and External ID not matching",
            "Event Group Name: eg_STATUS | External ID: eg_STAT",
        ],
        [
            "Subject Status",
            "Subject Status",
            "Event Name and External ID not matching",
            "Event Name: ev_STATUS | External ID: blank",
        ],
    ]


def test_the_event_of_a_group_of_one_has_its_label_and_name():
    group = _group("Common Forms - Sujbect Disposition", "eg_DISP")
    event = _event(group, "Common Forms - Subject Disposition", "ev_DISPO")

    assert _review(group, event) == [
        [
            "Common Forms - Sujbect Disposition",
            "Common Forms - Subject Disposition",
            "Event label not matching its Event Group",
            "Event Group: Common Forms - Sujbect Disposition | Event: Common Forms - "
            "Subject Disposition",
        ],
        [
            "Common Forms - Sujbect Disposition",
            "Common Forms - Subject Disposition",
            "Event Name not matching its Event Group",
            "Event Name: ev_DISPO (expected ev_DISP)",
        ],
    ]


def test_labels_have_no_extra_spaces_and_say_so_once_a_row():
    group = _group("Primary Follow-up ", "eg_PFUP")
    event = _event(group, " Primary  Follow-up", "ev_PFUP")

    assert _review(group, event) == [
        [
            "Primary Follow-up ",
            "n/a",
            "Extra spaces in label",
            'Event Group: "Primary Follow-up "',
        ],
        [
            "Primary Follow-up ",
            " Primary  Follow-up",
            "Extra spaces in label",
            'Event: " Primary  Follow-up" | Short Label: " Primary  Follow-up"',
        ],
    ]


def test_the_naming_conventions_are_checked_when_asked():
    """A group not named eg_… gives its event no name to match."""
    group = _group("Screening", "SCR", rule="ADD_SCR, S_ADDEG_SCR2")
    event = _event(group, "Screening", "SCREEN", rule="S_ADDEV_SCR,ADD_SCR")
    rows = [STATUS, _event(STATUS, "Subject Status", "ev_STATUS"), group, event]

    assert _review(*rows) == []
    assert _review(*rows, check_naming=True) == [
        [
            "Screening",
            "n/a",
            "Wrong Event Group Name",
            "Event Group Name: SCR doesn't have eg_ as the first three characters",
        ],
        [
            "Screening",
            "n/a",
            "Wrong Event Group Dynamic Rule name",
            "Event Group Name: SCR | Dynamic Rule: ADD_SCR, S_ADDEG_SCR2 (expected S_ADDEG_SCR)",
        ],
        [
            "Screening",
            "Screening",
            "Wrong Event Name",
            "Event Name: SCREEN doesn't have ev_ as the first three characters",
        ],
        [
            "Screening",
            "Screening",
            "Wrong Event Dynamic Rule name",
            "Event Name: SCREEN | Dynamic Rule: ADD_SCR doesn't start with S_ADDEV_",
        ],
    ]


def test_a_rule_list_with_the_expected_rule_is_named_well():
    group = _group("Screening", "eg_SCR", rule=" ADD_SCR ,S_ADDEG_egSCR")

    assert (
        _review(
            STATUS,
            _event(STATUS, "Subject Status", "ev_STATUS"),
            group,
            _event(group, "Screening", "ev_SCR"),
            check_naming=True,
        )
        == []
    )


@pytest.mark.parametrize(
    ("rule", "found"), [("S_ADDEG_egLTFU2", False), ("S_ADDEG_egLTFU_2", True)]
)
def test_a_group_rule_drops_every_underscore_of_the_name(rule, found):
    group = _group("LTFU Part 2", "eg_LTFU_2", rule=rule)
    rows = [
        STATUS,
        _event(STATUS, "Subject Status", "ev_STATUS"),
        group,
        _event(group, "LTFU Part 2", "ev_LTFU_2"),
    ]

    assert _review(*rows, check_naming=True) == (
        [
            [
                "LTFU Part 2",
                "n/a",
                "Wrong Event Group Dynamic Rule name",
                f"Event Group Name: eg_LTFU_2 | Dynamic Rule: {rule} "
                "(expected S_ADDEG_egLTFU2)",
            ]
        ]
        if found
        else []
    )


def test_with_every_group_unscheduled_none_is_the_first():
    """So none needs a rule, and none is told off for having one."""
    dynamic = _group(
        "Unscheduled Visit", "eg_UNSCE", type="Unscheduled", rule="S_ADDEG_egUNSCE"
    )
    other = _group("Repeat Visit", "eg_RPT", type="Unscheduled")

    assert (
        _review(
            dynamic,
            _event(dynamic, "Unscheduled Visit", "ev_UNSCE"),
            other,
            _event(other, "Repeat Visit", "ev_RPT"),
        )
        == []
    )


def test_an_event_with_a_blank_label_is_still_an_event():
    """Rows are told apart by label or name, so the group keeps all three events."""
    rows = [
        STATUS,
        _event(STATUS, "Subject Status", "ev_STATUS"),
        FOLLOW_UP,
        _event(FOLLOW_UP, "Month 3", "ev_FUPM3", rule="S_ADDEV_FUPM3"),
        _event(FOLLOW_UP, "", "ev_FUPM6", rule="S_ADDEV_FUPM6"),
        _event(FOLLOW_UP, "Month 9", "ev_FUPM9", rule="S_ADDEV_FUPM9"),
    ]

    assert _review(*rows) == []


def test_a_group_with_a_blank_label_is_still_a_group():
    nameless = _group("", "eg_SCR")

    assert _review(
        STATUS,
        _event(STATUS, "Subject Status", "ev_STATUS"),
        nameless,
        _event(nameless, "Screening", "ev_SCR"),
    ) == [
        [
            "",
            "n/a",
            "Event Group is not dynamic",
            "Event Group Name: eg_SCR has no Dynamic Rule",
        ],
        [
            "",
            "Screening",
            "Event label not matching its Event Group",
            "Event Group:  | Event: Screening",
        ],
    ]


def test_events_belong_to_the_group_row_above_them():
    """Two groups with one name: each keeps its own events."""
    first = _group("Visit", "eg_VISIT", rule="S_ADDEG_egVISIT")
    second = _group("Visit", "eg_VISIT", rule="S_ADDEG_egVISIT")

    assert (
        _review(
            STATUS,
            _event(STATUS, "Subject Status", "ev_STATUS"),
            first,
            _event(first, "Visit", "ev_VISIT"),
            second,
            _event(second, "Visit", "ev_VISIT"),
        )
        == []
    )


def test_an_error_cell_reads_as_blank():
    """Excel's error cells come back as NaN even when read as text."""
    event = _event(
        STATUS, "Subject Status", "ev_STATUS", **{schedule.OVERDUE_DAYS: NONE}
    )
    tree = pd.DataFrame([STATUS, event], columns=schedule.TREE_COLUMNS)

    findings = schedule.review_schedule(tree).values.tolist()

    assert findings == [
        [
            "Subject Status",
            "Subject Status",
            "Event Overdue Days is not 10",
            "Event Name: ev_STATUS | Overdue Days: blank",
        ]
    ]


def test_a_row_s_findings_come_in_a_fixed_order():
    group = _group("Screening ", "eg_SCR")
    event = _event(
        group,
        "Screening",
        "ev_SCR",
        **{
            schedule.OFFSET_TYPE: "Specific Event",
            schedule.OVERDUE_DAYS: "",
            schedule.NO_FUTURE_DATE: "No",
            schedule.EXTERNAL_ID: "ev_X",
        },
    )

    kinds = [
        row[2]
        for row in _review(
            STATUS, _event(STATUS, "Subject Status", "ev_STATUS"), group, event
        )
    ]

    assert kinds == [
        "Event Group is not dynamic",
        "Extra spaces in label",
        "Event Offset Type is not None",
        "Event Overdue Days is not 10",
        "Event No Future Date is not Yes",
        "Event Name and External ID not matching",
    ]
