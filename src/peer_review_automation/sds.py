"""Peer Review Automation's one workflow: review a Medidata SDS.

:func:`run` reads the SDS (Medidata's ZIP, or the workbook in it) and, if
given, Rave's validation report (its ZIP, or the CSV in it), and returns the
review workbook (:class:`clinical_reporting.workflow.OutputFile`).
:class:`SDSData` checks the forms and :mod:`peer_review_automation.study_setup`
the study setup; with ``schedule_only``, :mod:`peer_review_automation.schedule`
checks the schedule's shell instead. Nothing here touches Qt or a folder.
"""

import io
import os
import posixpath
import zipfile
import zlib

import pandas as pd

from clinical_reporting.workflow import (
    OutputFile,
    WorkflowInputError,
    file_name_of,
    input_name,
    named_output,
    reading_input,
)
from peer_review_automation import schedule, spaces, study_setup

#: What the messages call this workflow (in the middle of a sentence).
WORKFLOW = "the SDS review"
#: The SDS workbook's sheets the review reads (a list: pandas reads them all).
SDS_SHEETS = ["Form Definitions", "Codelists"]
#: The units' codelists, read when the SDS has the sheet (for their spaces).
UNIT_CODELISTS_SHEET = "Unit Codelists"
#: Columns read as text even when the rest isn't, so a code such as 4 stays
#: "4" (not 4.0) to compare with a Controlling Item Value. (A code of "NA",
#: "N/A" or "None" still reads as blank, as pandas reads every column.)
CODE_COLUMNS = {"Choice Code": str, "Controlling Item Values": str}
#: In the name of the SDS workbook in Medidata's ZIP (not of a Diff's).
SDS_NAME_PART = "Design_Specifications"
#: The validation report's columns the review keeps.
VALIDATION_COLUMNS = ["Category", "Section", "Error Name", "Description", "Object"]
#: Rave's validation errors the review leaves out (known to be acceptable).
#: Each is a regular expression matched anywhere in the Error Name: escape
#: characters such as ( ? + in a new one.
IGNORED_VALIDATION_ERRORS = [
    "Item Group Tabular Display Contains Label",
    "Multiple dynamic rules on object",
    "Item length is longer than the longest codelist item",
    "Hide/Show in Editable Grid",
    "Rule evaluation might result in too many permutations",
]
#: The review workbook's sheets: the form checks' findings, Rave's report.
FORMS_SHEET = "Form Definition Review"
VALIDATION_SHEET = "Validation Review"
#: What a review is called when the SDS file name says nothing.
DEFAULT_NAME = "Peer Review Automation Output"


def default_file_name(sds_workbook) -> str:
    """The file name to suggest for a review (the run adds the date and time).

    The SDS file's name up to its first "-" (usually the study), then
    "Peer Review Automation Output".
    """
    stem = os.path.splitext(os.path.basename(input_name(sds_workbook)))[0]
    study = stem.split("-")[0].strip()
    return f"{study} {DEFAULT_NAME}" if study else DEFAULT_NAME


def _bytes_of(source):
    """All of *source*: a path's file as bytes, or an open file from its start.

    An open file gives what it reads: bytes, or text if it was opened as text.
    """
    if isinstance(source, (str, os.PathLike)):
        with open(source, "rb") as file:
            return file.read()
    if getattr(source, "seekable", lambda: False)():
        source.seek(0)
    return source.read()


def _member(archive: zipfile.ZipFile, name: str) -> bytes:
    """The file *name* in *archive*; one it can't open makes the ZIP unreadable."""
    try:
        return archive.read(name)
    except (RuntimeError, NotImplementedError, zlib.error) as exc:
        # Encrypted (a password), compressed in a way zipfile can't undo, or
        # damaged: reported, like a broken ZIP, as the file the user chose.
        raise zipfile.BadZipFile(f"Can't read {name} in the ZIP: {exc}") from exc


def _sds_workbook_in(sds_workbook) -> io.BytesIO:
    """The SDS workbook in *sds_workbook*: Medidata's ZIP, or the workbook itself.

    A workbook is a ZIP too, so what's inside tells them apart. In Medidata's
    ZIP the SDS is the one workbook (a PDF of the CRFs may come with it), or
    of several, the one with :data:`SDS_NAME_PART` in its name.
    """
    data = _bytes_of(sds_workbook)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        if "[Content_Types].xml" in names:  # An Office file's parts.
            return io.BytesIO(data)
        # A ZIP made on a Mac also holds a "__MACOSX/._<name>" for each file.
        workbooks = [
            name
            for name in names
            if name.lower().endswith(".xlsx") and not name.startswith("__MACOSX/")
        ]
        if len(workbooks) > 1:
            chosen = [
                name for name in workbooks if SDS_NAME_PART in posixpath.basename(name)
            ]
        else:
            chosen = workbooks
        if len(chosen) == 1:
            return io.BytesIO(_member(archive, chosen[0]))
    name = file_name_of(sds_workbook, "The file")
    if not workbooks:
        raise WorkflowInputError(
            f"{name} has no workbook (.xlsx) in it, so it isn't an SDS ZIP."
        )
    if not chosen:
        raise WorkflowInputError(
            f"{name} has {len(workbooks)} workbooks in it and none with "
            f"{SDS_NAME_PART} in its name, so it isn't an SDS ZIP."
        )
    raise WorkflowInputError(
        f"{name} has {len(chosen)} workbooks with {SDS_NAME_PART} in their "
        "names; extract the one to review and choose it."
    )


def read_sds(
    sds_workbook, sheets=SDS_SHEETS, *, as_text: bool = False, optional=()
) -> dict:
    """The SDS workbook's *sheets*, as DataFrames by sheet name.

    *sds_workbook* is Medidata's SDS ZIP or the workbook in it. By default
    the Form Definitions and Codelists sheets are read. With *as_text* every
    cell is read as text and a blank one as "" (pandas would otherwise turn
    text such as "None" or "NA" into NaN); without, only
    :data:`CODE_COLUMNS` are. The *optional* sheets the workbook has (and
    *sheets* hasn't) are read too, always as text; one it doesn't have is
    left out.
    """
    sheets = list(sheets)
    text = {"dtype": str, "keep_default_na": False}
    options = text if as_text else {"dtype": CODE_COLUMNS}
    # Reading a workbook, pandas' ValueError and ImportError (an old .xls, or
    # a password-protected workbook) can only mean the file isn't one it reads.
    with reading_input(
        sds_workbook,
        "an SDS ZIP or workbook (.zip or .xlsx)",
        unreadable=(zipfile.BadZipFile, KeyError, ValueError, ImportError),
        damage="damaged or password-protected",
    ):
        with pd.ExcelFile(_sds_workbook_in(sds_workbook)) as workbook:
            names = workbook.sheet_names
            missing = [sheet for sheet in sheets if sheet not in names]
            if missing:
                raise WorkflowInputError(
                    f"{file_name_of(sds_workbook, 'The file')} has no "
                    f"{' or '.join(missing)} sheet, so it isn't an SDS workbook."
                )
            read = workbook.parse(sheet_name=sheets, **options)
            present = [
                sheet for sheet in optional if sheet in names and sheet not in sheets
            ]
            if present:
                read.update(workbook.parse(sheet_name=present, **text))
            return read


def read_schedule(sds_workbook) -> pd.DataFrame:
    """The SDS's Schedule - Tree sheet, every cell as text (a blank one "").

    Excel's error cells still come back as NaN, which
    :func:`~peer_review_automation.schedule.review_schedule` reads as blank.
    Raises :class:`~clinical_reporting.workflow.WorkflowInputError` when the
    sheet, or a column the schedule review reads, is missing.
    """
    tree = read_sds(sds_workbook, [schedule.TREE_SHEET], as_text=True)
    tree = tree[schedule.TREE_SHEET]
    missing = [column for column in schedule.TREE_COLUMNS if column not in tree.columns]
    if missing:
        names = ", ".join(f'"{column}"' for column in missing)
        columns = "column" if len(missing) == 1 else "columns"
        raise WorkflowInputError(
            f"{file_name_of(sds_workbook, 'The file')} has no {names} {columns} in "
            f"its {schedule.TREE_SHEET} sheet, which {WORKFLOW} reads."
        )
    return tree


def _validation_csv_in(validation):
    """The report in *validation*: Rave's validation ZIP, or the CSV itself.

    From the ZIP, the first CSV (by name) with :data:`VALIDATION_COLUMNS`:
    Rave's download also holds a CDDCompare report, with other columns.
    """
    data = _bytes_of(validation)
    if isinstance(data, str):  # A CSV opened as text (it can't be a ZIP).
        return io.StringIO(data)
    if not zipfile.is_zipfile(io.BytesIO(data)):
        return io.BytesIO(data)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for name in sorted(archive.namelist()):
            if not name.lower().endswith(".csv"):
                continue
            report = _member(archive, name)
            try:
                columns = pd.read_csv(io.BytesIO(report), nrows=0).columns
            except ValueError:  # Empty, or not a table: not the report.
                continue
            if all(column in columns for column in VALIDATION_COLUMNS):
                return io.BytesIO(report)
    raise WorkflowInputError(
        f"{file_name_of(validation, 'The file')} has no CSV with the "
        f"{', '.join(VALIDATION_COLUMNS)} columns in it, so it isn't Rave's "
        "validation report."
    )


def read_validation(validation) -> pd.DataFrame:
    """Rave's validation report, checked for the columns the review keeps.

    *validation* is Rave's validation ZIP or the CSV in it.
    """
    # Reading a CSV, pandas' ValueError (not text, not a table) means the same.
    with reading_input(
        validation,
        "Rave's validation report (ZIP or CSV)",
        unreadable=(zipfile.BadZipFile, KeyError, ValueError),
        damage="damaged or password-protected",
    ):
        report = pd.read_csv(_validation_csv_in(validation))
    missing = [column for column in VALIDATION_COLUMNS if column not in report.columns]
    if missing:
        columns = "column" if len(missing) == 1 else "columns"
        raise WorkflowInputError(
            f"{file_name_of(validation, 'The file')} has no {', '.join(missing)} "
            f"{columns}, so it isn't Rave's validation report."
        )
    return report


def review_validation(report) -> pd.DataFrame:
    """Rave's validation report as the review lists it.

    Its :data:`VALIDATION_COLUMNS`, without the rows of
    :data:`IGNORED_VALIDATION_ERRORS` and without repeated rows.
    """
    report = report[VALIDATION_COLUMNS]
    report = report[
        ~report["Error Name"]
        .astype(str)
        .str.contains("|".join(IGNORED_VALIDATION_ERRORS))
    ]
    return report.drop_duplicates()


def write_review(target, sheets) -> None:
    """Write the review workbook to *target* (a path or a binary file).

    *sheets* maps each sheet's name to its rows (a DataFrame), in order. Every
    sheet gets the blue header; columns A to C are 30 wide, the rest fit.
    """
    with pd.ExcelWriter(target, engine="xlsxwriter") as writer:
        blue_header_format = writer.book.add_format(
            {
                "bg_color": "#B7DEE8",
                "text_wrap": True,
                "valign": "vcenter",
                "align": "center",
                "bold": True,
                "border": 2,
            }
        )
        for name, frame in sheets.items():
            frame.to_excel(writer, sheet_name=name, index=False)
            worksheet = writer.sheets[name]
            for column, title in enumerate(frame.columns):
                worksheet.write(0, column, title, blue_header_format)
            # Fit first: a width set before autofit only sets its minimum.
            worksheet.autofit()
            worksheet.set_row(0, 40)
            worksheet.set_column("A:C", 30)


def run(
    sds_workbook,
    *,
    validation=None,
    check_naming: bool = False,
    schedule_only: bool = False,
    file_name: str = "",
) -> OutputFile:
    """Review an SDS and return the findings as a workbook.

    *sds_workbook* (Medidata's SDS ZIP, or the workbook in it) and
    *validation* (Rave's validation report, its ZIP or the CSV in it;
    optional) are paths or file-like objects. With *check_naming* the naming
    conventions are checked too. The forms and the study setup (see
    :mod:`peer_review_automation.study_setup`) are reviewed; with
    *schedule_only*, only the shell of the schedule is (its event groups and
    events, see :mod:`peer_review_automation.schedule`). The workbook is
    named *file_name* (or :func:`default_file_name`) plus the date and time.
    Raises :class:`~clinical_reporting.workflow.WorkflowInputError` when a
    file is gone or isn't what the review reads.
    """
    if schedule_only:
        tree = read_schedule(sds_workbook)
        report = read_validation(validation) if validation else None
        findings = schedule.review_schedule(tree, check_naming=check_naming)
        review_sheets = {schedule.REVIEW_SHEET: findings}
    else:
        sheets = read_sds(
            sds_workbook, optional=[*study_setup.SETUP_SHEETS, UNIT_CODELISTS_SHEET]
        )
        report = read_validation(validation) if validation else None
        try:
            findings = SDSData(check_naming, sheets).findings()
        except KeyError as exc:
            # The checks read the columns they need as they go (some only for
            # some rows), so a missing one shows up here.
            if not exc.args:  # Not a missing column.
                raise
            raise WorkflowInputError(
                f'{file_name_of(sds_workbook, "The file")} has no "{exc.args[0]}" '
                f"column in its {' or '.join(SDS_SHEETS)} sheet, which {WORKFLOW} "
                "reads."
            ) from exc
        review_sheets = {
            FORMS_SHEET: findings,
            study_setup.REVIEW_SHEET: study_setup.review_setup(sheets),
        }
    if report is not None:
        review_sheets[VALIDATION_SHEET] = review_validation(report)
    buffer = io.BytesIO()
    write_review(buffer, review_sheets)
    return named_output(
        buffer.getvalue(),
        file_name=file_name,
        default_name=default_file_name(sds_workbook),
    )


def _text(value) -> str:
    """A cell as text with no spaces round it ("" for an empty cell)."""
    return "" if pd.isnull(value) else str(value).strip()


def _share_marker(name) -> str:
    """The YS/NS marker of a CCI name: the part after its type prefix.

    "CL_YS_YH_AETRT_cl_NS_TCELLTX1" gives "YS" (a marker in a codelist part
    doesn't count); a name with no "_" gives "".
    """
    parts = str(name).split("_")
    return parts[1] if len(parts) > 1 else ""


def _codelist_parts(sheet) -> dict:
    """A codelists sheet's codelists, by name: (first row, [choice rows]).

    A codelist's first row has its Name and External ID; a choice row has a
    Choice Code or Choice Label. Empty for a sheet the SDS doesn't have, or
    one without Name and Choice Label columns.
    """
    parts = {}
    if sheet is None or not {"Name", "Choice Label"} <= set(sheet.columns):
        return parts
    for row in sheet.to_dict("records"):
        name = _text(row["Name"])
        if not name:
            continue
        _, choices = parts.setdefault(name, (row, []))
        if _text(row.get("Choice Code")) or _text(row["Choice Label"]):
            choices.append(row)
    return parts


def _or_blank(value) -> str:
    """*value* as a finding's details show it.

    "blank" for an empty cell, or for text pandas reads as empty, such as "NA".
    """
    return "blank" if pd.isnull(value) else str(value)


class SDSData:
    """The findings of the form checks (:attr:`errorList`, :meth:`findings`)."""

    def __init__(self, nameCheck, sds_sheets):
        """Check *sds_sheets* (:func:`read_sds`); with *nameCheck* the naming too."""
        self.SDSAllData = sds_sheets
        self.errorList = []
        self.df = self.SDSAllData["Form Definitions"]
        self.df1 = self.SDSAllData["Codelists"]
        # For the Controlling Item Values: each item's codelist (by
        # "<item group>.<item>") and each codelist's codes (hidden ones too).
        self.codelistOfItem = {
            f"{_text(group)}.{_text(item)}": _text(codelist)
            for group, item, codelist in zip(
                self.df["Item Group Name"], self.df["Item Name"], self.df["Codelist"]
            )
            if _text(item) and _text(codelist)
        }
        self.codesOfCodelist = {}
        for name, code in zip(self.df1["Name"], self.df1["Choice Code"]):
            if _text(name) and _text(code):
                self.codesOfCodelist.setdefault(_text(name), set()).add(_text(code))
        # The forms, item groups, items and codelists already checked for
        # stray spaces (each once, on its first row or first item).
        self.spacesChecked = set()
        # Each codelist and unit codelist, by name, for those checks.
        self.codelistParts = {
            "Codelist": _codelist_parts(self.df1),
            "Unit Codelist": _codelist_parts(sds_sheets.get(UNIT_CODELISTS_SHEET)),
        }
        self.APR(nameCheck)

    def APR(self, nameCheck=False):
        df = self.df
        df1 = self.df1
        for i in range(len(df)):
            self.formSpacesCheck(i)
            # check Item
            ## check if it's item name not null
            if not pd.isnull(df.loc[i, "Item Name"]):
                # check length of item name if > 32 char
                if len(df.loc[i, "Item Name"]) > 32:
                    self.errorList.append(
                        [
                            df.loc[i, "Form Label"],
                            df.loc[i, "Item Group Label"],
                            df.loc[i, "Label"],
                            "Item Name Length",
                            df.loc[i, "Item Name"]
                            + " has length of {} characters".format(
                                str(len(df.loc[i, "Item Name"]))
                            ),
                        ]
                    )

                # check if field is required
                if (
                    df.loc[i, "Required"] == "No"
                    and df.loc[i, "Data Type"] != "Label"
                    and df.loc[i, "Data Type"] != "Boolean"
                ):
                    self.errorList.append(
                        [
                            df.loc[i, "Form Label"],
                            df.loc[i, "Item Group Label"],
                            df.loc[i, "Label"],
                            "Not Required",
                            "Field should be required",
                        ]
                    )

                # check if date field No Future Date is selected
                if (
                    df.loc[i, "Data Type"] == "Date"
                    and df.loc[i, "No Future Date"] != "Yes"
                ):
                    self.errorList.append(
                        [
                            df.loc[i, "Form Label"],
                            df.loc[i, "Item Group Label"],
                            df.loc[i, "Label"],
                            "Date Field - No Future Date",
                            "Date Field No Future Date needs to be selected",
                        ]
                    )

                # check match external ID
                if df.loc[i, "Item Name"] != df.loc[i, "External ID"]:
                    self.errorList.append(
                        [
                            df.loc[i, "Form Label"],
                            df.loc[i, "Item Group Label"],
                            df.loc[i, "Label"],
                            "Item Name and External ID not matching",
                            "Item Name:"
                            + df.loc[i, "Item Name"]
                            + " | "
                            + "External ID:"
                            + _or_blank(df.loc[i, "External ID"]),
                        ]
                    )

                if df.loc[i, "Data Type"] == "Codelist":
                    # check display of codelist
                    count_options = len(
                        df1[
                            (
                                df1["Name"].str.contains(
                                    df.loc[i, "Codelist"] + "$", na=False
                                )
                            )
                            & (df1["Hidden"] == False)  # noqa: E712
                        ]
                    )
                    if (count_options == 1 or count_options == 2) and df.loc[
                        i, "Control Type"
                    ] == "Picklist":
                        self.errorList.append(
                            [
                                df.loc[i, "Form Label"],
                                df.loc[i, "Item Group Label"],
                                df.loc[i, "Label"],
                                "Codelist display type is picklist",
                                "Item name: "
                                + df.loc[i, "Item Name"]
                                + " | "
                                + df.loc[i, "Codelist"]
                                + " with display type of {} but has {} options".format(
                                    df.loc[i, "Control Type"], count_options
                                ),
                            ]
                        )

                    elif (count_options > 2) and df.loc[
                        i, "Control Type"
                    ] != "Picklist":
                        self.errorList.append(
                            [
                                df.loc[i, "Form Label"],
                                df.loc[i, "Item Group Label"],
                                df.loc[i, "Label"],
                                "Codelist display type is not picklist",
                                "Item name: "
                                + df.loc[i, "Item Name"]
                                + " | "
                                + df.loc[i, "Codelist"]
                                + " with display type of {} but has {} options".format(
                                    df.loc[i, "Control Type"], count_options
                                ),
                            ]
                        )
                self.controllingValueCheck(i)
                self.itemSpacesCheck(i)
                self.codelistSpacesCheck(i)
                if nameCheck:
                    self.itemNameCheck(i)

            ## check if item name is null but Item Group Name is not null
            if pd.isnull(df.loc[i, "Item Name"]) and not pd.isnull(
                df.loc[i, "Item Group Name"]
            ):
                # check match external ID
                if df.loc[i, "Item Group Name"] != df.loc[i, "External ID"]:
                    self.errorList.append(
                        [
                            df.loc[i, "Form Label"],
                            df.loc[i, "Item Group Label"],
                            "n/a",
                            "Item Group Name and External ID mismatch",
                            "Item Group Name: "
                            + df.loc[i, "Item Group Name"]
                            + " | "
                            + "External ID:"
                            + _or_blank(df.loc[i, "External ID"]),
                        ]
                    )

                if df.loc[i, "Visual Group"] != "Yes":
                    self.errorList.append(
                        [
                            df.loc[i, "Form Label"],
                            df.loc[i, "Item Group Label"],
                            "n/a",
                            "Item Group does not have Visual Group selected Yes",
                            "Item Group Name: "
                            + df.loc[i, "Item Group Name"]
                            + " Visual Group should be Yes",
                        ]
                    )

                if df.loc[i, "Header Visible"] != "Yes":
                    self.errorList.append(
                        [
                            df.loc[i, "Form Label"],
                            df.loc[i, "Item Group Label"],
                            "n/a",
                            "Item Group does not have Header Visible selected Yes",
                            "Item Group Name: "
                            + df.loc[i, "Item Group Name"]
                            + " Header Visible should be Yes",
                        ]
                    )

                self.controllingValueCheck(i)
                self.itemGroupSpacesCheck(i)
                if nameCheck:
                    self.itemGroupNameCheck(i)

    def controllingValueCheck(self, i):
        """Flag Controlling Item Values not among the controller's codes.

        Row *i* is an item's or an item group's; the controller is the item
        "<item group>.<item>" and its codes those of its codelist.
        """
        df = self.df
        controller = _text(df.loc[i, "Controlling Item"])
        values = _text(df.loc[i, "Controlling Item Values"])
        if "." not in controller or not values:
            return
        group, item = (part.strip() for part in controller.rsplit(".", 1))
        codelist = self.codelistOfItem.get(f"{group}.{item}")
        if not codelist:  # Not an item of this SDS, or not a codelist item.
            return
        codes = self.codesOfCodelist.get(codelist, set())
        stripped = (value.strip() for value in values.split(","))
        missing = [value for value in stripped if value and value not in codes]
        if not missing:
            return
        if pd.isnull(df.loc[i, "Item Name"]):
            label, name = "n/a", "Item Group Name: " + df.loc[i, "Item Group Name"]
        else:
            label, name = df.loc[i, "Label"], "Item Name: " + df.loc[i, "Item Name"]
        self.errorList.append(
            [
                df.loc[i, "Form Label"],
                df.loc[i, "Item Group Label"],
                label,
                "Controlling Item Value not in codelist",
                name
                + " | Controlling Item: "
                + controller
                + " | not in "
                + codelist
                + ": "
                + ", ".join(missing),
            ]
        )

    def formSpacesCheck(self, i):
        """Flag stray spaces in row *i*'s form, if this is the form's first row.

        Its Form Label, Form Short Label and Form Name. A form is told apart
        by its name, or by its label when it has no Form Name.
        """
        df = self.df
        name = _text(self._cell(i, "Form Name"))
        key = ("form", name) if name else ("form label", _text(df.loc[i, "Form Label"]))
        if key in self.spacesChecked:
            return
        self.spacesChecked.add(key)
        self.spaceFindings(
            i,
            ["n/a", "n/a"],
            labels=self._cells(i, "Form Label", "Form Short Label"),
            names=self._cells(i, "Form Name"),
            prefix=f"Form Name: {spaces.shown(name)} | " if name else "",
        )

    def itemGroupSpacesCheck(self, i):
        """Flag stray spaces in row *i*'s item group, on its first header row.

        Its Item Group Label, Item Group Name and External ID.
        """
        df = self.df
        name = _text(df.loc[i, "Item Group Name"])
        if ("item group", name) in self.spacesChecked:
            return
        self.spacesChecked.add(("item group", name))
        self.spaceFindings(
            i,
            [df.loc[i, "Item Group Label"], "n/a"],
            labels=self._cells(i, "Item Group Label"),
            names=self._cells(i, "Item Group Name", "External ID"),
            prefix=f"Item Group Name: {spaces.shown(name)} | ",
        )

    def itemSpacesCheck(self, i):
        """Flag stray spaces in row *i*'s item, on its first row.

        Its Label, Short Label, Item Name and External ID; an item is told
        apart by its item group and name.
        """
        df = self.df
        name = _text(df.loc[i, "Item Name"])
        key = ("item", _text(df.loc[i, "Item Group Name"]), name)
        if key in self.spacesChecked:
            return
        self.spacesChecked.add(key)
        self.spaceFindings(
            i,
            [df.loc[i, "Item Group Label"], df.loc[i, "Label"]],
            labels=self._cells(i, "Label", "Short Label"),
            names=self._cells(i, "Item Name", "External ID"),
            prefix=f"Item Name: {spaces.shown(name)} | ",
        )

    def codelistSpacesCheck(self, i):
        """Flag stray spaces in row *i*'s codelist and unit codelist.

        Each on the first item that uses it: every choice label (one finding
        per choice), then the codelist's Name and External ID (shown as the
        "Codelist External ID", not to be taken for the item's own).
        """
        df = self.df
        columns = [df.loc[i, "Item Group Label"], df.loc[i, "Label"]]
        for column in ("Codelist", "Unit Codelist"):
            name = _text(self._cell(i, column))
            if not name or (column, name) in self.spacesChecked:
                continue
            self.spacesChecked.add((column, name))
            first, choices = self.codelistParts[column].get(name, (None, []))
            for choice in choices:
                code = _text(choice.get("Choice Code")) or "blank"
                self.spaceFindings(
                    i,
                    columns,
                    labels=[("Choice Label", choice.get("Choice Label"))],
                    names=[],
                    prefix=f"{column}: {spaces.shown(name)} | Choice Code: {code} | ",
                )
            if first is not None:
                self.spaceFindings(
                    i,
                    columns,
                    labels=[],
                    names=[
                        (column, first.get("Name")),
                        (f"{column} External ID", first.get("External ID")),
                    ],
                    prefix="",
                )

    def spaceFindings(self, i, columns, labels, names, prefix):
        """Add row *i*'s findings for one object's stray spaces.

        *columns* fill its Item Group Label and Item cells; *labels*, *names*
        and *prefix* are passed to :func:`peer_review_automation.spaces.findings`.
        """
        for kind, details in spaces.findings(labels, names, prefix):
            self.errorList.append(
                [self.df.loc[i, "Form Label"], *columns, kind, details]
            )

    def _cell(self, i, column):
        """Row *i*'s *column*, or None when the sheet has no such column."""
        return self.df.loc[i, column] if column in self.df.columns else None

    def _cells(self, i, *columns):
        """Row *i*'s (column, value) pairs, for the *columns* the sheet has."""
        return [
            (column, self._cell(i, column))
            for column in columns
            if column in self.df.columns
        ]

    def itemNameCheck(self, i):
        df = self.df
        # check type of field
        if (
            df.loc[i, "Data Type"] == "Codelist"
            and df.loc[i, "Item Name"][0:3] != "CL_"
        ):
            self.errorList.append(
                [
                    df.loc[i, "Form Label"],
                    df.loc[i, "Item Group Label"],
                    df.loc[i, "Label"],
                    "Wrong Item Name for Codelist Item",
                    "Item Name:"
                    + df.loc[i, "Item Name"]
                    + " doesn't have CL_ as the first three character",
                ]
            )
        elif df.loc[i, "Data Type"] == "Date":
            if df.loc[i, "Item Name"][0:3] != "DT_" and pd.isnull(df.loc[i, "Mask"]):
                self.errorList.append(
                    [
                        df.loc[i, "Form Label"],
                        df.loc[i, "Item Group Label"],
                        df.loc[i, "Label"],
                        "Wrong Item Name for Date Item",
                        "Item Name:"
                        + df.loc[i, "Item Name"]
                        + " doesn't have DT_ as the first three character",
                    ]
                )
            elif df.loc[i, "Item Name"][0:3] != "PD_" and not pd.isnull(
                df.loc[i, "Mask"]
            ):
                self.errorList.append(
                    [
                        df.loc[i, "Form Label"],
                        df.loc[i, "Item Group Label"],
                        df.loc[i, "Label"],
                        "Wrong Item Name for Date Item",
                        "Item Name:"
                        + df.loc[i, "Item Name"]
                        + " doesn't have PD_ as the first three character",
                    ]
                )
        elif df.loc[i, "Data Type"] == "Label" and df.loc[i, "Item Name"][0:3] != "LB_":
            self.errorList.append(
                [
                    df.loc[i, "Form Label"],
                    df.loc[i, "Item Group Label"],
                    df.loc[i, "Label"],
                    "Wrong Item Name for Label Item",
                    "Item Name:"
                    + df.loc[i, "Item Name"]
                    + " doesn't have LB_ as the first three character",
                ]
            )
        elif (
            df.loc[i, "Data Type"] == "Number" and df.loc[i, "Item Name"][0:3] != "NM_"
        ):
            self.errorList.append(
                [
                    df.loc[i, "Form Label"],
                    df.loc[i, "Item Group Label"],
                    df.loc[i, "Label"],
                    "Wrong Item Name for Number Item",
                    "Item Name:"
                    + df.loc[i, "Item Name"]
                    + " doesn't have NM_ as the first three character",
                ]
            )
        elif (
            df.loc[i, "Data Type"] == "Text"
            and not pd.isnull(df.loc[i, "Derived"])
            and df.loc[i, "Item Name"][0:3] != "DV_"
        ):
            self.errorList.append(
                [
                    df.loc[i, "Form Label"],
                    df.loc[i, "Item Group Label"],
                    df.loc[i, "Label"],
                    "Wrong Item Name for Derived Item",
                    "Item Name:"
                    + df.loc[i, "Item Name"]
                    + " doesn't have DV_ as the first three character",
                ]
            )
        elif (
            df.loc[i, "Data Type"] == "Text"
            and pd.isnull(df.loc[i, "Derived"])
            and df.loc[i, "Item Name"][0:3] != "TX_"
        ):
            self.errorList.append(
                [
                    df.loc[i, "Form Label"],
                    df.loc[i, "Item Group Label"],
                    df.loc[i, "Label"],
                    "Wrong Item Name for Text Item",
                    "Item Name:"
                    + df.loc[i, "Item Name"]
                    + " doesn't have TX_ as the first three character",
                ]
            )
        elif df.loc[i, "Data Type"] == "Time" and df.loc[i, "Item Name"][0:3] != "TM_":
            self.errorList.append(
                [
                    df.loc[i, "Form Label"],
                    df.loc[i, "Item Group Label"],
                    df.loc[i, "Label"],
                    "Wrong Item Name for Time Item",
                    "Item Name:"
                    + df.loc[i, "Item Name"]
                    + " doesn't have TM_ as the first three character",
                ]
            )
        elif df.loc[i, "Data Type"] == "Unit" and df.loc[i, "Item Name"][0:3] != "UN_":
            self.errorList.append(
                [
                    df.loc[i, "Form Label"],
                    df.loc[i, "Item Group Label"],
                    df.loc[i, "Label"],
                    "Wrong Item Name for Unit Item",
                    "Item Name:"
                    + df.loc[i, "Item Name"]
                    + " doesn't have UN_ as the first three character",
                ]
            )
        # check if codelist item has the same codelist linked to it

        if df.loc[i, "Data Type"] == "Codelist":
            # index _cl_
            try:
                clIndex = df.loc[i, "Item Name"].rindex("_cl_")
            except ValueError:
                self.errorList.append(
                    [
                        df.loc[i, "Form Label"],
                        df.loc[i, "Item Group Label"],
                        df.loc[i, "Label"],
                        "Item codelist type missing codelist attachment part",
                        "Item name: "
                        + df.loc[i, "Item Name"]
                        + " | Codelist: "
                        + df.loc[i, "Codelist"],
                    ]
                )
            else:
                # check if codelist match referenced codelist in item name
                if df.loc[i, "Item Name"][clIndex + 1 :] != df.loc[i, "Codelist"]:
                    self.errorList.append(
                        [
                            df.loc[i, "Form Label"],
                            df.loc[i, "Item Group Label"],
                            df.loc[i, "Label"],
                            "Codelist item name not matching codelist",
                            "Item name: "
                            + df.loc[i, "Item Name"]
                            + " | "
                            + df.loc[i, "Codelist"],
                        ]
                    )

                # check if codelist is shared or not
                count_cl = len(
                    df[["Item Name", "Codelist"]]
                    .loc[
                        df["Codelist"].str.contains(
                            df.loc[i, "Codelist"] + "$", na=False
                        )
                    ]
                    .drop_duplicates()
                )
                if count_cl > 1:
                    if _share_marker(df.loc[i, "Codelist"]) != "YS":
                        self.errorList.append(
                            [
                                df.loc[i, "Form Label"],
                                df.loc[i, "Item Group Label"],
                                df.loc[i, "Label"],
                                "Shared codelist named as NS or missing YS",
                                "Codelist:"
                                + df.loc[i, "Codelist"]
                                + " is shared {} times".format(count_cl),
                            ]
                        )
                elif count_cl == 1:
                    if _share_marker(df.loc[i, "Codelist"]) != "NS":
                        self.errorList.append(
                            [
                                df.loc[i, "Form Label"],
                                df.loc[i, "Item Group Label"],
                                df.loc[i, "Label"],
                                "Not shared codelist named as YS or missing NS",
                                "Codelist:" + df.loc[i, "Codelist"] + " is not shared.",
                            ]
                        )

        if df.loc[i, "Data Type"] == "Unit":
            # index _un_
            try:
                clIndex = df.loc[i, "Item Name"].rindex("_un_")
            except ValueError:
                self.errorList.append(
                    [
                        df.loc[i, "Form Label"],
                        df.loc[i, "Item Group Label"],
                        df.loc[i, "Label"],
                        "Item Unit type missing Unit Codelist attachment part",
                        "Item name: "
                        + df.loc[i, "Item Name"]
                        + " | Unit Codelist: "
                        + df.loc[i, "Unit Codelist"],
                    ]
                )
            else:
                if df.loc[i, "Item Name"][clIndex + 1 :] != df.loc[i, "Unit Codelist"]:
                    self.errorList.append(
                        [
                            df.loc[i, "Form Label"],
                            df.loc[i, "Item Group Label"],
                            df.loc[i, "Label"],
                            "Unit item name not matching unit",
                            "Item name: "
                            + df.loc[i, "Item Name"]
                            + " | "
                            + df.loc[i, "Unit Codelist"],
                        ]
                    )

        # check YS/NS: an item in more than one item group is shared; reused
        # across forms in the same item group, it isn't. Listed once per item,
        # on its first row.
        groups = df.loc[df["Item Name"] == df.loc[i, "Item Name"], "Item Group Name"]
        if groups.index[0] == i:
            count_items = groups.nunique()
            if count_items > 1:
                if _share_marker(df.loc[i, "Item Name"]) != "YS":
                    self.errorList.append(
                        [
                            df.loc[i, "Form Label"],
                            df.loc[i, "Item Group Label"],
                            df.loc[i, "Label"],
                            "Shared item named as NS or missing YS",
                            "Item Name:"
                            + df.loc[i, "Item Name"]
                            + " is shared {} times".format(count_items),
                        ]
                    )
            # One item group, or none named: not shared.
            elif _share_marker(df.loc[i, "Item Name"]) != "NS":
                self.errorList.append(
                    [
                        df.loc[i, "Form Label"],
                        df.loc[i, "Item Group Label"],
                        df.loc[i, "Label"],
                        "Not shared item named as YS or missing NS",
                        "Item Name:" + df.loc[i, "Item Name"] + " is not shared",
                    ]
                )

        # check NA for help text label
        if df.loc[i, "Data Type"] == "Label" and df.loc[i, "Item Name"][6:8] != "NA":
            self.errorList.append(
                [
                    df.loc[i, "Form Label"],
                    df.loc[i, "Item Group Label"],
                    df.loc[i, "Label"],
                    "Wrong Item Name",
                    "Item Name:"
                    + df.loc[i, "Item Name"]
                    + " doesn't have NA as the 7th and 8th letters",
                ]
            )
        elif df.loc[i, "Data Type"] != "Label":
            # check NH
            if "_NH_" in df.loc[i, "Item Name"] and not pd.isnull(
                df.loc[i, "Hover Help"]
            ):
                self.errorList.append(
                    [
                        df.loc[i, "Form Label"],
                        df.loc[i, "Item Group Label"],
                        df.loc[i, "Label"],
                        "Item with help text named as NH",
                        "Item Name:" + df.loc[i, "Item Name"] + " has help text",
                    ]
                )

            # check YH
            if "_YH_" in df.loc[i, "Item Name"] and pd.isnull(df.loc[i, "Hover Help"]):
                self.errorList.append(
                    [
                        df.loc[i, "Form Label"],
                        df.loc[i, "Item Group Label"],
                        df.loc[i, "Label"],
                        "Item without help text named as YH",
                        "Item Name:"
                        + df.loc[i, "Item Name"]
                        + " doesn't have help text",
                    ]
                )

        # check HLPLABEL
        if (
            df.loc[i, "Data Type"] == "Label"
            and df.loc[i, "Label Type"] == "Help"
            and "WIHLPLABEL" not in df.loc[i, "Item Name"]
        ):
            self.errorList.append(
                [
                    df.loc[i, "Form Label"],
                    df.loc[i, "Item Group Label"],
                    df.loc[i, "Label"],
                    "Missing WIHLPLABEL in Field Name",
                    "Item Name:"
                    + df.loc[i, "Item Name"]
                    + " is not matching with the label type. Current label type is "
                    + df.loc[i, "Label Type"],
                ]
            )

        # check INFLABEL
        if (
            df.loc[i, "Data Type"] == "Label"
            and df.loc[i, "Label Type"] == "Informational"
            and "INFLABEL" not in df.loc[i, "Item Name"]
        ):
            self.errorList.append(
                [
                    df.loc[i, "Form Label"],
                    df.loc[i, "Item Group Label"],
                    df.loc[i, "Label"],
                    "Missing INFLABEL in Field Name",
                    "Item Name:"
                    + df.loc[i, "Item Name"]
                    + " is not matching with the label type. Current label type is "
                    + df.loc[i, "Label Type"],
                ]
            )

        # check WARLABEL
        if (
            df.loc[i, "Data Type"] == "Label"
            and df.loc[i, "Label Type"] == "Warning"
            and "WARLABEL" not in df.loc[i, "Item Name"]
        ):
            self.errorList.append(
                [
                    df.loc[i, "Form Label"],
                    df.loc[i, "Item Group Label"],
                    df.loc[i, "Label"],
                    "Missing WARLABEL in Field Name",
                    "Item Name:"
                    + df.loc[i, "Item Name"]
                    + " is not matching with the label type. Current label type is "
                    + df.loc[i, "Label Type"],
                ]
            )

    def itemGroupNameCheck(self, i):

        df = self.df
        # check name:
        if df.loc[i, "Item Group Name"][0:2] != "IG":
            self.errorList.append(
                [
                    df.loc[i, "Form Label"],
                    df.loc[i, "Item Group Label"],
                    "",
                    "Wrong Item Group Name",
                    "Item Group Name: "
                    + df.loc[i, "Item Group Name"]
                    + " doesn't have IG as the first two letter",
                ]
            )

        # check YS NS
        count_ig = len(
            df.loc[
                (
                    df["Item Group Name"].str.contains(
                        "^" + df.loc[i, "Item Group Name"] + "$", na=False
                    )
                )
                & (df["Item Name"].isna())
            ]
        )
        if count_ig > 1:
            if _share_marker(df.loc[i, "Item Group Name"]) != "YS":
                self.errorList.append(
                    [
                        df.loc[i, "Form Label"],
                        df.loc[i, "Item Group Label"],
                        "",
                        "Shared item group named as NS or missing YS",
                        "Item Group Name: "
                        + df.loc[i, "Item Group Name"]
                        + " is shared {} times".format(count_ig),
                    ]
                )
        elif count_ig == 1:
            if _share_marker(df.loc[i, "Item Group Name"]) != "NS":
                self.errorList.append(
                    [
                        df.loc[i, "Form Label"],
                        df.loc[i, "Item Group Label"],
                        "",
                        "Not shared item group named as YS or missing NS",
                        "Item Group Name: "
                        + df.loc[i, "Item Group Name"]
                        + " is not shared",
                    ]
                )

        # check NA
        if df.loc[i, "Item Group Name"][6:8] != "NA":
            self.errorList.append(
                [
                    df.loc[i, "Form Label"],
                    df.loc[i, "Item Group Label"],
                    "",
                    "Wrong Item Group Name",
                    "Item Group Name: "
                    + df.loc[i, "Item Group Name"]
                    + " doesn't have NA as the 7th and 8th letters",
                ]
            )

    def findings(self) -> pd.DataFrame:
        """The findings, one row each, as the Form Definition Review lists them."""
        return pd.DataFrame(
            self.errorList,
            columns=[
                "Form Label",
                "Item Group Label",
                "Item",
                "Type of Error",
                "Details",
            ],
        )
