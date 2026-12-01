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

    The item's label is longer than 30 characters, wider than column C. Its
    study setup has no casebook signature statement, no DMR plan and no
    S_SETSS_ENROLLED rule (only S_SETSS_ENROLLED2).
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
            "Controlling Item": [NONE, NONE],
            "Controlling Item Values": [NONE, NONE],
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
    settings = pd.DataFrame(
        {
            "Setting": [
                "Casebook Signature Definition : Method",
                "Casebook Signature Definition : Meaning",
                "Casebook Signature Definition : Statement",
                "Study Closeout Signature Definition : Method",
                "Study Closeout Signature Definition : Meaning",
                "Study Closeout Signature Definition : Statement",
            ],
            "Value": ["Electronic", "Signed", NONE, "Electronic", "Signed", "I attest"],
        }
    )
    plans = pd.DataFrame({"Name": ["SDV Plan", NONE], "Review Task": ["SDV", NONE]})
    rules = pd.DataFrame({"Name": ["S_SETSS_ENROLLED2", "S_SETSS_WITHDRAWN"]})
    return _workbook(
        {
            "Form Definitions": forms,
            "Codelists": codelists,
            "Study Settings": settings,
            "Review Plans": plans,
            "Rules": rules,
        }
    )


#: The setup sheets of an SDS, which only the form review reads.
SETUP_SHEETS = ["Study Settings", "Review Plans", "Rules"]
#: What the study setup review finds in :func:`_sds_workbook`.
SETUP_FINDINGS = [
    [
        "Study Settings",
        "Casebook Signature Definition : Statement",
        "Signature definition is missing",
        "Casebook Signature Definition : Statement has no value",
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
]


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
            "Repeats": ["", "No", "No", "No", "No", "", "No"],
            "RMax": [""] * 7,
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

    workbook = load_workbook(io.BytesIO(output.data))
    assert output.name.startswith("STUDY01 Peer Review Automation Output ")
    assert workbook.sheetnames == ["Form Definition Review", "Study Setup Review"]
    assert _rows(workbook["Study Setup Review"]) == SETUP_FINDINGS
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


#: The Form Definitions columns the form checks read for these items.
FORM_COLUMNS = [
    "Form Label",
    "Item Group Label",
    "Label",
    "Item Name",
    "External ID",
    "Required",
    "Data Type",
    "No Future Date",
    "Codelist",
    "Control Type",
    "Item Group Name",
    "Visual Group",
    "Header Visible",
    "Hover Help",
    "Mask",
    "Derived",
    "Unit Codelist",
    "Controlling Item",
    "Controlling Item Values",
]


def _naming_sds(*item_groups) -> bytes:
    """A made-up SDS with clean names but for the ones under test.

    Each item group is (form, item group name, [(item name, codelist), ...]);
    an item is a codelist item (a Text item when its codelist is None), and
    each codelist has two choices.
    """
    rows, codelists = [], []
    for form, group, items in item_groups:
        rows.append(
            {
                "Form Label": form,
                "Item Group Label": group,
                "External ID": group,
                "Item Group Name": group,
                "Visual Group": "Yes",
                "Header Visible": "Yes",
            }
        )
        for name, codelist in items:
            rows.append(
                {
                    "Form Label": form,
                    "Item Group Label": group,
                    "Label": name,
                    "Item Name": name,
                    "External ID": name,
                    "Required": "Yes",
                    "Data Type": "Codelist" if codelist else "Text",
                    "No Future Date": "No",
                    "Codelist": codelist or NONE,
                    "Control Type": "Radio Buttons - Horizontal",
                    "Item Group Name": group,
                }
            )
            codelists.append(codelist)
    choices = pd.DataFrame(
        [
            {"Name": codelist, "Hidden": False, "Choice Code": code}
            for codelist in sorted({c for c in codelists if c})
            for code in (1, 2)
        ],
        columns=["Name", "Hidden", "Choice Code"],
    )
    return _workbook(
        {
            "Form Definitions": pd.DataFrame(rows, columns=FORM_COLUMNS),
            "Codelists": choices,
        }
    )


def _naming_findings(sds_file: bytes) -> list:
    """The YS/NS findings of a review with naming checks: (form, type, details)."""
    output = sds.run(_upload(sds_file, "STUDY01-SDS.xlsx"), check_naming=True)
    sheet = load_workbook(io.BytesIO(output.data))["Form Definition Review"]
    return [
        (row[0], row[3], row[4])
        for row in sheet.iter_rows(min_row=2, values_only=True)
        if "shared" in row[3].lower()
    ]


def test_an_item_in_one_item_group_must_be_ns_whatever_its_codelist_part_says():
    """The codelist part (_cl_NS_...) used to hide the item's own YS."""
    sds_file = _naming_sds(
        ("Adverse Event", "IG_NS_NA_AE1", [("CL_YS_NH_AETRT_cl_NS_TRT1", "cl_NS_TRT1")])
    )

    assert _naming_findings(sds_file) == [
        (
            "Adverse Event",
            "Not shared item named as YS or missing NS",
            "Item Name:CL_YS_NH_AETRT_cl_NS_TRT1 is not shared",
        )
    ]


def test_an_item_reused_across_forms_in_one_item_group_is_not_shared():
    visit = [("CL_NS_NH_VISIT_cl_NS_VISIT1", "cl_NS_VISIT1")]

    sds_file = _naming_sds(
        ("Month 3", "IG_YS_NA_VISIT1", visit), ("Month 6", "IG_YS_NA_VISIT1", visit)
    )

    assert _naming_findings(sds_file) == []


def test_an_item_in_two_item_groups_must_be_ys_and_is_listed_once():
    """On its first row, even with its codelist part saying YS (the old blind spot)."""
    done = ("CL_NS_NH_DONE_cl_YS_YN1", "cl_YS_YN1")
    medication = [done, ("CL_NS_NH_ONGO_cl_YS_YN1", "cl_YS_YN1")]
    # Three rows of the item, in two item groups (one of them in two forms).
    sds_file = _naming_sds(
        ("Adverse Event", "IG_NS_NA_AE1", [done]),
        ("Medication", "IG_YS_NA_CM1", medication),
        ("Medication Log", "IG_YS_NA_CM1", medication),
    )

    assert _naming_findings(sds_file) == [
        (
            "Adverse Event",
            "Shared item named as NS or missing YS",
            "Item Name:CL_NS_NH_DONE_cl_YS_YN1 is shared 2 times",
        )
    ]


def test_a_codelist_is_shared_when_more_than_one_item_uses_it():
    sds_file = _naming_sds(
        (
            "Adverse Event",
            "IG_NS_NA_AE1",
            [
                ("CL_NS_NH_SER_cl_NS_YN1", "cl_NS_YN1"),
                ("CL_NS_NH_ONGO_cl_NS_YN1", "cl_NS_YN1"),
                ("CL_NS_NH_GRADE_cl_YS_GRADE1", "cl_YS_GRADE1"),
            ],
        )
    )

    assert _naming_findings(sds_file) == [
        (
            "Adverse Event",
            "Shared codelist named as NS or missing YS",
            "Codelist:cl_NS_YN1 is shared 2 times",
        ),
        (
            "Adverse Event",
            "Shared codelist named as NS or missing YS",
            "Codelist:cl_NS_YN1 is shared 2 times",
        ),
        (
            "Adverse Event",
            "Not shared codelist named as YS or missing NS",
            "Codelist:cl_YS_GRADE1 is not shared.",
        ),
    ]


def test_an_item_group_in_two_forms_must_be_ys():
    visit = [("CL_NS_NH_VISIT_cl_NS_VISIT1", "cl_NS_VISIT1")]

    sds_file = _naming_sds(
        ("Month 3", "IG_NS_NA_VISIT1", visit), ("Month 6", "IG_NS_NA_VISIT1", visit)
    )

    assert _naming_findings(sds_file) == [
        (
            "Month 3",
            "Shared item group named as NS or missing YS",
            "Item Group Name: IG_NS_NA_VISIT1 is shared 2 times",
        ),
        (
            "Month 6",
            "Shared item group named as NS or missing YS",
            "Item Group Name: IG_NS_NA_VISIT1 is shared 2 times",
        ),
    ]


def test_a_name_without_a_marker_is_flagged_not_a_crash():
    sds_file = _naming_sds(("Demographics", "IG_NS_NA_DM1", [("SEX", None)]))

    assert _naming_findings(sds_file) == [
        (
            "Demographics",
            "Not shared item named as YS or missing NS",
            "Item Name:SEX is not shared",
        )
    ]


#: The End of Study reason item of :func:`_controlled_sds`, written as a
#: Controlling Item ("<item group>.<item>").
REASON = "IG_NS_NA_EOS1.CL_NS_NH_EOSREAS_cl_NS_EOSREAS1"


def _controlled_sds(values, group_values=NONE, controller=REASON) -> bytes:
    """A made-up SDS where *controller* controls an item and an item group.

    The reason's codelist has codes 1 and 2, a hidden 4, and a blank code
    on its first row, as real codelists do. *values* control the "Specify"
    item, *group_values* the Adverse Event item group.
    """
    rows = [
        {"Item Group Name": "IG_NS_NA_EOS1", "Form Label": "End of Study"},
        {
            "Form Label": "End of Study",
            "Item Group Name": "IG_NS_NA_EOS1",
            "Item Name": "CL_NS_NH_EOSREAS_cl_NS_EOSREAS1",
            "Label": "Reason",
            "Data Type": "Codelist",
            "Codelist": "cl_NS_EOSREAS1",
            "Control Type": "Radio Buttons - Horizontal",
        },
        {
            "Form Label": "End of Study",
            "Item Group Name": "IG_NS_NA_EOS1",
            "Item Name": "TX_NS_YH_EOSTERM",
            "Label": "Specify",
            "Data Type": "Text",
            "Controlling Item": controller,
            "Controlling Item Values": values,
        },
        {
            "Form Label": "Adverse Event",
            "Item Group Name": "IG_NS_NA_AE1",
            "Controlling Item": controller,
            "Controlling Item Values": group_values,
        },
    ]
    for row in rows:
        row.update(
            {
                "Item Group Label": row["Item Group Name"],
                "External ID": row.get("Item Name", row["Item Group Name"]),
                "Required": "Yes",
                "No Future Date": "No",
                "Visual Group": "Yes",
                "Header Visible": "Yes",
            }
        )
    codes = pd.DataFrame(
        {
            "Name": ["cl_NS_EOSREAS1"] * 4,
            "Hidden": [False, False, False, True],
            # Blank first, so pandas alone would read the codes as 1.0, 2.0, 4.0.
            "Choice Code": [NONE, 1, 2, 4],
        }
    )
    return _workbook(
        {
            "Form Definitions": pd.DataFrame(rows, columns=FORM_COLUMNS),
            "Codelists": codes,
        }
    )


def _controlled_findings(sds_file: bytes) -> list:
    """The "Controlling Item Value not in codelist" rows: (form, item, details)."""
    output = sds.run(_upload(sds_file, "STUDY01-SDS.xlsx"))
    sheet = load_workbook(io.BytesIO(output.data))["Form Definition Review"]
    return [
        (row[0], row[2], row[4])
        for row in sheet.iter_rows(min_row=2, values_only=True)
        if row[3] == "Controlling Item Value not in codelist"
    ]


def test_controlling_values_not_in_the_codelist_are_listed():
    """Spaces and blanks don't matter; a hidden code (4) counts as in the codelist."""
    assert _controlled_findings(_controlled_sds("1, 4,5 ,6,", group_values="2,9")) == [
        (
            "End of Study",
            "Specify",
            f"Item Name: TX_NS_YH_EOSTERM | Controlling Item: {REASON} | "
            "not in cl_NS_EOSREAS1: 5, 6",
        ),
        (
            "Adverse Event",
            "n/a",
            f"Item Group Name: IG_NS_NA_AE1 | Controlling Item: {REASON} | "
            "not in cl_NS_EOSREAS1: 9",
        ),
    ]


def test_controlling_values_in_the_codelist_pass():
    assert _controlled_findings(_controlled_sds("1,2,4", group_values="1")) == []


def test_a_numeric_controlling_value_is_compared_as_written():
    """A cell of 5 isn't read as 5.0, nor a code of 1 as 1.0."""
    assert _controlled_findings(_controlled_sds(5, group_values=1)) == [
        (
            "End of Study",
            "Specify",
            f"Item Name: TX_NS_YH_EOSTERM | Controlling Item: {REASON} | "
            "not in cl_NS_EOSREAS1: 5",
        )
    ]


@pytest.mark.parametrize(
    "controller",
    [
        "IG_NS_NA_EOS1.CL_NS_NH_OTHER_cl_NS_EOSREAS1",  # Not an item of the SDS.
        "IG_NS_NA_EOS1.TX_NS_YH_EOSTERM",  # Not a codelist item.
        "CL_NS_NH_EOSREAS_cl_NS_EOSREAS1",  # No item group.
    ],
)
def test_a_controller_without_codes_to_compare_is_skipped(controller):
    sds_file = _controlled_sds("7", group_values="8", controller=controller)

    assert _controlled_findings(sds_file) == []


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
    """Pins the sheets as 1.06 writes them: header, format, widths and rows."""
    output = sds.run(
        _upload(_sds_workbook(), "STUDY01-SDS.xlsx"),
        validation=_upload(_validation_report(), "validation.csv"),
    )

    workbook = load_workbook(io.BytesIO(output.data))
    assert workbook.sheetnames == [
        "Form Definition Review",
        "Study Setup Review",
        "Validation Review",
    ]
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
    assert _look(workbook["Study Setup Review"]) == {
        "header": ["SDS Sheet", "Setting", "Type of Error", "Details"],
        "header formats": {BLUE_HEADER},
        "header height": 40,
        # The settings' names run past column B's 30, so Details repeats them.
        "widths": {"A": (1, 3, 30.7109375), "D": (4, 4, 50.0)},
        "rows": SETUP_FINDINGS,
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


def _spaces_sds(*forms) -> bytes:
    """A made-up SDS that passes the form checks but for its labels and names.

    Each form is (name, label, short label, [item groups]); each item group
    is (name, label, [(item name, label, short label), ...]) of Text items.
    """
    rows = []
    for form_name, form_label, form_short_label, groups in forms:
        form = {
            "Form Name": form_name,
            "Form Label": form_label,
            "Form Short Label": form_short_label,
        }
        for group_name, group_label, items in groups:
            group = {
                **form,
                "Item Group Name": group_name,
                "Item Group Label": group_label,
            }
            rows.append(
                {
                    **group,
                    "External ID": group_name,
                    "Visual Group": "Yes",
                    "Header Visible": "Yes",
                }
            )
            for item_name, label, short_label in items:
                rows.append(
                    {
                        **group,
                        "Item Name": item_name,
                        "External ID": item_name,
                        "Label": label,
                        "Short Label": short_label,
                        "Required": "Yes",
                        "Data Type": "Text",
                        "No Future Date": "No",
                    }
                )
    columns = [*FORM_COLUMNS, "Form Name", "Form Short Label", "Short Label"]
    return _workbook(
        {
            "Form Definitions": pd.DataFrame(rows, columns=columns),
            "Codelists": pd.DataFrame(columns=["Name", "Hidden", "Choice Code"]),
        }
    )


def _form_review(sds_file: bytes, *, check_naming=False) -> list:
    output = sds.run(_upload(sds_file, "STUDY01-SDS.xlsx"), check_naming=check_naming)
    return _rows(load_workbook(io.BytesIO(output.data))["Form Definition Review"])


def test_a_form_s_labels_and_name_are_checked_once_on_its_first_row():
    vitals = (
        "IG_NS_NA_VS1",
        "Vital Signs",
        [("VSDAT", "Date", "Date"), ("VSTEMP", "Temperature", "Temp")],
    )

    assert _form_review(_spaces_sds(("VS ", "Vital Signs ", "Vitals\t", [vitals]))) == [
        [
            "Vital Signs ",
            "n/a",
            "n/a",
            "Extra spaces in label",
            'Form Name: VS | Form Label: "Vital Signs "',
        ],
        [
            "Vital Signs ",
            "n/a",
            "n/a",
            "Tab or other white space in label",
            'Form Name: VS | Form Short Label: "Vitals[tab]"',
        ],
        ["Vital Signs ", "n/a", "n/a", "Extra spaces in name", 'Form Name: "VS "'],
    ]


def test_an_item_group_in_two_forms_is_checked_once():
    medications = (
        "IG_YS_NA_CM1",
        " Concomitant Medication",
        [("CMTRT", "Medication", "Medication")],
    )
    sds_file = _spaces_sds(
        ("CM", "Medications", "Medications", [medications]),
        ("CM2", "Medications 2", "Medications 2", [medications]),
    )

    assert _form_review(sds_file) == [
        [
            "Medications",
            " Concomitant Medication",
            "n/a",
            "Extra spaces in label",
            'Item Group Name: IG_YS_NA_CM1 | Item Group Label: " Concomitant Medication"',
        ]
    ]


def test_an_item_is_checked_once_per_item_group_it_is_in():
    """Its first form only; in another item group it's another item."""
    label = "Response for\tExtramedullary Disease"
    items = [("RSPDAT ", label, "Response ")]
    first = ("IG_NS_NA_RSP1", "Response", items)
    second = ("IG_NS_NA_RSP2", "Response 2", items)
    sds_file = _spaces_sds(
        ("RSP", "Response", "Response", [first, second]),
        ("RSP2", "Response Again", "Response Again", [first]),
    )

    def item(group_label):
        return [
            ["Response", group_label, label, kind, details]
            for kind, details in (
                (
                    "Extra spaces in label",
                    'Item Name: RSPDAT | Short Label: "Response "',
                ),
                (
                    "Tab or other white space in label",
                    'Item Name: RSPDAT | Label: "Response for[tab]Extramedullary Disease"',
                ),
                (
                    "Extra spaces in name",
                    'Item Name: "RSPDAT " | External ID: "RSPDAT "',
                ),
            )
        ]

    assert _form_review(sds_file) == item("Response") + item("Response 2")


def test_a_row_s_space_findings_come_in_their_places():
    """The form's first, the item group's after its checks, before naming."""
    sheets = _sheets_of(
        _spaces_sds(("VS", "Vital Signs ", "Vitals", [("IG_YS_NA_VS1", "Vitals ", [])]))
    )
    sheets["Form Definitions"].loc[0, "External ID"] = "IG_X"

    rows = _form_review(_workbook(sheets), check_naming=True)

    assert [(row[3], row[4]) for row in rows] == [
        ("Extra spaces in label", 'Form Name: VS | Form Label: "Vital Signs "'),
        (
            "Item Group Name and External ID mismatch",
            "Item Group Name: IG_YS_NA_VS1 | External ID:IG_X",
        ),
        (
            "Extra spaces in label",
            'Item Group Name: IG_YS_NA_VS1 | Item Group Label: "Vitals "',
        ),
        (
            "Not shared item group named as YS or missing NS",
            "Item Group Name: IG_YS_NA_VS1 is not shared",
        ),
    ]


def test_an_item_s_space_findings_come_after_its_checks_and_before_naming():
    vitals = ("IG_NS_NA_VS1", "Vitals", [("VSTEMP", "Temperature ", "Temp")])
    sheets = _sheets_of(_spaces_sds(("VS", "Vitals", "Vitals", [vitals])))
    sheets["Form Definitions"].loc[1, "Required"] = "No"

    rows = _form_review(_workbook(sheets), check_naming=True)

    assert [row[3] for row in rows] == [
        "Not Required",
        "Extra spaces in label",
        "Wrong Item Name for Text Item",
        "Not shared item named as YS or missing NS",
    ]


def test_space_findings_come_after_the_controlling_value_check():
    sheets = _sheets_of(_controlled_sds("5", group_values="9"))
    sheets["Form Definitions"].loc[2, "Label"] = "Specify "
    sheets["Form Definitions"].loc[3, "Item Group Label"] = "Adverse Event "

    rows = _form_review(_workbook(sheets))

    assert [
        (row[0], row[2], row[3]) for row in rows if row[2] in ("Specify ", "n/a")
    ] == [
        ("End of Study", "Specify ", "Controlling Item Value not in codelist"),
        ("End of Study", "Specify ", "Extra spaces in label"),
        ("Adverse Event", "n/a", "Controlling Item Value not in codelist"),
        ("Adverse Event", "n/a", "Extra spaces in label"),
    ]


def test_a_sheet_without_form_names_or_short_labels_is_still_checked():
    """The form goes by its label, with no name to show or check."""
    sheets = _sheets_of(_sds_workbook())
    sheets["Form Definitions"]["Form Label"] = "Demographics "

    rows = _form_review(_workbook(sheets))

    assert [row for row in rows if "space" in row[3]] == [
        [
            "Demographics ",
            "n/a",
            "n/a",
            "Extra spaces in label",
            'Form Label: "Demographics "',
        ]
    ]


def _codelist(name, choices, *, external_id=None) -> list:
    """A codelist's rows, as exports have them.

    A first row with its name and External ID, then each (code, label)
    choice under the same name.
    """
    first = {"Name": name, "External ID": name if external_id is None else external_id}
    return [first] + [
        {"Name": name, "Choice Code": code, "Choice Label": label, "Hidden": False}
        for code, label in choices
    ]


def _choices_sds(items, codelists, units=None) -> bytes:
    """A made-up SDS of one item group of Text items, and their codelists.

    Each item is (name, codelist, unit codelist). *codelists* and, if
    given, *units* are the rows of the Codelists and Unit Codelists sheets.
    """
    group = {
        "Form Label": "Lab",
        "Item Group Label": "Lab",
        "Item Group Name": "IG_NS_NA_LB1",
    }
    rows = [
        {
            **group,
            "External ID": "IG_NS_NA_LB1",
            "Visual Group": "Yes",
            "Header Visible": "Yes",
        }
    ]
    for name, codelist, unit in items:
        rows.append(
            {
                **group,
                "Item Name": name,
                "External ID": name,
                "Label": name,
                "Required": "Yes",
                "Data Type": "Text",
                "No Future Date": "No",
                "Codelist": codelist,
                "Unit Codelist": unit,
            }
        )
    columns = ["Name", "External ID", "Choice Code", "Choice Label", "Hidden"]
    sheets = {
        "Form Definitions": pd.DataFrame(rows, columns=FORM_COLUMNS),
        "Codelists": pd.DataFrame(codelists, columns=columns),
    }
    if units is not None:
        sheets["Unit Codelists"] = pd.DataFrame(units, columns=columns)
    return _workbook(sheets)


def _space_rows(sds_file: bytes) -> list:
    """The space findings of a form review."""
    return [row for row in _form_review(sds_file) if "space" in row[3]]


def test_a_codelist_s_choices_are_checked_on_the_first_item_using_it():
    grades = _codelist(
        "cl_NS_GRADE1", [(1, "Grade 1"), (4, "Grade  4"), (5, "Grade\t5")]
    )
    items = [("LBGRADE", "cl_NS_GRADE1", NONE), ("AEGRADE", "cl_NS_GRADE1", NONE)]

    assert _space_rows(_choices_sds(items, grades)) == [
        [
            "Lab",
            "Lab",
            "LBGRADE",
            "Extra spaces in label",
            'Codelist: cl_NS_GRADE1 | Choice Code: 4 | Choice Label: "Grade  4"',
        ],
        [
            "Lab",
            "Lab",
            "LBGRADE",
            "Tab or other white space in label",
            'Codelist: cl_NS_GRADE1 | Choice Code: 5 | Choice Label: "Grade[tab]5"',
        ],
    ]


def test_a_unit_codelist_s_choices_are_checked_too():
    units = _codelist("UNIT_GLUC", [(1, "mg/dL "), (2, "mmol/L")])

    assert _space_rows(_choices_sds([("GLUC", NONE, "UNIT_GLUC")], [], units)) == [
        [
            "Lab",
            "Lab",
            "GLUC",
            "Extra spaces in label",
            'Unit Codelist: UNIT_GLUC | Choice Code: 1 | Choice Label: "mg/dL "',
        ]
    ]


def test_without_a_unit_codelists_sheet_units_are_skipped():
    assert _space_rows(_choices_sds([("GLUC", NONE, "UNIT_GLUC")], [])) == []


def test_an_unused_codelist_is_skipped():
    grades = _codelist("cl_NS_GRADE1", [(4, "Grade  4")])

    assert _space_rows(_choices_sds([("LBTEST", NONE, NONE)], grades)) == []


def test_a_codelist_s_name_and_external_id_are_checked_on_its_first_item():
    """The item names it without the space; names match with spaces trimmed."""
    grades = _codelist("cl_NS_GRADE1 ", [(1, "Grade 1")], external_id="cl_NS\xa0GRADE1")

    assert _space_rows(_choices_sds([("LBGRADE", "cl_NS_GRADE1", NONE)], grades)) == [
        ["Lab", "Lab", "LBGRADE", "Extra spaces in name", 'Codelist: "cl_NS_GRADE1 "'],
        [
            "Lab",
            "Lab",
            "LBGRADE",
            "Tab or other white space in name",
            'Codelist External ID: "cl_NS[no-break space]GRADE1"',
        ],
    ]


def test_a_choice_on_a_codelist_s_first_row_is_checked_too():
    """One row with the name and a choice; a choice without a code says so."""
    grades = [
        {
            "Name": "cl_NS_YN1",
            "External ID": "cl_NS_YN1",
            "Choice Code": 1,
            "Choice Label": "Yes ",
        },
        {"Name": "cl_NS_YN1", "Choice Label": "No ", "Hidden": False},
    ]

    assert [
        row[4]
        for row in _space_rows(_choices_sds([("IEYN", "cl_NS_YN1", NONE)], grades))
    ] == [
        'Codelist: cl_NS_YN1 | Choice Code: 1 | Choice Label: "Yes "',
        'Codelist: cl_NS_YN1 | Choice Code: blank | Choice Label: "No "',
    ]


def test_an_item_s_codelist_findings_follow_its_own():
    grades = _codelist("cl_NS_GRADE1", [(4, "Grade  4")])
    units = _codelist("UNIT_MG", [(1, "mg ")])
    sds_file = _choices_sds([("LBGRADE ", "cl_NS_GRADE1", "UNIT_MG")], grades, units)

    assert [(row[3], row[4]) for row in _space_rows(sds_file)] == [
        ("Extra spaces in label", 'Item Name: LBGRADE | Label: "LBGRADE "'),
        ("Extra spaces in name", 'Item Name: "LBGRADE " | External ID: "LBGRADE "'),
        (
            "Extra spaces in label",
            'Codelist: cl_NS_GRADE1 | Choice Code: 4 | Choice Label: "Grade  4"',
        ),
        (
            "Extra spaces in label",
            'Unit Codelist: UNIT_MG | Choice Code: 1 | Choice Label: "mg "',
        ),
    ]


def test_an_sds_without_the_setup_sheets_is_still_reviewed():
    sheets = _sheets_of(_sds_workbook())
    for name in SETUP_SHEETS:
        del sheets[name]

    output = sds.run(_upload(_workbook(sheets), "STUDY01-SDS.xlsx"))

    setup = load_workbook(io.BytesIO(output.data))["Study Setup Review"]
    assert _findings(output) == _findings(
        sds.run(_upload(_sds_workbook(), "STUDY01-SDS.xlsx"))
    )
    assert [row[3] for row in _rows(setup)] == [
        "The SDS has no Study Settings sheet",
        "The SDS has no Review Plans sheet",
        "The SDS has no Rules sheet",
    ]


def test_setup_text_pandas_would_read_as_missing_stays_text():
    """A statement of "NA" is one: pandas alone would make it blank."""
    sheets = _sheets_of(_sds_workbook())
    sheets["Study Settings"]["Value"] = sheets["Study Settings"]["Value"].fillna("NA")

    output = sds.run(_upload(_workbook(sheets), "STUDY01-SDS.xlsx"))

    setup = load_workbook(io.BytesIO(output.data))["Study Setup Review"]
    assert _rows(setup) == SETUP_FINDINGS[1:]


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


def test_the_schedule_review_leaves_the_forms_and_study_setup_out():
    """An SDS with all of them: the switch picks what's reviewed."""
    sheets = _sheets_of(_sds_workbook())
    sheets["Schedule - Tree"] = _schedule_tree()
    sds_file = _workbook(sheets)

    shell = sds.run(_upload(sds_file, "STUDY01-SDS.xlsx"), schedule_only=True)
    forms = sds.run(_upload(sds_file, "STUDY01-SDS.xlsx"))

    assert load_workbook(io.BytesIO(shell.data)).sheetnames == ["Schedule Review"]
    assert load_workbook(io.BytesIO(forms.data)).sheetnames == [
        "Form Definition Review",
        "Study Setup Review",
    ]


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


def test_the_schedule_review_names_a_form_with_stray_spaces():
    """Read from the SDS: the form row's Form Name says which form it is."""
    tree = _schedule_tree()
    tree["Form Name"] = ["", "", "", "", "", "PE", ""]
    tree.loc[5, "Form"] = "Physical Exam "

    output = sds.run(
        _upload(_schedule_sds(tree), "STUDY01-SDS.xlsx"), schedule_only=True
    )

    assert _rows(load_workbook(io.BytesIO(output.data))["Schedule Review"]) == [
        [
            "Follow-up",
            "Month 3",
            "Extra spaces in label",
            'Form Name: PE | Form: "Physical Exam "',
        ],
        MONTH_6_NOT_DYNAMIC,
    ]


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
