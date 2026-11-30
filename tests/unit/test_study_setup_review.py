"""Peer Review Automation's study setup review, check by check (made-up sheets)."""

import pandas as pd
import pytest

from peer_review_automation import study_setup

NONE = float("nan")

#: The signature definitions, as an SDS's Study Settings sheet names them.
METHOD = "Casebook Signature Definition : Method"
MEANING = "Casebook Signature Definition : Meaning"
STATEMENT = "Casebook Signature Definition : Statement"
CLOSEOUT_METHOD = "Study Closeout Signature Definition : Method"
CLOSEOUT_MEANING = "Study Closeout Signature Definition : Meaning"
CLOSEOUT_STATEMENT = "Study Closeout Signature Definition : Statement"
ATTEST = "By entering my password, I attest that I have verified the data."


def _settings(changes=None) -> pd.DataFrame:
    """A Study Settings sheet with the signatures defined, but for *changes*.

    *changes* maps a setting to its value; a value of None drops the row.
    """
    values = {
        "Study Name": "STUDY01",
        METHOD: "Electronic",
        MEANING: "Signed",
        STATEMENT: ATTEST,
        CLOSEOUT_METHOD: "Electronic",
        CLOSEOUT_MEANING: "Signed",
        CLOSEOUT_STATEMENT: ATTEST,
        "Enable Subject Transfer": "No",
    }
    values.update(changes or {})
    kept = {setting: value for setting, value in values.items() if value is not None}
    return pd.DataFrame({"Setting": list(kept), "Value": list(kept.values())})


def _plans(*tasks) -> pd.DataFrame:
    """A Review Plans sheet: a plan per task, with its task on its first row."""
    rows = []
    for task in tasks:
        rows += [
            {"Name": f"{task.strip()} Plan", "Review Task": task, "Form Name": "DM"},
            {"Name": "", "Review Task": "", "Form Name": "AE"},
        ]
    return pd.DataFrame(rows, columns=["Name", "Review Task", "Form Name"])


def _rules(*names) -> pd.DataFrame:
    """A Rules sheet with *names* and a rule that adds an event group."""
    return pd.DataFrame({"Name": ["S_ADDEG_egFUP", *names], "Action": ""})


def _sheets(settings=None, plans=None, rules=None) -> dict:
    """A study's setup sheets, set up as CCI builds them but for those given."""
    return {
        "Study Settings": _settings() if settings is None else settings,
        "Review Plans": _plans("SDV", "DMR") if plans is None else plans,
        "Rules": _rules("S_SETSS_ENROLLED", "S_SETSS_WITHDRAWN")
        if rules is None
        else rules,
    }


def _review(sheets):
    """The findings for *sheets*, as lists."""
    return study_setup.review_setup(sheets).values.tolist()


def _blank(setting):
    return [
        "Study Settings",
        setting,
        "Signature definition is missing",
        f"{setting} has no value",
    ]


def test_a_study_set_up_as_cci_builds_it_has_no_findings():
    assert _review(_sheets()) == []


def test_the_findings_sheet_has_its_columns_even_when_empty():
    findings = study_setup.review_setup(_sheets())

    assert list(findings.columns) == [
        "SDS Sheet",
        "Setting",
        "Type of Error",
        "Details",
    ]


def test_a_study_with_nothing_set_up_lists_it_all_in_sheet_order():
    """As the LTFU SDS of 11 November was: blank signatures, no plans, no rules."""
    settings = _settings(
        {
            setting: ""
            for setting in (
                METHOD,
                MEANING,
                STATEMENT,
                CLOSEOUT_METHOD,
                CLOSEOUT_MEANING,
                CLOSEOUT_STATEMENT,
            )
        }
    )

    assert _review(_sheets(settings, _plans(), _rules())) == [
        _blank(METHOD),
        _blank(MEANING),
        _blank(STATEMENT),
        _blank(CLOSEOUT_METHOD),
        _blank(CLOSEOUT_MEANING),
        _blank(CLOSEOUT_STATEMENT),
        [
            "Review Plans",
            "SDV",
            "Review plan is missing",
            "Review Plans has no plan with Review Task SDV",
        ],
        [
            "Review Plans",
            "DMR",
            "Review plan is missing",
            "Review Plans has no plan with Review Task DMR",
        ],
        [
            "Rules",
            "S_SETSS_ENROLLED",
            "Subject status rule is missing",
            "Rules has no S_SETSS_ENROLLED rule",
        ],
        [
            "Rules",
            "S_SETSS_WITHDRAWN",
            "Subject status rule is missing",
            "Rules has no S_SETSS_WITHDRAWN rule",
        ],
    ]


@pytest.mark.parametrize("blank", ["", "   ", NONE])
def test_a_blank_signature_definition_is_listed(blank):
    assert _review(_sheets(_settings({CLOSEOUT_MEANING: blank}))) == [
        _blank(CLOSEOUT_MEANING)
    ]


def test_a_signature_definition_not_in_study_settings_is_listed():
    assert _review(_sheets(_settings({METHOD: None}))) == [
        [
            "Study Settings",
            METHOD,
            "Signature definition is missing",
            f"Study Settings has no {METHOD} row",
        ]
    ]


def test_a_setting_listed_twice_is_defined_when_either_row_has_a_value():
    duplicate = pd.DataFrame({"Setting": [METHOD], "Value": [""]})

    assert _review(_sheets(pd.concat([_settings(), duplicate]))) == []


def test_spaces_round_a_setting_s_name_don_t_matter():
    settings = _settings({METHOD: None, f" {METHOD} ": "Electronic"})

    assert _review(_sheets(settings)) == []


@pytest.mark.parametrize(
    ("tasks", "missing"),
    [(("SDV",), ["DMR"]), (("DMR",), ["SDV"]), ((), ["SDV", "DMR"])],
)
def test_a_study_needs_an_sdv_and_a_dmr_plan(tasks, missing):
    findings = _review(_sheets(plans=_plans(*tasks)))

    assert [(row[1], row[2]) for row in findings] == [
        (task, "Review plan is missing") for task in missing
    ]


def test_spaces_round_a_review_task_don_t_matter():
    assert _review(_sheets(plans=_plans(" SDV ", "DMR"))) == []


def test_the_status_rules_are_found_by_their_exact_names():
    """S_SETSS_ENROLLED2 doesn't stand in for S_SETSS_ENROLLED."""
    rules = _rules("S_SETSS_ENROLLED2", " S_SETSS_WITHDRAWN ")

    assert _review(_sheets(rules=rules)) == [
        [
            "Rules",
            "S_SETSS_ENROLLED",
            "Subject status rule is missing",
            "Rules has no S_SETSS_ENROLLED rule",
        ]
    ]


def test_a_missing_setup_sheet_is_listed_and_the_others_are_still_checked():
    sheets = _sheets(rules=_rules("S_SETSS_ENROLLED"))
    del sheets["Review Plans"]

    assert _review(sheets) == [
        [
            "Review Plans",
            "n/a",
            "SDS sheet is missing",
            "The SDS has no Review Plans sheet",
        ],
        [
            "Rules",
            "S_SETSS_WITHDRAWN",
            "Subject status rule is missing",
            "Rules has no S_SETSS_WITHDRAWN rule",
        ],
    ]


def test_a_setup_sheet_without_a_column_it_needs_is_listed():
    sheets = _sheets(
        settings=pd.DataFrame({"Name": [METHOD], "Text": ["Electronic"]}),
        rules=_rules("S_SETSS_ENROLLED", "S_SETSS_WITHDRAWN").rename(
            columns={"Name": "Rule Name"}
        ),
    )

    assert _review(sheets) == [
        [
            "Study Settings",
            "n/a",
            "SDS column is missing",
            'Study Settings has no "Setting", "Value" columns',
        ],
        ["Rules", "n/a", "SDS column is missing", 'Rules has no "Name" column'],
    ]
