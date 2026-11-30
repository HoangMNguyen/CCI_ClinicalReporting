# Peer Review Automation

Reviews a Medidata **SDS (Study Design Spec)**, its forms or only the shell
of its schedule, and lists every problem it finds in an error-report workbook.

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
shell** to check the schedule instead of the forms. Choose an output folder,
change the suggested file name if you like, and Run. Every finding goes to a
workbook named, by default, after the SDS file (its name up to the first "-",
usually the study):
`<that name> Peer Review Automation Output YYMMDD_HHMMSS.xlsx`, never over an
existing file.

### Form checks ("Form Definition Review" sheet)

The SDS's `Form Definitions` and `Codelists` sheets are checked for:

- Item names longer than 32 characters.
- Fields not marked Required (excluding Label/Boolean types).
- Date fields missing the "No Future Date" flag.
- Item/Item Group names not matching their External ID.
- Codelist display types (picklist vs. other) inconsistent with the number
  of visible options.
- Shared vs. non-shared naming conventions (`_YS_`/`_NS_`), and codelist/unit
  attachments matching item names.
- Optional naming-convention checks (`CL_`/`DT_`/`NM_`/`TX_`/... prefixes,
  help-text `YH`/`NH` markers) via the switch.

### Schedule shell checks ("Schedule Review" sheet)

With **Only review the schedule shell** on, only the SDS's `Schedule - Tree`
sheet is read: its event groups and events, not the forms in them. The
findings come in schedule order.

- Every event has Offset Type None, Overdue Days 10 and No Future Date Yes.
  An event of Type Log needn't have Overdue Days.
- The first event group that isn't Unscheduled isn't dynamic, and every
  later one has a Dynamic Rule. Unscheduled groups, which the site adds,
  needn't be dynamic.
- In a group of several events, every event has a Dynamic Rule.
- Event groups' and events' External IDs match their names.
- The event of a group of one has the group's label and, for a group named
  `eg_…`, its name with `ev_` (`eg_STATUS` → `ev_STATUS`).
- No label has a leading, trailing or double space.
- Optional naming-convention checks via the switch: names start with
  `eg_`/`ev_`, a dynamic group has the rule `S_ADDEG_` plus its name without
  "_" (`eg_LTFU` → `S_ADDEG_egLTFU`), and an event's rules start with
  `S_ADDEV_`.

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
```
