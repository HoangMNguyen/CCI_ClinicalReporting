"""Peer Review Automation's schedule review: the shell of an SDS's schedule.

The shell is the event groups and their events on the SDS workbook's
"Schedule - Tree" sheet; of the forms in each event, only their order and
the spaces in their labels and names are checked. :func:`review_schedule`
lists where the shell breaks CCI's build conventions, in schedule order.
Nothing here reads a file or touches Qt
(:func:`peer_review_automation.sds.read_schedule` reads the sheet).
"""

import math
import re

import pandas as pd

from peer_review_automation import spaces

#: The SDS workbook's sheet with the schedule: one row per event group,
#: event and form, in schedule order (each event under its group's row).
TREE_SHEET = "Schedule - Tree"
#: The review workbook's sheet with the findings, and its columns.
REVIEW_SHEET = "Schedule Review"
REVIEW_COLUMNS = ["Event Group", "Event", "Type of Error", "Details"]

#: The Schedule - Tree columns the review reads.
GROUP = "Event Group"
GROUP_NAME = "Event Group Name"
EVENT = "Event"
EVENT_NAME = "Event Name"
FORM = "Form"
TYPE = "Type"
REPEATS = "Repeats"
REPEAT_MAXIMUM = "RMax"
EXTERNAL_ID = "External ID"
SHORT_LABEL = "Short Label"
OFFSET_TYPE = "Event Window: Offset Type"
OVERDUE_DAYS = "Event Window: Overdue Days"
NO_FUTURE_DATE = "Event: No Future Date"
DYNAMIC_RULE = "Dynamic Rule"
TREE_COLUMNS = [
    GROUP,
    GROUP_NAME,
    EVENT,
    EVENT_NAME,
    FORM,
    TYPE,
    REPEATS,
    REPEAT_MAXIMUM,
    EXTERNAL_ID,
    SHORT_LABEL,
    OFFSET_TYPE,
    OVERDUE_DAYS,
    NO_FUTURE_DATE,
    DYNAMIC_RULE,
]
#: A column read when the sheet has it (every export so far does): a form
#: row's name, which tells forms apart (else their labels do).
FORM_NAME = "Form Name"

#: Every event's Overdue Days (a :data:`LOG` event needn't have any).
EXPECTED_OVERDUE_DAYS = 10
#: The Offset Type every event has; the SDS shows it as a blank cell.
NO_OFFSET = ("", "None")
#: A group the site adds when it's needed: it needn't be dynamic, and it
#: repeats (Repeats Yes, a Repeat Maximum above 1).
UNSCHEDULED = "Unscheduled"
#: An event that holds log forms: it needn't have Overdue Days.
LOG = "Log"
#: The words of a label, as form order compares them (no case, no
#: punctuation): runs of letters and runs of digits, so "CD4" is "cd", "4".
WORD = re.compile(r"[a-z]+|[0-9]+")
#: How CCI's names and Dynamic Rules start (the naming checks).
GROUP_PREFIX = "eg_"
EVENT_PREFIX = "ev_"
GROUP_RULE_PREFIX = "S_ADDEG_"
EVENT_RULE_PREFIX = "S_ADDEV_"


def review_schedule(tree: pd.DataFrame, *, check_naming: bool = False) -> pd.DataFrame:
    """The schedule's findings, one row each (:data:`REVIEW_COLUMNS`).

    *tree* is the Schedule - Tree sheet, read as text; blank cells may be ""
    or NaN. With *check_naming* the naming conventions are checked too.

    - Every event: Offset Type None, Overdue Days 10 (a Log event needn't
      have any), No Future Date Yes, and an External ID that matches its name.
    - The first event group that isn't Unscheduled isn't dynamic; every
      later one that isn't Unscheduled is. An Unscheduled group repeats.
    - In a group of several events, every event is dynamic.
    - A group's External ID matches its name; the event of a group of one
      has the group's label, and (for a group named eg_…) its name with ev_.
    - No label or name of a group, event or form has a stray space or other
      white space (:mod:`peer_review_automation.spaces`); each form is
      checked once, at the first event that has it.
    - An event's forms are in order: a Prompt form first, then A to Z,
      with "X Confirmation" just before "X".
    """
    groups = _groups(tree.fillna("").astype(str))
    first = next(
        (
            i
            for i, (group, _) in enumerate(groups)
            if _fixed(group[TYPE]) != UNSCHEDULED
        ),
        None,
    )
    findings = []
    seen = set()  # The forms already checked for spaces.
    for i, (group, events) in enumerate(groups):
        findings += _group_findings(group, first=i == first, check_naming=check_naming)
        for event, forms in events:
            findings += _event_findings(
                event,
                group,
                event_count=len(events),
                forms=[form[FORM] for form in forms],
                check_naming=check_naming,
            )
            for form in forms:
                name = _fixed(form.get(FORM_NAME, ""))
                key = (FORM_NAME, name) if name else (FORM, _fixed(form[FORM]))
                if key not in seen:
                    seen.add(key)
                    findings += _form_findings(form, group, event)
    return pd.DataFrame(findings, columns=REVIEW_COLUMNS)


def _groups(tree: pd.DataFrame) -> list:
    """The event groups in schedule order, each with its events and their forms.

    A row with a form is a form of the event above it; one with an event
    label or name is an event, of the group row above it; one with only a
    group label or name is a group. The casebook row, blank rows, and events
    or forms with nothing above them are left out. Each group comes as
    (group row, [(event row, [form rows]), ...]).
    """
    groups = []
    for row in tree.to_dict("records"):
        if _fixed(row[FORM]):
            if groups and groups[-1][1]:
                groups[-1][1][-1][1].append(row)
        elif _fixed(row[EVENT]) or _fixed(row[EVENT_NAME]):
            if groups:
                groups[-1][1].append((row, []))
        elif _fixed(row[GROUP]) or _fixed(row[GROUP_NAME]):
            groups.append((row, []))
    return groups


def _group_findings(group: dict, *, first: bool, check_naming: bool) -> list:
    """The findings on *group*'s own row (*first*: the first scheduled group)."""
    label, name = group[GROUP], group[GROUP_NAME]
    rules = _rules(group[DYNAMIC_RULE])
    found = []

    def add(kind, details):
        found.append([label, "n/a", kind, details])

    if first and rules:
        add(
            "First Event Group is dynamic",
            f"Event Group Name: {name} is the first event group but has "
            f"Dynamic Rule {', '.join(rules)}",
        )
    elif not first and _fixed(group[TYPE]) != UNSCHEDULED and not rules:
        add(
            "Event Group is not dynamic",
            f"Event Group Name: {name} has no Dynamic Rule",
        )
    if _fixed(group[TYPE]) == UNSCHEDULED and not _repeats(group):
        add(
            "Unscheduled Event Group does not repeat",
            f"Event Group Name: {name} | Repeats: {_fixed(group[REPEATS]) or 'blank'} "
            f"| Repeat Maximum: {_fixed(group[REPEAT_MAXIMUM]) or 'blank'}",
        )
    if group[EXTERNAL_ID] != name:
        add(
            "Event Group Name and External ID not matching",
            f"Event Group Name: {name} | External ID: {group[EXTERNAL_ID] or 'blank'}",
        )
    for kind, details in spaces.findings(
        labels=[(GROUP, label)],
        names=[(GROUP_NAME, name), (EXTERNAL_ID, group[EXTERNAL_ID])],
    ):
        add(kind, details)
    if check_naming:
        if not name.startswith(GROUP_PREFIX):
            add(
                "Wrong Event Group Name",
                f"Event Group Name: {name} doesn't have {GROUP_PREFIX} as the first "
                "three characters",
            )
        expected = GROUP_RULE_PREFIX + name.replace("_", "")
        if rules and expected not in rules:
            add(
                "Wrong Event Group Dynamic Rule name",
                f"Event Group Name: {name} | Dynamic Rule: {', '.join(rules)} "
                f"(expected {expected})",
            )
    return found


def _event_findings(
    event: dict, group: dict, *, event_count: int, forms: list, check_naming: bool
) -> list:
    """The findings on *event*, one of *event_count* events in *group*.

    *forms* are the event's form labels, in the schedule's order.
    """
    group_label, group_name = group[GROUP], group[GROUP_NAME]
    label, name = event[EVENT], event[EVENT_NAME]
    rules = _rules(event[DYNAMIC_RULE])
    found = []

    def add(kind, details):
        found.append([group_label, label, kind, details])

    offset_type = _fixed(event[OFFSET_TYPE])
    if offset_type not in NO_OFFSET:
        add(
            "Event Offset Type is not None",
            f"Event Name: {name} | Offset Type: {offset_type}",
        )
    if _fixed(event[TYPE]) != LOG and not _overdue_days_ok(event[OVERDUE_DAYS]):
        add(
            "Event Overdue Days is not 10",
            f"Event Name: {name} | Overdue Days: {_fixed(event[OVERDUE_DAYS]) or 'blank'}",
        )
    no_future_date = _fixed(event[NO_FUTURE_DATE])
    if no_future_date != "Yes":
        add(
            "Event No Future Date is not Yes",
            f"Event Name: {name} | No Future Date: {no_future_date or 'blank'}",
        )
    if event_count > 1 and not rules:
        add(
            "Event is not dynamic",
            f"Event Name: {name} is 1 of {event_count} events in {group_name} but has "
            "no Dynamic Rule",
        )
    if event[EXTERNAL_ID] != name:
        add(
            "Event Name and External ID not matching",
            f"Event Name: {name} | External ID: {event[EXTERNAL_ID] or 'blank'}",
        )
    if event_count == 1:
        if _even(label) != _even(group_label):
            add(
                "Event label not matching its Event Group",
                f"Event Group: {group_label} | Event: {label}",
            )
        # A group not named eg_… gives no name to expect (naming flags it).
        if group_name.startswith(GROUP_PREFIX):
            expected = EVENT_PREFIX + group_name[len(GROUP_PREFIX) :]
            if name != expected:
                add(
                    "Event Name not matching its Event Group",
                    f"Event Name: {name} (expected {expected})",
                )
    for kind, details in spaces.findings(
        labels=[(EVENT, label), (SHORT_LABEL, event[SHORT_LABEL])],
        names=[(EVENT_NAME, name), (EXTERNAL_ID, event[EXTERNAL_ID])],
    ):
        add(kind, details)
    expected = _form_order(forms)
    if expected != forms:
        add(
            "Forms not in order",
            f"Event Name: {name} | Expected: {', '.join(map(_even, expected))}",
        )
    if check_naming:
        if not name.startswith(EVENT_PREFIX):
            add(
                "Wrong Event Name",
                f"Event Name: {name} doesn't have {EVENT_PREFIX} as the first three "
                "characters",
            )
        wrong = [rule for rule in rules if not rule.startswith(EVENT_RULE_PREFIX)]
        if wrong:
            add(
                "Wrong Event Dynamic Rule name",
                f"Event Name: {name} | Dynamic Rule: {', '.join(wrong)} doesn't start "
                f"with {EVENT_RULE_PREFIX}",
            )
    return found


def _form_findings(form: dict, group: dict, event: dict) -> list:
    """The space findings on *form*, listed at *event* of *group*.

    That's the event where the form first appears. Its label and Short Label
    are checked, and its name if the sheet has the Form Name column.
    """
    name = form.get(FORM_NAME)
    shown = spaces.shown(name.strip()) if name else ""
    return [
        [group[GROUP], event[EVENT], kind, details]
        for kind, details in spaces.findings(
            labels=[(FORM, form[FORM]), (SHORT_LABEL, form[SHORT_LABEL])],
            names=[] if name is None else [(FORM_NAME, name)],
            prefix=f"{FORM_NAME}: {shown} | " if shown else "",
        )
    ]


def _form_order(forms: list) -> list:
    """*forms* (labels) in CCI's order.

    A form with "Prompt" among its words first; then A to Z by words, with
    case, punctuation and spacing ignored and numbers compared as numbers;
    "X Confirmation" just before "X" when the event has X. The sort is
    stable, so forms that compare equal keep their order.
    """
    present = {tuple(WORD.findall(form.lower())) for form in forms}

    def key(form):
        words = WORD.findall(form.lower())
        prompt = 0 if "prompt" in words else 1
        if words[-1:] == ["confirmation"] and tuple(words[:-1]) in present:
            return prompt, _by_number(words[:-1]), 0
        return prompt, _by_number(words), 1

    return sorted(forms, key=key)


def _by_number(words: list) -> list:
    """*words* to sort with, numbers as numbers ("2" before "10")."""
    return [(0, int(word), "") if word.isdigit() else (1, 0, word) for word in words]


def _fixed(cell: str) -> str:
    """A cell of fixed values (Type, Yes/No, ...) as compared: no spaces round it."""
    return cell.strip()


def _rules(cell: str) -> list:
    """The Dynamic Rules a cell names (a comma-separated list)."""
    return [rule.strip() for rule in cell.split(",") if rule.strip()]


def _repeats(group: dict) -> bool:
    """Whether *group* can be added more than once.

    That is Repeats Yes and a finite Repeat Maximum above 1.
    """
    try:
        maximum = float(group[REPEAT_MAXIMUM])
    except ValueError:
        return False
    return _fixed(group[REPEATS]) == "Yes" and math.isfinite(maximum) and maximum > 1


def _overdue_days_ok(cell: str) -> bool:
    """Whether *cell* holds :data:`EXPECTED_OVERDUE_DAYS` ("10" or "10.0")."""
    try:
        return float(cell) == EXPECTED_OVERDUE_DAYS
    except ValueError:
        return False


def _even(label: str) -> str:
    """*label* with its spacing evened out (for comparing labels)."""
    return " ".join(label.split())
