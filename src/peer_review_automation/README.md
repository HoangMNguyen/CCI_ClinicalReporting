# Peer Review Automation

Reviews a Medidata **SDS (Study Design Spec)**, its forms and study setup or
only the shell of its schedule, and lists every problem it finds in an
error-report workbook.

Run it from the repository root once the environment is
[set up](../../README.md#setup):

```bash
python -m peer_review_automation
```

## Using it

One page: **SDS peer review**. Choose the SDS ZIP as Medidata hands it out
(or the `…-Design_Specifications_….xlsx` workbook in it) and, optionally,
Rave's validation report (its Validations ZIP, or the CSV in it). Switch on
the naming-convention checks if you want them, and **Only review the schedule
shell** to check the schedule instead of the forms and the study setup.
Choose an output folder, change the suggested file name if you like, and
Run. Every finding goes to a workbook named, by default, after the SDS file
(its name up to the first "-", usually the study):
`<that name> Peer Review Automation Output YYMMDD_HHMMSS.xlsx`, never over an
existing file.

### Form checks ("Form Definition Review" sheet)

The SDS's `Form Definitions` and `Codelists` sheets (and `Unit Codelists`,
when it has one) are checked for:

- Item names longer than 32 characters.
- Fields not marked Required (excluding Label/Boolean types).
- Date fields missing the "No Future Date" flag.
- Item/Item Group names not matching their External ID.
- Item groups whose Visual Group or Header Visible isn't Yes.
- Codelist display types (picklist vs. other) inconsistent with the number
  of visible options.
- Controlling Item Values that aren't codes in the controlling item's
  codelist (a hidden code counts), on items and item groups.
- Stray spaces, tabs and other white space (see
  [Stray spaces](#stray-spaces-both-reviews)) in each form's label, Short
  Label and name, on its first row; each item group's label, name and
  External ID, on its first row; each item's label, Short Label, name and
  External ID, once per item group; and each codelist's and unit codelist's
  choice labels, name and External ID, on the first item that uses it.
- Optional naming-convention checks via the switch:
  - `CL_`/`DT_`/`NM_`/`TX_`/... prefixes and help-text `YH`/`NH` markers;
  - label and item group names: `NA` as the 7th and 8th letters, item
    groups starting with `IG`, and `WIHLPLABEL`/`INFLABEL`/`WARLABEL` in
    the names of help, informational and warning labels;
  - codelist and unit attachments matching item names;
  - shared vs. not shared: the `YS`/`NS` right after a name's prefix
    (`CL_YS_…`; one in a codelist part, `…_cl_NS_…`, doesn't count). An
    item in more than one item group is shared (reused across forms in one
    item group, it isn't), a codelist used by more than one item is, and an
    item group in more than one form is. An item's YS/NS finding is listed
    once, on its first row.

### Study setup checks ("Study Setup Review" sheet)

With the form checks (not with **Only review the schedule shell**), the
SDS's `Study Settings`, `Review Plans` and `Rules` sheets are checked for:

- A value in each Casebook and Study Closeout signature definition (Method,
  Meaning and Statement).
- A review plan with Review Task SDV, and one with DMR.
- The rules `S_SETSS_ENROLLED` and `S_SETSS_WITHDRAWN`, by exact name
  (`S_SETSS_ENROLLED2` doesn't count).

An SDS without one of these sheets, or a column the checks read, is still
reviewed; the sheet lists what's missing.

### Schedule shell checks ("Schedule Review" sheet)

With **Only review the schedule shell** on, only the SDS's `Schedule - Tree`
sheet is read: its event groups and events, and of the forms in them only
their order and the spaces in their labels and names. The findings come in
schedule order.

- Every event has Offset Type None, Overdue Days 10 and No Future Date Yes.
  An event of Type Log needn't have Overdue Days.
- The first event group that isn't Unscheduled isn't dynamic, and every
  later one has a Dynamic Rule. Unscheduled groups, which the site adds,
  needn't be dynamic.
- An Unscheduled group can be added more than once: Repeats Yes and a
  Repeat Maximum above 1.
- In a group of several events, every event has a Dynamic Rule.
- Event groups' and events' External IDs match their names.
- The event of a group of one has the group's label and, for a group named
  `eg_…`, its name with `ev_` (`eg_STATUS` → `ev_STATUS`).
- No stray spaces, tabs or other white space (see
  [Stray spaces](#stray-spaces-both-reviews)) in an event group's label,
  name and External ID, an event's label, Short Label, name and External
  ID, or a form's label, Short Label and name (each form once, at the first
  event that has it).
- Each event's forms are in order: a form with the word "Prompt" in its
  label first, then A to Z by words (case and punctuation ignored, numbers
  as numbers), with "X Confirmation" just before X when the event has X.
- Optional naming-convention checks via the switch: names start with
  `eg_`/`ev_`, a dynamic group has the rule `S_ADDEG_` plus its name without
  "_" (`eg_LTFU` → `S_ADDEG_egLTFU`), and an event's rules start with
  `S_ADDEV_`.

### Stray spaces (both reviews)

Labels and names are checked for:

- **Extra spaces** ("Extra spaces in label" or "... in name"): a space at the
  start or end, or two spaces in a row. Two spaces right after a full stop,
  colon or question mark (between sentences) are fine; three aren't.
- **Tabs and other white space** ("Tab or other white space in label" or
  "... in name"): a tab, line break, non-breaking space or any other white
  space, or an invisible zero-width character, anywhere in the text. The
  details name each one: `"Response for[tab]Extramedullary Disease"`.

Each object gets one finding per type, listing each of its labels or names
that breaks the rule. A blank cell, or one of only white space, isn't
flagged, and help text isn't checked.

### Rave's validation report ("Validation Review" sheet)

Optional, with either review: Rave's validation report, with a built-in
ignore list for known-acceptable error names.

A problem with an input names the file it is about: one that is gone or
can't be opened, a ZIP without the SDS workbook (or with several), a workbook
without the sheet the review reads, a validation report without its columns,
or a sheet without a column a check needs.

## Scripting it

The review is `run()` in `src/peer_review_automation/sds.py`: it takes the
files (paths or open files: the ZIPs, or the files in them) and returns the
workbook as an `OutputFile`, without touching a folder.

```python
from peer_review_automation import sds

output = sds.run(
    "STUDY01-Design_Specifications_010120261200.zip",
    validation="Validations_STUDY01_010120261200.zip",
    check_naming=True,  # add schedule_only=True to review only the schedule's shell
)
with open(output.name, "wb") as file:
    file.write(output.data)
```

## Package layout

```text
src/peer_review_automation/
  __main__.py                  # runtime entry: python -m peer_review_automation
  app.py                       # the window: one WorkflowPage
  sds.py                       # run(): reads the inputs, checks the forms, writes the workbook; Qt-free
  schedule.py                  # the schedule shell checks; Qt-free
  spaces.py                    # the stray-space rules both reviews use; Qt-free
  study_setup.py               # the study setup checks; Qt-free
```
