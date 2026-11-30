"""Peer Review Automation's SDS review as a plain function (made-up SDS data)."""

import io
import zipfile

import pandas as pd
import pytest
from openpyxl import load_workbook

from clinical_reporting.workflow import WorkflowInputError
from peer_review_automation import sds

NONE = float("nan")


def _sds_workbook() -> bytes:
    """A made-up SDS with one item and one item group, both with problems.

    The item's label is longer than 30 characters, wider than column C.
    """
    forms = pd.DataFrame(
        {
            "Form Label": ["Demographics", "Demographics"],
            "Item Group Label": ["Subject", "Subject"],
            "Label": ["Date of birth as written on the consent form", NONE],
            "Item Name": ["BIRTH_DATE_OF_THE_SUBJECT_AS_WRITTEN", NONE],
            "External ID": ["BRTHDAT", "IG_DM_X"],
            "Required": ["No", NONE],
            "Data Type": ["Date", NONE],
            "No Future Date": ["No", NONE],
            "Codelist": [NONE, NONE],
            "Control Type": ["DateTime", NONE],
            "Item Group Name": [NONE, "IG_NS_DM"],
            "Visual Group": [NONE, "No"],
            "Header Visible": [NONE, "No"],
            "Hover Help": [NONE, NONE],
            "Mask": [NONE, NONE],
            "Derived": [NONE, NONE],
            "Unit Codelist": [NONE, NONE],
        }
    )
    codelists = pd.DataFrame(
        {
            "Name": ["CL_YN"],
            "Hidden": [False],
            "Choice Code": [1],
            "Choice Label": ["Yes"],
            "Item Group Name": ["CL_YN"],
        }
    )
    return _workbook({"Form Definitions": forms, "Codelists": codelists})


def _validation_report() -> bytes:
    return (
        pd.DataFrame(
            {
                "Category": ["Form", "Form"],
                "Section": ["DM", "DM"],
                "Error Name": ["Missing label", "Multiple dynamic rules on object"],
                "Description": ["The field has no label.", "Ignored by the review."],
                "Object": ["BRTHDAT", "BRTHDAT"],
            }
        )
        .to_csv(index=False)
        .encode()
    )


def _sheets_of(workbook: bytes) -> dict:
    """Every sheet of *workbook*, to change before writing it again."""
    return pd.read_excel(io.BytesIO(workbook), sheet_name=None)


def _workbook(sheets: dict) -> bytes:
    """*sheets* (DataFrames by name) written as a workbook."""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="xlsxwriter") as writer:
        for name, sheet in sheets.items():
            sheet.to_excel(writer, sheet_name=name, index=False)
    return buffer.getvalue()


def _upload(data: bytes, name: str) -> io.BytesIO:
    upload = io.BytesIO(data)
    upload.name = name
    return upload


def _zip(files: dict) -> bytes:
    """A ZIP of *files* (bytes by name), as Medidata and Rave hand them out."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def _encrypted(zipped: bytes) -> bytes:
    """*zipped* with its files marked as encrypted, as with a password.

    zipfile can't encrypt, so this sets the flag in each file's headers
    (deflated, so no "PK" signature hides in the data).
    """
    data = bytearray(zipped)
    for signature, flags_at in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
        start = data.find(signature)
        while start != -1:
            data[start + flags_at] |= 0x01
            start = data.find(signature, start + 1)
    return bytes(data)


#: The SDS workbook in a made-up Medidata ZIP, and the PDF that comes with it.
SDS_IN_ZIP = "STUDY01-Design_Specifications_010120261200.xlsx"
CRF_PDF = "STUDY01_Unique_CRF.pdf"


def _other_workbook() -> bytes:
    return _workbook({"Other": pd.DataFrame({"a": [1]})})


def _cdd_compare() -> bytes:
    """The other report in Rave's validation ZIP; it has other columns."""
    return b"Code,Category,Section,Event Group,Event,Form\n1,Form,DM,,,DM\n"


def _schedule_tree() -> pd.DataFrame:
    """A made-up Schedule - Tree sheet: one event of two isn't dynamic."""
    return pd.DataFrame(
        {
            "Casebook": [1, 1, 1, 1, 1, 1, 1],
            "Event Group": [
                "",
                "Subject Status",
                "Subject Status",
                "Follow-up",
                "Follow-up",
                "Follow-up",
                "Follow-up",
            ],
            "Event Group Name": [
                "",
                "eg_STATUS",
                "eg_STATUS",
                "eg_FUP",
                "eg_FUP",
                "eg_FUP",
                "eg_FUP",
            ],
            "Event": ["", "", "Subject Status", "", "Month 3", "Month 3", "Month 6"],
            "Event Name": ["", "", "ev_STATUS", "", "ev_FUPM3", "ev_FUPM3", "ev_FUPM6"],
            "Form": ["", "", "", "", "", "Physical Exam", ""],
            "Type": ["", "EDC", "Enrolled", "EDC", "EDC", "", "EDC"],
            "External ID": [
                "",
                "eg_STATUS",
                "ev_STATUS",
                "eg_FUP",
                "ev_FUPM3",
                "",
                "ev_FUPM6",
            ],
            "Short Label": ["", "", "Subject Status", "", "Month 3", "", "Month 6"],
            "Event Window: Offset Type": ["", "", "None", "", "", "", ""],
            "Event Window: Overdue Days": ["", "", 10, "", 10, "", 10],
            "Event: No Future Date": ["", "", "Yes", "", "Yes", "", "Yes"],
            "Dynamic Rule": ["", "", "", "S_ADDEG_egFUP", "S_ADDEV_FUPM3", "", ""],
        }
    )


def _schedule_sds(tree=None) -> bytes:
    """A made-up SDS with only a schedule, *tree* or :func:`_schedule_tree`."""
    return _workbook({"Schedule - Tree": _schedule_tree() if tree is None else tree})


#: What the schedule review finds in :func:`_schedule_tree`.
MONTH_6_NOT_DYNAMIC = [
    "Follow-up",
    "Month 6",
    "Event is not dynamic",
    "Event Name: ev_FUPM6 is 1 of 2 events in eg_FUP but has no Dynamic Rule",
]


def _rows(sheet):
    return [list(row) for row in sheet.iter_rows(min_row=2, values_only=True)]


def _findings(output):
    sheet = load_workbook(io.BytesIO(output.data))["Form Definition Review"]
    return [row[3] for row in sheet.iter_rows(min_row=2, values_only=True)]


def _header_format(cell):
    border = cell.border
    return (
        cell.fill.fgColor.rgb,
        cell.font.b,
        (border.left.style, border.top.style, border.right.style, border.bottom.style),
        (cell.alignment.horizontal, cell.alignment.vertical, cell.alignment.wrap_text),
    )


def _look(sheet):
    """A review sheet as the reviewer sees it: header, its format, widths, rows."""
    return {
        "header": [cell.value for cell in sheet[1]],
        "header formats": {_header_format(cell) for cell in sheet[1]},
        "header height": sheet.row_dimensions[1].height,
        "widths": {
            key: (column.min, column.max, column.width)
            for key, column in sheet.column_dimensions.items()
        },
        "rows": [list(row) for row in sheet.iter_rows(min_row=2, values_only=True)],
        "styled rows": {
            cell.has_style for row in sheet.iter_rows(min_row=2) for cell in row
        },
    }


#: The blue header every review sheet has.
BLUE_HEADER = (
    "FFB7DEE8",
    True,
    ("medium", "medium", "medium", "medium"),
    ("center", "center", True),
)


def test_it_lists_the_problems_it_finds():
    output = sds.run(_upload(_sds_workbook(), "STUDY01-SDS v3.xlsx"))

    assert output.name.startswith("STUDY01 Peer Review Automation Output ")
    assert load_workbook(io.BytesIO(output.data)).sheetnames == [
        "Form Definition Review"
    ]
    assert _findings(output) == [
        "Item Name Length",
        "Not Required",
        "Date Field - No Future Date",
        "Item Name and External ID not matching",
        "Item Group Name and External ID mismatch",
        "Item Group does not have Visual Group selected Yes",
        "Item Group does not have Header Visible selected Yes",
    ]


def test_naming_checks_are_added_when_asked_for():
    output = sds.run(_upload(_sds_workbook(), "STUDY01-SDS.xlsx"), check_naming=True)

    assert "Wrong Item Name for Date Item" in _findings(output)


def test_the_validation_report_gets_its_own_sheet_without_the_ignored_errors():
    output = sds.run(
        _upload(_sds_workbook(), "STUDY01-SDS.xlsx"),
        validation=_upload(_validation_report(), "validation.csv"),
        file_name="Mine",
    )

    workbook = load_workbook(io.BytesIO(output.data))
    errors = [
        row[2]
        for row in workbook["Validation Review"].iter_rows(min_row=2, values_only=True)
    ]
    assert output.name.startswith("Mine ")
    assert errors == ["Missing label"]


def test_the_review_workbook_keeps_its_look():
    """Pins the sheets as 1.04 writes them: header, format, widths and rows."""
    output = sds.run(
        _upload(_sds_workbook(), "STUDY01-SDS.xlsx"),
        validation=_upload(_validation_report(), "validation.csv"),
    )

    workbook = load_workbook(io.BytesIO(output.data))
    assert workbook.sheetnames == ["Form Definition Review", "Validation Review"]
    assert _look(workbook["Form Definition Review"]) == {
        "header": [
            "Form Label",
            "Item Group Label",
            "Item",
            "Type of Error",
            "Details",
        ],
        "header formats": {BLUE_HEADER},
        "header height": 40,
        # A:C are set to 30 after fitting (Excel stores 30.7109375), even
        # though the labels in C are longer; D and E are fitted.
        "widths": {
            "A": (1, 3, 30.7109375),
            "D": (4, 4, 48.7109375),
            "E": (5, 5, 70.5703125),
        },
        "rows": [
            [
                "Demographics",
                "Subject",
                "Date of birth as written on the consent form",
                "Item Name Length",
                "BIRTH_DATE_OF_THE_SUBJECT_AS_WRITTEN has length of 36 characters",
            ],
            [
                "Demographics",
                "Subject",
                "Date of birth as written on the consent form",
                "Not Required",
                "Field should be required",
            ],
            [
                "Demographics",
                "Subject",
                "Date of birth as written on the consent form",
                "Date Field - No Future Date",
                "Date Field No Future Date needs to be selected",
            ],
            [
                "Demographics",
                "Subject",
                "Date of birth as written on the consent form",
                "Item Name and External ID not matching",
                "Item Name:BIRTH_DATE_OF_THE_SUBJECT_AS_WRITTEN | External ID:BRTHDAT",
            ],
            [
                "Demographics",
                "Subject",
                "n/a",
                "Item Group Name and External ID mismatch",
                "Item Group Name: IG_NS_DM | External ID:IG_DM_X",
            ],
            [
                "Demographics",
                "Subject",
                "n/a",
                "Item Group does not have Visual Group selected Yes",
                "Item Group Name: IG_NS_DM Visual Group should be Yes",
            ],
            [
                "Demographics",
                "Subject",
                "n/a",
                "Item Group does not have Header Visible selected Yes",
                "Item Group Name: IG_NS_DM Header Visible should be Yes",
            ],
        ],
        "styled rows": {False},
    }
    assert _look(workbook["Validation Review"]) == {
        "header": ["Category", "Section", "Error Name", "Description", "Object"],
        "header formats": {BLUE_HEADER},
        "header height": 40,
        "widths": {
            "A": (1, 3, 30.7109375),
            "D": (4, 4, 20.42578125),
            "E": (5, 5, 9.140625),
        },
        "rows": [["Form", "DM", "Missing label", "The field has no label.", "BRTHDAT"]],
        "styled rows": {False},
    }


def test_a_workbook_without_the_sds_sheets_says_what_it_needs():
    other = _workbook({"Other": pd.DataFrame({"a": [1]})})

    with pytest.raises(
        WorkflowInputError,
        match="STUDY01-SDS.xlsx has no Form Definitions or Codelists sheet",
    ):
        sds.run(_upload(other, "STUDY01-SDS.xlsx"))


def test_a_file_that_isnt_a_workbook_says_so():
    with pytest.raises(WorkflowInputError, match="isn't an SDS ZIP or workbook"):
        sds.run(_upload(b"not a workbook", "STUDY01-SDS.xlsx"))


def test_a_missing_column_is_named():
    sheets = _sheets_of(_sds_workbook())
    sheets["Form Definitions"] = sheets["Form Definitions"].drop(columns="Required")

    with pytest.raises(WorkflowInputError, match='has no "Required" column'):
        sds.run(_upload(_workbook(sheets), "STUDY01-SDS.xlsx"))


def test_a_blank_external_id_is_listed():
    """It used to stop the review with a TypeError."""
    sheets = _sheets_of(_sds_workbook())
    sheets["Form Definitions"]["External ID"] = NONE

    output = sds.run(_upload(_workbook(sheets), "STUDY01-SDS.xlsx"))

    sheet = load_workbook(io.BytesIO(output.data))["Form Definition Review"]
    details = {row[3]: row[4] for row in sheet.iter_rows(min_row=2, values_only=True)}
    assert details["Item Name and External ID not matching"] == (
        "Item Name:BIRTH_DATE_OF_THE_SUBJECT_AS_WRITTEN | External ID:blank"
    )
    assert details["Item Group Name and External ID mismatch"] == (
        "Item Group Name: IG_NS_DM | External ID:blank"
    )


def test_a_validation_file_that_isnt_raves_report_says_so():
    other = _upload(b"Name,Value\na,1\n", "notes.csv")

    with pytest.raises(WorkflowInputError, match="notes.csv has no Category"):
        sds.run(_upload(_sds_workbook(), "STUDY01-SDS.xlsx"), validation=other)


def test_the_suggested_name_has_no_stray_spaces():
    assert sds.default_file_name("C:/x/STUDY 01 - SDS.xlsx") == (
        "STUDY 01 Peer Review Automation Output"
    )
    assert sds.default_file_name(io.BytesIO()) == "Peer Review Automation Output"


def test_a_file_that_is_gone_says_so(tmp_path):
    with pytest.raises(WorkflowInputError, match="Couldn't find STUDY01-SDS.xlsx"):
        sds.run(str(tmp_path / "STUDY01-SDS.xlsx"))


def test_it_reads_a_path_too(tmp_path):
    path = tmp_path / "STUDY01-SDS.xlsx"
    path.write_bytes(_sds_workbook())

    assert sds.run(str(path)).data[:2] == b"PK"


def test_it_reads_the_sds_in_medidatas_zip():
    download = _zip({CRF_PDF: b"%PDF-1.4 made up", SDS_IN_ZIP: _sds_workbook()})

    output = sds.run(
        _upload(download, "STUDY01-Design_Specifications_010120261200.zip")
    )

    assert output.name.startswith("STUDY01 Peer Review Automation Output ")
    assert _findings(output) == _findings(sds.run(_upload(_sds_workbook(), SDS_IN_ZIP)))


def test_of_several_workbooks_in_a_zip_it_reads_the_sds():
    download = _zip(
        {"Val_Script_STUDY01.xlsx": _other_workbook(), SDS_IN_ZIP: _sds_workbook()}
    )

    output = sds.run(_upload(download, "STUDY01.zip"))

    assert "Item Name Length" in _findings(output)


def test_a_zip_without_a_workbook_says_so():
    with pytest.raises(
        WorkflowInputError,
        match=r"^STUDY01\.zip has no workbook \(\.xlsx\) in it, so it isn't an SDS ZIP\.$",
    ):
        sds.run(_upload(_zip({CRF_PDF: b"%PDF-1.4 made up"}), "STUDY01.zip"))


def test_a_zip_of_other_workbooks_says_so():
    """Like Medidata's Diff ZIP: two workbooks, neither of them the SDS."""
    diff = _zip(
        {
            "Diff_STUDY01.xlsx": _other_workbook(),
            "Val_Script_STUDY01.xlsx": _other_workbook(),
        }
    )

    with pytest.raises(
        WorkflowInputError,
        match="^Diff_STUDY01.zip has 2 workbooks in it and none with "
        "Design_Specifications in its name, so it isn't an SDS ZIP.$",
    ):
        sds.run(_upload(diff, "Diff_STUDY01.zip"))


def test_a_zip_of_two_sds_workbooks_says_to_choose_one():
    download = _zip(
        {
            SDS_IN_ZIP: _sds_workbook(),
            "STUDY01-Design_Specifications_020120261200.xlsx": _sds_workbook(),
        }
    )

    with pytest.raises(
        WorkflowInputError,
        match="^STUDY01.zip has 2 workbooks with Design_Specifications in their "
        "names; extract the one to review and choose it.$",
    ):
        sds.run(_upload(download, "STUDY01.zip"))


def test_a_zip_made_on_a_mac_is_read():
    """A Mac adds a "__MACOSX/._<name>" file for each file it zips."""
    download = _zip(
        {SDS_IN_ZIP: _sds_workbook(), f"__MACOSX/._{SDS_IN_ZIP}": b"\x00\x05\x16\x07"}
    )

    assert "Item Name Length" in _findings(sds.run(_upload(download, "STUDY01.zip")))


def test_a_zip_with_a_password_names_the_zip():
    download = _encrypted(_zip({SDS_IN_ZIP: _sds_workbook()}))

    with pytest.raises(
        WorkflowInputError,
        match=r"^Couldn't read STUDY01\.zip\. The file may be damaged or "
        "password-protected",
    ):
        sds.run(_upload(download, "STUDY01.zip"))


def test_a_validation_report_opened_as_text_still_works():
    report = io.StringIO(_validation_report().decode())

    output = sds.run(_upload(_sds_workbook(), SDS_IN_ZIP), validation=report)

    sheet = load_workbook(io.BytesIO(output.data))["Validation Review"]
    errors = [row[2] for row in sheet.iter_rows(min_row=2, values_only=True)]
    assert errors == ["Missing label"]


def test_the_schedule_shell_review_has_its_own_sheet():
    """No Form Definitions or Codelists sheet needed, and none written."""
    output = sds.run(_upload(_schedule_sds(), "STUDY01-SDS.xlsx"), schedule_only=True)

    workbook = load_workbook(io.BytesIO(output.data))
    assert output.name.startswith("STUDY01 Peer Review Automation Output ")
    assert workbook.sheetnames == ["Schedule Review"]
    look = _look(workbook["Schedule Review"])
    assert look["header"] == ["Event Group", "Event", "Type of Error", "Details"]
    assert look["header formats"] == {BLUE_HEADER}
    assert look["header height"] == 40
    assert look["widths"]["A"] == (1, 3, 30.7109375)
    assert look["rows"] == [MONTH_6_NOT_DYNAMIC]
    assert look["styled rows"] == {False}


def test_the_schedule_review_reads_medidatas_zip_and_raves_report():
    download = _zip({CRF_PDF: b"%PDF-1.4 made up", SDS_IN_ZIP: _schedule_sds()})
    report = _zip({"Validations_STUDY01.csv": _validation_report()})

    output = sds.run(
        _upload(download, "STUDY01.zip"),
        validation=_upload(report, "Validations_STUDY01.zip"),
        schedule_only=True,
    )

    workbook = load_workbook(io.BytesIO(output.data))
    assert workbook.sheetnames == ["Schedule Review", "Validation Review"]
    assert _rows(workbook["Schedule Review"]) == [MONTH_6_NOT_DYNAMIC]
    assert [row[2] for row in _rows(workbook["Validation Review"])] == ["Missing label"]


def test_the_schedule_review_checks_naming_when_asked():
    tree = _schedule_tree()
    tree.loc[4, "Dynamic Rule"] = "ADD_FUPM3"
    sds_file = _schedule_sds(tree)

    plain = sds.run(_upload(sds_file, "STUDY01-SDS.xlsx"), schedule_only=True)
    named = sds.run(
        _upload(sds_file, "STUDY01-SDS.xlsx"), schedule_only=True, check_naming=True
    )

    kinds = [
        row[2]
        for row in _rows(load_workbook(io.BytesIO(named.data))["Schedule Review"])
    ]
    assert _rows(load_workbook(io.BytesIO(plain.data))["Schedule Review"]) == [
        MONTH_6_NOT_DYNAMIC
    ]
    assert kinds == ["Wrong Event Dynamic Rule name", "Event is not dynamic"]


def test_text_pandas_would_read_as_missing_stays_text():
    """An Offset Type of "N/A" isn't None: pandas alone would make it blank."""
    tree = _schedule_tree()
    tree.loc[2, "Event Window: Offset Type"] = "N/A"

    output = sds.run(
        _upload(_schedule_sds(tree), "STUDY01-SDS.xlsx"), schedule_only=True
    )

    assert _rows(load_workbook(io.BytesIO(output.data))["Schedule Review"])[0] == [
        "Subject Status",
        "Subject Status",
        "Event Offset Type is not None",
        "Event Name: ev_STATUS | Offset Type: N/A",
    ]


def test_an_sds_without_a_schedule_says_so():
    with pytest.raises(
        WorkflowInputError,
        match="^STUDY01-SDS.xlsx has no Schedule - Tree sheet, so it isn't an SDS "
        "workbook.$",
    ):
        sds.run(_upload(_sds_workbook(), "STUDY01-SDS.xlsx"), schedule_only=True)


def test_a_missing_schedule_column_is_named():
    tree = _schedule_tree().drop(columns="Event Window: Overdue Days")

    with pytest.raises(
        WorkflowInputError,
        match='^STUDY01-SDS.xlsx has no "Event Window: Overdue Days" column in its '
        "Schedule - Tree sheet, which the SDS review reads.$",
    ):
        sds.run(_upload(_schedule_sds(tree), "STUDY01-SDS.xlsx"), schedule_only=True)


def test_missing_schedule_columns_are_all_named():
    tree = _schedule_tree().drop(
        columns=["Event Window: Overdue Days", "Event: No Future Date"]
    )

    with pytest.raises(
        WorkflowInputError,
        match='has no "Event Window: Overdue Days", "Event: No Future Date" columns ',
    ):
        sds.run(_upload(_schedule_sds(tree), "STUDY01-SDS.xlsx"), schedule_only=True)


def test_a_file_read_before_is_read_from_its_start():
    upload = _upload(_zip({SDS_IN_ZIP: _sds_workbook()}), "STUDY01.zip")
    upload.read()  # Where a first, failed attempt would leave it.

    assert "Item Name Length" in _findings(sds.run(upload))


def test_the_validation_report_can_be_raves_zip():
    # The CDDCompare report comes first by name, so it's skipped by its columns.
    download = _zip(
        {
            "Validations_CDDCompare_STUDY01_010120261200.csv": _cdd_compare(),
            "Validations_STUDY01_010120261200.csv": _validation_report(),
        }
    )

    output = sds.run(
        _upload(_sds_workbook(), SDS_IN_ZIP),
        validation=_upload(download, "Validations_STUDY01_010120261200.zip"),
    )

    sheet = load_workbook(io.BytesIO(output.data))["Validation Review"]
    errors = [row[2] for row in sheet.iter_rows(min_row=2, values_only=True)]
    assert errors == ["Missing label"]


def test_a_validation_zip_without_the_report_says_so():
    download = _zip({"Validations_CDDCompare_STUDY01.csv": _cdd_compare()})

    with pytest.raises(
        WorkflowInputError,
        match="^Validations_STUDY01.zip has no CSV with the Category, Section, "
        "Error Name, Description, Object columns in it",
    ):
        sds.run(
            _upload(_sds_workbook(), SDS_IN_ZIP),
            validation=_upload(download, "Validations_STUDY01.zip"),
        )
