"""Peer Review Automation's study setup review: what a study needs set up.

:func:`review_setup` lists what's missing from the setup on the SDS
workbook's Study Settings, Review Plans and Rules sheets: the signature
definitions, the SDV and DMR review plans, and the rules that set a
subject's status to Enrolled and to Withdrawn. Nothing here reads a file or
touches Qt (:func:`peer_review_automation.sds.read_sds` reads the sheets).
"""

import pandas as pd

#: The review workbook's sheet with the findings, and its columns.
REVIEW_SHEET = "Study Setup Review"
REVIEW_COLUMNS = ["SDS Sheet", "Setting", "Type of Error", "Details"]

#: The SDS workbook's sheets the review reads, and the columns it reads.
SETTINGS_SHEET = "Study Settings"
PLANS_SHEET = "Review Plans"
RULES_SHEET = "Rules"
SETUP_COLUMNS = {
    SETTINGS_SHEET: ["Setting", "Value"],
    PLANS_SHEET: ["Review Task"],
    RULES_SHEET: ["Name"],
}
SETUP_SHEETS = list(SETUP_COLUMNS)

#: The Study Settings rows that define the signatures: each needs a value.
SIGNATURE_SETTINGS = [
    f"{signature} Signature Definition : {part}"
    for signature in ("Casebook", "Study Closeout")
    for part in ("Method", "Meaning", "Statement")
]
#: The review plans a study needs, by Review Task (which only a plan's
#: first row has).
REVIEW_TASKS = ["SDV", "DMR"]
#: The rules that set a subject's status to Enrolled and to Withdrawn, by
#: their exact names (S_SETSS_ENROLLED2 isn't S_SETSS_ENROLLED).
STATUS_RULES = ["S_SETSS_ENROLLED", "S_SETSS_WITHDRAWN"]


def review_setup(sheets: dict) -> pd.DataFrame:
    """The study setup's findings, one row each (:data:`REVIEW_COLUMNS`).

    *sheets* holds the SDS workbook's sheets by name (others are ignored),
    read as text; blank cells may be "" or NaN. A setup sheet the SDS
    doesn't have, or one without a column the review reads, is a finding
    itself, and its checks are skipped.

    - Study Settings: each signature definition has a value.
    - Review Plans: a plan has Review Task SDV, and one has DMR.
    - Rules: there are S_SETSS_ENROLLED and S_SETSS_WITHDRAWN.
    """
    findings = []
    for sheet, check in (
        (SETTINGS_SHEET, _signature_findings),
        (PLANS_SHEET, _plan_findings),
        (RULES_SHEET, _rule_findings),
    ):
        frame = sheets.get(sheet)
        if frame is None:
            findings.append(
                [sheet, "n/a", "SDS sheet is missing", f"The SDS has no {sheet} sheet"]
            )
            continue
        missing = [
            column for column in SETUP_COLUMNS[sheet] if column not in frame.columns
        ]
        if missing:
            names = ", ".join(f'"{column}"' for column in missing)
            columns = "column" if len(missing) == 1 else "columns"
            findings.append(
                [
                    sheet,
                    "n/a",
                    "SDS column is missing",
                    f"{sheet} has no {names} {columns}",
                ]
            )
            continue
        findings += check(frame.fillna("").astype(str))
    return pd.DataFrame(findings, columns=REVIEW_COLUMNS)


def _signature_findings(settings: pd.DataFrame) -> list:
    """The signature definitions Study Settings doesn't list, or leaves blank."""
    listed = {setting.strip() for setting in settings["Setting"]}
    filled = {
        setting.strip()
        for setting, value in zip(settings["Setting"], settings["Value"])
        if value.strip()
    }
    found = []
    for setting in SIGNATURE_SETTINGS:
        if setting not in listed:
            details = f"{SETTINGS_SHEET} has no {setting} row"
        elif setting not in filled:
            details = f"{setting} has no value"
        else:
            continue
        found.append(
            [SETTINGS_SHEET, setting, "Signature definition is missing", details]
        )
    return found


def _plan_findings(plans: pd.DataFrame) -> list:
    """The review plans, by Review Task, that Review Plans doesn't have."""
    tasks = {task.strip() for task in plans["Review Task"]}
    return [
        [
            PLANS_SHEET,
            task,
            "Review plan is missing",
            f"{PLANS_SHEET} has no plan with Review Task {task}",
        ]
        for task in REVIEW_TASKS
        if task not in tasks
    ]


def _rule_findings(rules: pd.DataFrame) -> list:
    """The subject status rules that Rules doesn't have."""
    names = {name.strip() for name in rules["Name"]}
    return [
        [
            RULES_SHEET,
            rule,
            "Subject status rule is missing",
            f"{RULES_SHEET} has no {rule} rule",
        ]
        for rule in STATUS_RULES
        if rule not in names
    ]
