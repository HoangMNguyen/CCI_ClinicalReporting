"""Study 03325's DSMB report: Cohort B and the tissue listing (made-up data)."""

import io
import zipfile
from datetime import date

import pandas as pd
import pytest
from openpyxl import load_workbook

import cci_automation.dsmb.DSMB as dsmb

#: Cohort A, treated on Day 0 (2026-01-10).
COHORT_A = "100-03325-01"
#: Cohort B, Cycle 1 CAR T on 2026-02-10 and Cycle 2 on 2026-03-20.
COHORT_B = "100-03325-02"
#: Cohort B, consented but not treated yet.
COHORT_B_WAITING = "100-03325-03"
#: Cohort A, failed screening and went off study on 2025-12-20.
SCREEN_FAILED = "100-03325-04"

EXINF_DOSES = {
    "Volume CSF Removed for Cell Product Administration (mL) (IG_NS_NA_EXINF1.NM_NS_NH_CSFVOL)": 5,
    "Total Volume Administered (mL) (IG_NS_NA_EXINF1.NM_NS_NH_TOTVOL)": 5,
    "CAR T Cell Dose Administered (IG_NS_NA_EXINF1.NM_NS_YH_TDOS)": 2.5,
    "x 10 to the power of (IG_NS_NA_EXINF1.CL_NS_NH_TDOSXP_cl_YS_EX10POW1)": 7,
    "Total Cell Dose Administered (IG_NS_NA_EXINF1.NM_NS_YH_TOTDOS)": 4.0,
    "x 10 to the power of (IG_NS_NA_EXINF1.CL_NS_NH_TOTDOSXP_cl_YS_EX10POW1)": 7,
    "EGFR Transduction Efficiency (%) (IG_NS_NA_EXINF1.NM_NS_NH_EGFRINFTEFFP)": 60.0,
    "IL13Ra2 Transduction Efficiency (%) (IG_NS_NA_EXINF1.NM_NS_NH_IL13INFTEFFP)": 50.0,
}


def _exinf2(
    cycle, day, cell_dose, total_dose, egfr, cycle_number=True, administered="Yes"
):
    return {
        "Subject": COHORT_B,
        "Event Group Label": f"Cycle {cycle} Day {8 if cycle == 1 else 6}",
        "Event Date": day,
        "Cycle Number (IG_NS_NA_EXINF21.CL_YS_NH_CNUM_cl_NS_CNUM)": f"Cycle {cycle}"
        if cycle_number
        else "",
        "Were CART-EGFR-IL13Ra2 cells administered? (IG_NS_NA_EXINF21.CL_NS_NH_INFADMIN2_cl_YS_YN1)": administered,
        "Cell Product Administration Date (IG_NS_NA_EXINF21.DT_NS_NH_INFDAT)": day,
        "Volume CSF Removed for Cell Product Administration (mL) (IG_NS_NA_EXINF21.NM_NS_NH_CSFVOL)": 2,
        "Total Volume Administered (mL) (IG_NS_NA_EXINF21.NM_NS_NH_TOTVOL)": 5,
        "CAR T Cell Dose Administered (IG_NS_NA_EXINF21.NM_NS_YH_TDOS)": cell_dose,
        "x 10 to the power of (IG_NS_NA_EXINF21.CL_NS_NH_TDOSXP_cl_YS_EX10POW1)": 7,
        "Total Cell Dose Administered (IG_NS_NA_EXINF21.NM_NS_YH_TOTDOS)": total_dose,
        "x 10 to the power of (IG_NS_NA_EXINF21.CL_NS_NH_TOTDOSXP_cl_YS_EX10POW1)": 7,
        "EGFR Transduction Efficiency (%) (IG_NS_NA_EXINF21.NM_NS_NH_EGFRINFTEFFP)": egfr,
        "IL13Ra2 Transduction Efficiency (%) (IG_NS_NA_EXINF21.NM_NS_NH_IL13INFTEFFP)": 55.0,
    }


def _visit(form, subject, group, label, event, day, occurred="Yes"):
    return {
        "Subject": subject,
        "Event Group Name": group,
        "Event Group Label": label,
        "Event Label": event,
        "Event Date": day,
        f"Did the protocol-specified study visit occur? (IG_NS_NA_{form}1.CL_YS_NH_SVOCCUR_cl_YS_YN1)"
        if form != "DSSV2"
        else "Did the protocol-specified study visit occur? (IG_NS_NA_DSSV2.CL_YS_NH_SVOCCUR_cl_YS_YN1)": occurred,
    }


def _specimen(form, subject, day, sample_type, laboratory, group="eg_UNSRS"):
    collection = "RSC1" if form == "RSC" else "RSC21"
    return {
        "Subject": subject,
        "Event Group Name": group,
        "Event Date": day,
        f"Collection Date (IG_NS_NA_{collection}.DT_NS_NH_COLLDAT)": day,
        "Sample Type (IG_NS_NA_RSC2.CL_NS_YH_PCSMTYP_cl_NS_PCSMTYP1)": sample_type,
        "Research Laboratory (IG_NS_NA_RSC2.CL_NS_NH_PCLBNAM_cl_NS_PCLBNAME1)": laboratory,
    }


def _forms():
    """A made-up 03325 export: form name to its rows."""
    subjects = [COHORT_A, COHORT_B, COHORT_B_WAITING, SCREEN_FAILED]
    return {
        "DM": [
            {
                "Subject": subject,
                "Event Date": "2025-12-01",
                "Legal Sex (IG_NS_NA_DM1.CL_NS_YH_SEX_cl_NS_DMSEX1)": "Male",
                "Sex Assigned at Birth (IG_NS_NA_DM1.CL_NS_NH_BRTHSEX_cl_NS_DMSEX3)": "Male",
                "Gender Identity (IG_NS_NA_DM1.CL_NS_NH_GENDERID_cl_NS_DMSEX2)": "Male",
                "Specify Other Gender Identity (IG_NS_NA_DM1.TX_NS_NH_GENDERIDOTH)": "",
                "Date of Birth (IG_NS_NA_DM1.DT_NS_NH_BRTHDAT)": "1970-01-01",
                "Main Consent Date (IG_NS_NA_DM1.DT_NS_YH_RFICDAT)": "2025-12-01",
                "Race (IG_NS_NA_DM1.CL_NS_YH_RACE_cl_NS_DMRACE1)": "Caucasian",
                "Specify Other or Multiple Races (IG_NS_NA_DM1.TX_NS_NH_RACEOTH)": "",
                "Ethnicity (IG_NS_NA_DM1.CL_NS_NH_ETHNIC_cl_NS_DMETHNIC1)": "Non-Hispanic",
            }
            for subject in subjects
        ],
        "DSCA": [
            {
                "Subject": subject,
                "Event Date": "",
                "Cohort Assignment (IG_NS_NA_DSCA1.CL_NS_YH_CACHASCOD_cl_NS_COHORT1)": cohort,
            }
            for subject, cohort in zip(
                subjects, ["Cohort A", "Cohort B", "Cohort B", "Cohort A"]
            )
        ],
        "DSDLA": [
            {
                "Subject": subject,
                "Event Date": "",
                "Dose Level Assignment (IG_NS_NA_DSDLA1.CL_NS_YH_DLADOSELV_cl_NS_DOSELV1)": "Not Assigned"
                if subject == SCREEN_FAILED
                else "Dose Level 1 (DL1)",
            }
            for subject in subjects
        ],
        "IE": [
            {
                "Subject": subject,
                "Event Date": "2025-12-15",
                "Event Group Label": f"Step #{step} Screening/Eligibility",
                "Subject Meets All Study Eligibility (IG_NS_NA_IE3.CL_NS_YH_ELIGYN_cl_YS_YN1)": "No"
                if subject == SCREEN_FAILED
                else "Yes",
                "Other Screen Fail Reason (IG_NS_NA_IE4.TX_NS_YH_OTHRSFREAS)": "",
                "Screen Failure Reason (IG_NS_NA_IE4.CL_NS_YH_IECAT_cl_NS_IEREASSF1)": "",
                "Select the Primary Inclusion Criterion Excluding this Subject (IG_NS_NA_IE4.CL_NS_NH_ITESTCD_cl_NS_IEINCL1)": "",
                "Select the Primary Exclusion Criterion Excluding this Subject (IG_NS_NA_IE4.CL_NS_NH_ETESTCD_cl_NS_IEEXCL1)": "",
            }
            # A treated subject last at Step #1 hasn't failed screening
            for subject, step in zip(subjects, [2, 1, 2, 2])
        ],
        "EXINF": [
            {
                "Subject": COHORT_A,
                "Event Group Label": "Study Treatment",
                "Event Label": "Day 0",
                "Event Date": "2026-01-10",
                " Was study treatment administered? (IG_NS_NA_EXINF1.CL_NS_NH_INFADMIN_cl_YS_YN1)": "Yes",
                "Study Treatment Date (IG_NS_NA_EXINF1.DT_NS_NH_INFDAT)": "2026-01-10",
                **EXINF_DOSES,
            },
            {
                "Subject": COHORT_A,
                "Event Group Label": "Study Retreatment",
                "Event Label": "Day 0-R",
                "Event Date": "2026-03-15",
                " Was study treatment administered? (IG_NS_NA_EXINF1.CL_NS_NH_INFADMIN_cl_YS_YN1)": "Yes",
                "Study Treatment Date (IG_NS_NA_EXINF1.DT_NS_NH_INFDAT)": "2026-03-15",
                **EXINF_DOSES,
            },
        ],
        "EXINF2": [
            _exinf2(1, "2026-02-10", 2.5, 3.0, 70.0),
            # Below the 2.5x10^7 target dose
            _exinf2(2, "2026-03-20", 2.0, 3.5, 1.5),
            # No cycle number (taken from the visit) and no %scFV (EGFR)
            _exinf2(3, "2026-04-17", 2.5, 3.0, None, cycle_number=False),
            _exinf2(4, "2026-05-15", 2.5, 3.0, 70.0, administered="No"),
        ],
        # Only a subject who left the study has a submitted End of Study form
        "DSEOS": [
            {
                "Subject": SCREEN_FAILED,
                "Event Date": "",
                "End of Study Date (IG_NS_NA_DSEOS1.DT_NS_YH_EOSDAT)": "2025-12-20",
                "Reason for End of Study? (IG_NS_NA_DSEOS2.CL_NS_YH_EOSCOD1_cl_NS_EOSREAS1)": "Screen failure",
                "Provide Supportive Information (IG_NS_NA_DSEOS2.TX_NS_YH_EOSTERM)": "",
                "Principal Cause of Death (IG_NS_NA_DSEOS2.CL_NS_NH_PRCDTH_cl_NS_EOSCAD1)": "",
                "Specify Principal Cause of Death (IG_NS_NA_DSEOS2.TX_NS_NH_PRCDTHOS)": "",
                "Last Study Phase (IG_NS_NA_DSEOS1.CL_NS_YH_LSTUDYPS_cl_YS_STUDYPS1)": "",
                "Last Study Visit Completed in Primary Treatment (IG_NS_NA_DSEOS1.CL_NS_YH_EOSLSVPR_cl_NS_EOSTP1)": "",
                "Last Study Visit Completed in Retreatment (IG_NS_NA_DSEOS1.CL_NS_YH_EOSLSVRE_cl_NS_EOSTP2)": "",
            }
        ],
        "LBEGFR": [
            {
                "Subject": subject,
                "Event Date": "2025-12-10",
                "Amplification of EGFR (IG_NS_NA_LBEGFR2.CL_NS_YH_AMPEGFR_cl_YS_DTNDT1)": "Detected",
                "EGFRvIII Mutation (IG_NS_NA_LBEGFR2.CL_NS_NH_AMPEGFR8_cl_YS_DTNDT1)": "Not Done",
                "EGFR Mutation (IG_NS_NA_LBEGFR2.CL_NS_YH_EGFRMUT_cl_YS_DTNDT1)": "Not Done",
                "Laboratory Name (IG_NS_NA_LBEGFR1.CL_NS_NH_LBNAMEGFR_cl_NS_LBNAME2)": "NeoGenomics",
            }
            for subject in subjects
        ],
        "MHDIAG": [
            {
                "Subject": subject,
                "Event Date": "2025-12-10",
                "MGMT Result (IG_NS_NA_MHDIAG2.CL_NS_NH_MGMTRES_cl_NS_MGMTRES1)": "Not Detected",
            }
            for subject in subjects
        ],
        "DSSV": [
            _visit(
                "DSSV",
                COHORT_A,
                "eg_PTS",
                "Pre-Treatment Safety Visit",
                "Pre-Treatment Safety Visit",
                "2026-01-05",
            ),
            _visit(
                "DSSV", COHORT_A, "eg_PRMTX", "Study Treatment", "Day 0", "2026-01-10"
            ),
        ],
        "DSSVLTFU": [
            _visit(
                "DSSVLTFU",
                COHORT_A,
                "eg_LTFUP1",
                "LTFU Months 3-12",
                "LTFU Month 3",
                "2026-04-10",
                occurred="No",
            ),
        ],
        "DSSV2": [
            _visit(
                "DSSV2",
                COHORT_B,
                "eg_PTS",
                "Pre-Treatment Safety Visit",
                "Pre-Treatment Safety Visit",
                "2026-02-01",
            ),
            _visit(
                "DSSV2",
                COHORT_B,
                "eg_CBCY1",
                "Cycle 1 Day 8",
                "Cohort B Cycle 1",
                "2026-02-10",
            ),
            _visit(
                "DSSV2",
                COHORT_B,
                "eg_CBCY2",
                "Cycle 2 Day 6",
                "Cohort B Cycle 2",
                "2026-03-20",
            ),
            # Not done, so not the last visit completed
            _visit(
                "DSSV2",
                COHORT_B,
                "eg_CBCY2",
                "Cycle 2 Day 28",
                "Cohort B Cycle 2",
                "2026-04-11",
                occurred="No",
            ),
            _visit(
                "DSSV2",
                COHORT_B_WAITING,
                "eg_PTS",
                "Pre-Treatment Safety Visit",
                "Pre-Treatment Safety Visit",
                "2026-02-01",
            ),
        ],
        "RSC": [
            # Before Day 0, so not on study
            _specimen(
                "RSC", COHORT_A, "2025-12-20", "Tumor Tissue", "TCSL", group="eg_PTS"
            ),
            _specimen("RSC", COHORT_A, "2026-03-01", "Tumor Tissue", "TCSL"),
            _specimen("RSC", COHORT_A, "2026-03-01", "Tumor Tissue", "TTAB"),
            # The same sample entered again at a scheduled visit
            _specimen(
                "RSC",
                COHORT_A,
                "2026-03-01",
                "Tumor Tissue",
                "TCSL",
                group="eg_PRMTXFUP2",
            ),
            _specimen("RSC", COHORT_A, "2026-03-01", "Blood", "TCSL"),
        ],
        "RSC2": [
            _specimen("RSC2", COHORT_B, "2026-04-02", "Tumor Tissue", "TCSL"),
        ],
        "MHSG": [
            # A blank surgery entry on the same day comes first
            {"Subject": COHORT_A, "Event Date": "2026-03-01"},
            {
                "Subject": COHORT_A,
                "Event Date": "2026-03-01",
                "Reason for Surgery (IG_NS_NA_MHSG1.CL_NS_NH_REAS_cl_NS_REAS1)": "On-study Recurrence",
                "Date of Surgery (IG_NS_NA_MHSG1.DT_NS_NH_SGDAT)": "2026-03-01",
                "Site of Lesion (IG_NS_NA_MHSG2.CL_NS_NH_LS_cl_NS_LESSITE1)": "Temporal",
                "Tumor Laterality (IG_NS_NA_MHSG2.CL_NS_NH_TL_cl_NS_TUMLAT1)": "Left",
            },
        ],
    }


def _export(forms) -> io.BytesIO:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, rows in forms.items():
            form = pd.DataFrame(rows)
            form["Form Status"] = "Submitted"
            form["Form ILB Status"] = False
            archive.writestr(f"Core_Listings_{name}.csv", form.to_csv(index=False))
    buffer.seek(0)
    buffer.name = "Core_Listings_03325_x_2026_04_30.zip"
    return buffer


def _report(forms=None, cut_off_date=None):
    output = dsmb.run(
        _export(forms or _forms()), study="03325", cut_off_date=cut_off_date
    )
    return load_workbook(io.BytesIO(output.data))


def _rows(sheet, first_row):
    return [
        [cell for cell in row]
        for row in sheet.iter_rows(min_row=first_row, values_only=True)
        if any(cell is not None for cell in row)
    ]


def test_cohort_b_subjects_with_a_cycle_infusion_are_treated():
    report = _report()

    listing = {row[0]: row for row in _rows(report["DSMB-Enrollment Listing"], 2)}
    assert listing["03325-02"][9:12] == ["No", None, "Yes"]
    assert listing["03325-03"][11] == "Pending"
    demographics = report["DSMB-Demographics Statistics"]
    assert demographics["E2"].value == "Treated\nN=2"
    assert demographics["J1"].value == "Cohort B Enrollment"
    assert [demographics.cell(2, column).value for column in range(10, 14)] == [
        "Total Consented\nN=2",
        "Screen Fail\nN=0",
        "Eligible\nN=2",
        "Treated\nN=1",
    ]


COHORT_A_TREATMENT = [
    "03325-01",
    "Cohort A",
    "Dose Level 1 (DL1)",
    "N/A",
    "1/10/2026",
    5,
    5,
    "4x10^7",
    "2.5x10^7",
    "Y",
    "60.0%",
    "Y",
    "50.0%",
]


def test_the_treatment_listing_has_a_row_per_cohort_b_cycle():
    sheet = _report()["DSMB-Treatment Listing"]

    assert [cell.value for cell in sheet[1]] == [
        "Subject ID",
        "Cohort Assignment",
        "Dose Level Assignment",
        "Cycle",
        "Study Treatment Date",
        "Product Administration Volumes",
        None,
        "Cells Administered",
        None,
        None,
        "Transduction Efficiency",
        None,
        None,
    ]
    assert [cell.value for cell in sheet[2]][5:] == [
        "Volume CSF Removed",
        "Volume Administered",
        "Total Cell Dose",
        "CART-EGFR-IL13Ra2 Cell Dose",
        "Met Target Dose (Y/N)",
        "%scFV (EGFR)",
        "Met Target % scFV (EGFR) Flow (Y/N) (≥2%)",
        "%scFV (IL13Ra2)",
    ]
    assert _rows(sheet, 3) == [
        COHORT_A_TREATMENT,
        [
            "03325-02",
            "Cohort B",
            "Dose Level 1 (DL1)",
            "Cycle 1",
            "2/10/2026",
            2,
            5,
            "3x10^7",
            "2.5x10^7",
            "Y",
            "70.0%",
            "Y",
            "55.0%",
        ],
        [
            "03325-02",
            "Cohort B",
            "Dose Level 1 (DL1)",
            "Cycle 2",
            "3/20/2026",
            2,
            5,
            "3.5x10^7",
            "2x10^7",
            "N",
            "1.5%",
            "N",
            "55.0%",
        ],
        [
            "03325-02",
            "Cohort B",
            "Dose Level 1 (DL1)",
            "Cycle 3",
            "4/17/2026",
            2,
            5,
            "3x10^7",
            "2.5x10^7",
            "Y",
            None,
            None,
            "55.0%",
        ],
    ]


def test_the_retreatment_listing_still_has_cohort_a_day_0_r():
    sheet = _report()["DSMB-Retreatment Listing"]

    assert _rows(sheet, 3) == [
        [
            "03325-01",
            "Cohort A",
            "Dose Level 1 (DL1)",
            "3/15/2026",
            5,
            5,
            "4x10^7",
            "2.5x10^7",
            "60.0%",
            "Y",
            "50.0%",
        ]
    ]


def test_cohort_b_statistics_count_each_subjects_first_dose_and_say_so():
    sheet = _report()["DSMB-Treatment Statistics"]

    assert sheet["A3"].value == "Cohort A (N=1)"
    assert sheet["A7"].value == "Cohort B (N=1)*"
    assert [sheet.cell(8, column).value for column in range(1, 8)] == [
        "Mean SD",
        "3x10^7 (0)",
        "2.5x10^7 (0)",
        "1 (100.0%)",
        "70.00% (0.00%)",
        "1 (100.0%)",
        "55.00% (0.00%)",
    ]
    assert (
        sheet["A12"].value
        == "* Cohort B statistics use each subject's first CAR T dose."
    )
    # The footnote spills into the empty cells instead of widening column A
    assert sheet.column_dimensions["A"].width < 20


def test_cohort_b_statistics_take_each_subjects_earliest_dose():
    forms = _forms()
    # A second treated Cohort B subject, and an export listing the latest doses first
    forms["EXINF2"].append(
        {**_exinf2(1, "2026-02-12", 3.5, 4.0, 60.0), "Subject": COHORT_B_WAITING}
    )
    forms["EXINF2"].reverse()

    sheet = _report(forms)["DSMB-Treatment Statistics"]

    assert sheet["A7"].value == "Cohort B (N=2)*"
    assert [sheet.cell(8, column).value for column in range(2, 8)] == [
        "3.5x10^7 (7.07x10^6)",
        "3x10^7 (7.07x10^6)",
        "2 (100.0%)",
        "65.00% (7.07%)",
        "2 (100.0%)",
        "55.00% (0.00%)",
    ]


def test_cohort_b_statistics_use_the_first_dose_given_whatever_its_cycle():
    forms = _forms()
    # Cycle 1's CAR T wasn't given, so Cycle 2's is the first dose
    forms["EXINF2"][0] = _exinf2(1, "2026-02-10", 2.5, 3.0, 70.0, administered="No")

    sheet = _report(forms)["DSMB-Treatment Statistics"]

    assert sheet["A7"].value == "Cohort B (N=1)*"
    assert [sheet.cell(8, column).value for column in range(2, 8)] == [
        "3.5x10^7 (0)",
        "2x10^7 (0)",
        "0 (0.0%)",
        "1.50% (0.00%)",
        "0 (0.0%)",
        "55.00% (0.00%)",
    ]


def test_a_cut_off_before_any_cohort_b_infusion_still_builds_the_report():
    report = _report(cut_off_date=date(2026, 2, 5))

    statistics = report["DSMB-Treatment Statistics"]
    assert statistics["A7"].value == "Cohort B (N=0)*"
    assert statistics["D8"].value == "0 (0.0%)"
    assert statistics["F8"].value == "0 (0.0%)"
    assert _rows(report["DSMB-Treatment Listing"], 3) == [COHORT_A_TREATMENT]


@pytest.mark.parametrize(
    ("cut_off_date", "egfr_rows"),
    [
        # Before any EGFR result
        (date(2025, 12, 5), []),
        # After the EGFR results, before any subject is found eligible
        (
            date(2025, 12, 12),
            [
                [subject, "Detected", "Not Done", "Not Done", "Not Detected"]
                for subject in ["03325-01", "03325-02", "03325-03", "03325-04"]
            ],
        ),
    ],
)
def test_a_cut_off_before_any_subject_is_eligible_still_builds_the_report(
    cut_off_date, egfr_rows
):
    report = _report(cut_off_date=cut_off_date)

    demographics = report["DSMB-Demographics Statistics"]
    assert [demographics.cell(2, column).value for column in range(2, 6)] == [
        "Total Consented\nN=4",
        "Screen Fail\nN=0",
        "Eligible\nN=0",
        "Treated\nN=0",
    ]
    assert _rows(report["DSMB-EGFR_MGMT"], 2) == egfr_rows


def test_an_export_without_the_cohort_b_forms_still_builds_the_report():
    forms = _forms()
    for name in ("EXINF2", "DSSV2", "RSC", "RSC2", "MHSG"):
        del forms[name]

    report = _report(forms)

    assert report["DSMB-Treatment Statistics"]["A7"].value == "Cohort B (N=0)*"
    assert _rows(report["DSMB-Treatment Listing"], 3) == [COHORT_A_TREATMENT]


def test_cohort_b_statistics_with_blank_measures_still_build():
    forms = _forms()
    cycle_1 = forms["EXINF2"][0]
    for column in cycle_1:
        if "Dose Administered" in column or "Transduction Efficiency" in column:
            cycle_1[column] = None

    sheet = _report(forms)["DSMB-Treatment Statistics"]

    assert sheet["A7"].value == "Cohort B (N=1)*"
    assert [sheet.cell(8, column).value for column in range(2, 8)] == [
        None,
        None,
        "0 (0.0%)",
        None,
        "0 (0.0%)",
        None,
    ]


def _status_rows(report):
    return _rows(report["DSMB-Status_Treated Subjects"], 3)


def test_treated_cohort_b_subjects_get_a_status_row():
    rows = _status_rows(_report())

    # One row per subject, though Cohort B has a Treatment Listing row per cycle
    assert [row[0] for row in rows] == ["03325-01", "03325-02"]
    assert rows[1] == [
        "03325-02",
        "On Study/Active Treatment",
        "N/A",
        "N/A",
        # The Cycle 2 Day 28 visit didn't occur
        "Cycle 2 Day 6 (3/20/2026)",
        "N/A",
        "N/A",
    ]


@pytest.mark.parametrize(
    ("group", "label", "event", "status", "last_visit"),
    [
        (
            "eg_CBC2UNS",
            "Cohort B Cycle 2 Active Treatment Follow-Up Visit",
            "Cohort B Cycle 2 Active Treatment Follow-Up Visit",
            "On Study/Active Treatment",
            "Cohort B Cycle 2 Active Treatment Follow-Up Visit (5/1/2026)",
        ),
        (
            "eg_CBEST",
            "End of Study Treatment Visit",
            "End of Study Treatment Visit",
            "On Study/End of Study Treatment",
            "End of Study Treatment Visit (5/1/2026)",
        ),
    ],
)
def test_a_cohort_b_visit_after_the_cycles_sets_the_status(
    group, label, event, status, last_visit
):
    forms = _forms()
    forms["DSSV2"].append(_visit("DSSV2", COHORT_B, group, label, event, "2026-05-01"))

    row = _status_rows(_report(forms))[1]

    assert row[1] == status
    assert row[4] == last_visit


def test_the_status_sheet_has_no_safety_statistics():
    sheet = _report()["DSMB-Status_Treated Subjects"]

    assert sheet.max_column == 7
    assert sheet["J1"].value is None


def _ltfu_entry(subject, phase, reason):
    return {
        "Subject": subject,
        "Event Date": "",
        "From which Phase is the Subject entering Long-Term Follow-Up? (IG_NS_NA_DSINITLF1.CL_NS_NH_PHASELTFU_cl_NS_PHASE1)": phase,
        "Provide reason the Subject is entering into the Long-Term Follow-Up Phase (IG_NS_NA_DSINITLF2.CL_NS_NH_LTFUREAS_cl_NS_LTFURE1)": reason,
        "Provide supportive information on the reason for entering Long-Term Follow-Up (IG_NS_NA_DSINITLF2.TX_NS_YH_LTFUREASSP)": "",
    }


def test_the_reasons_for_long_term_follow_up_come_from_their_phases():
    forms = _forms()
    forms["DSINITLF"] = [
        # The codelist's Cohort B phase ends with a space
        _ltfu_entry(COHORT_B, "Primary Follow-Up - Cohort B ", "Disease progression"),
        _ltfu_entry(COHORT_A, "Retreatment", "Alternative treatment"),
        # A form without a phase gives no reason
        _ltfu_entry(COHORT_A, "", "Other"),
    ]

    rows = _status_rows(_report(forms))

    assert [row[2:4] for row in rows] == [
        ["N/A", "Alternative treatment"],
        ["Disease progression", "N/A"],
    ]


def test_tumor_tissue_sent_to_tcsl_on_study_is_listed_once_per_sample():
    sheet = _report()["DSMB-CART Detection_Tissue"]

    assert [cell.value for cell in sheet[1]] == [
        "Subject ID",
        "Study Day",
        "Sample Type",
        "Site of Lesion/Laterality",
        "Results",
    ]
    # Sample Type and Results are left for the coordinator (TCSL's qPCR report)
    assert _rows(sheet, 2) == [
        ["03325-01", "D+50", None, "Temporal/Left", None],
        ["03325-02", "D+51", None, None, None],
    ]


def test_the_tissue_listing_is_empty_without_the_specimen_forms():
    forms = _forms()
    for name in ("RSC", "RSC2", "MHSG"):
        del forms[name]

    sheet = _report(forms)["DSMB-CART Detection_Tissue"]

    assert _rows(sheet, 2) == []


def test_the_tissue_listing_counts_the_days_from_the_first_car_t():
    forms = _forms()
    without_date = _specimen("RSC", COHORT_A, "2026-02-20", "Tumor Tissue", "TCSL")
    without_date["Collection Date (IG_NS_NA_RSC1.DT_NS_NH_COLLDAT)"] = ""
    forms["RSC"] += [
        # Without a collection date, the visit's date is used
        without_date,
        # A sample taken on the day of the first CAR T is on study
        _specimen("RSC", COHORT_A, "2026-01-10", "Tumor Tissue", "TCSL"),
        # A subject who isn't treated yet isn't listed
        _specimen("RSC", COHORT_B_WAITING, "2026-03-05", "Tumor Tissue", "TCSL"),
    ]

    rows = _rows(_report(forms)["DSMB-CART Detection_Tissue"], 2)

    assert [row[:2] for row in rows] == [
        ["03325-01", "D+0"],
        ["03325-01", "D+41"],
        ["03325-01", "D+50"],
        ["03325-02", "D+51"],
    ]


@pytest.mark.parametrize(
    ("missing", "expected"),
    [
        ("RSC2", [["03325-01", "D+50", None, "Temporal/Left", None]]),
        (
            "MHSG",
            [
                ["03325-01", "D+50", None, None, None],
                ["03325-02", "D+51", None, None, None],
            ],
        ),
    ],
)
def test_the_tissue_listing_works_without_one_of_its_forms(missing, expected):
    forms = _forms()
    del forms[missing]

    sheet = _report(forms)["DSMB-CART Detection_Tissue"]

    assert _rows(sheet, 2) == expected


def test_a_cut_off_before_any_infusion_leaves_the_tissue_listing_empty():
    report = _report(cut_off_date=date(2026, 1, 5))

    assert _rows(report["DSMB-CART Detection_Tissue"], 2) == []
