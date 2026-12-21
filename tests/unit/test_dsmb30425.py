"""Study 30425's DSMB report (made-up data)."""

import io
import zipfile

import pandas as pd
import pytest
from openpyxl import load_workbook

import cci_automation.dsmb.DSMB as dsmb
from cci_automation.dsmb.DSMB30425 import end_of_study_reason

PTS = "Pre-Treatment Safety Visit"
SAFETY_FOLLOW_UP = "Post Study Treatment Safety Follow-up"
RETREATMENT_PTS = "Pre-Retreatment Safety Visit"

#: Treatment Arm A, DL1, infused on Day 0 (2026-12-01).
TREATED = "30425-01"
#: Treatment Arm A, DL-1, eligible and waiting for the infusion.
WAITING = "30425-02"
#: Failed screening (no treatment arm) and went off study.
SCREEN_FAILED = "30425-03"
#: Treatment Arm A, DL1, eligible but went off study without an infusion.
WITHDRAWN = "30425-04"

META = [
    "Subject",
    "Event Group Name",
    "Event Group Label",
    "Event Label",
    "Event Date",
    "Form Sequence Number",
]
#: Each form's own columns (a real export has them all, even on an empty form).
COLUMNS = {
    "DM": [
        "Date of Birth (IG_NS_NA_DM1.DT_NS_NH_BRTHDAT)",
        "Legal Sex (IG_NS_NA_DM1.CL_NS_YH_SEX_cl_NS_DMSEX1)",
        "Gender Identity (IG_NS_NA_DM1.CL_NS_NH_GENDERID_cl_NS_DMSEX2)",
        "Specify Other Gender Identity (IG_NS_NA_DM1.TX_NS_NH_GENDERIDOTH)",
        "Sex Assigned at Birth (IG_NS_NA_DM1.CL_NS_NH_BRTHSEX_cl_NS_DMSEX3)",
        "Race (IG_NS_NA_DM1.CL_NS_YH_RACE_cl_NS_DMRACE1)",
        "Specify Other or Multiple Races (IG_NS_NA_DM1.TX_NS_NH_RACEOTH)",
        "Ethnicity (IG_NS_NA_DM1.CL_NS_NH_ETHNIC_cl_NS_DMETHNIC1)",
    ],
    "DSTA": [
        "Treatment Arm Assignment (IG_NS_NA_DSTA1.CL_NS_NH_CACHASCOD_cl_NS_TXARM1)"
    ],
    "DSDLA": [
        "Dose Level Assignment (IG_NS_NA_DSDLA1.CL_NS_YH_DLADOSELV_cl_NS_DOSELV1)"
    ],
    "IE": [
        "Consent Date (IG_NS_NA_IE1.DT_NS_NH_MAINCDAT)",
        "Subject Meets All Study Eligibility (IG_NS_NA_IE3.CL_NS_YH_ELIGYN_cl_YS_YN1)",
        "Screen Failure Reason (IG_NS_NA_IE4.CL_NS_YH_IECAT_cl_NS_IEREASSF1)",
        "Select the Primary Inclusion Criterion Excluding this Subject (IG_NS_NA_IE4.CL_NS_NH_ITESTCD_cl_NS_IEINCL1)",
        "Select the Primary Exclusion Criterion Excluding this Subject (IG_NS_NA_IE4.CL_NS_NH_ETESTCD_cl_NS_IEEXCL1)",
        "Other Screen Fail Reason (IG_NS_NA_IE4.TX_NS_YH_OTHRSFREAS)",
    ],
    "EXINF": [
        "Was infusion administered? (IG_NS_NA_EXINF1.CL_NS_NH_INFADMIN_cl_YS_YN1)",
        "If no, specify reason not administered (IG_NS_NA_EXINF1.TX_NS_YH_REASNO)",
        "Infusion Date (IG_NS_NA_EXINF1.DT_NS_NH_INFDAT)",
        "CAR T Cell Dose Administered (IG_NS_NA_EXINF1.NM_NS_NH_TDOS)",
        "x 10 to the power of (IG_NS_NA_EXINF1.CL_NS_NH_TDOSXP_cl_YS_EX10POW1)",
        "Total Cell Dose Administered (IG_NS_NA_EXINF1.NM_NS_NH_TOTDOS)",
        "x 10 to the power of (IG_NS_NA_EXINF1.CL_NS_NH_TOTDOSXP_cl_YS_EX10POW1)",
        "Transduction Efficiency (%) (IG_NS_NA_EXINF1.NM_NS_NH_TRANSEFFP)",
        "eDHFR Expression (%) (IG_NS_NA_EXINF1.NM_NS_NH_EDHFREXP)",
        "%CAR+/eDHFR+ cells (%) (IG_NS_NA_EXINF1.NM_NS_NH_CAREDHFR)",
    ],
    "DSSV": [
        "Did the protocol-specified study visit occur? (IG_NS_NA_DSSV1.CL_YS_NH_SVOCCUR_cl_YS_YN1)"
    ],
    "DSSVLTFU": [
        "Did the protocol-specified study visit occur? (IG_NS_NA_DSSVLTFU1.CL_YS_NH_SVOCCUR_cl_YS_YN1)"
    ],
    "AE": ["AE or SAE (IG_NS_NA_AE2.CL_NS_YH_AESEV_cl_NS_AESAE1)"],
    "NHLRS": [
        "Study Phase (IG_NS_NA_NHLRS1.CL_YS_NH_STUDPSRS_cl_NS_STUDYPS2)",
        "Was disease assessment performed? (IG_NS_NA_NHLRS1.CL_NS_NH_NHLRSPERF_cl_NS_YNCA1)",
        "Primary Treatment Time Point (IG_NS_NA_NHLRS1.CL_NS_NH_RSTPT_cl_NS_RSTPT1)",
        "For Unscheduled Primary Treatment Time Point, Specify Day #  (IG_NS_NA_NHLRS1.TX_YS_YH_RSTUDYDAY)",
        "Retreatment Time Point (IG_NS_NA_NHLRS1.CL_NS_NH_RSTPTR_cl_NS_RSTPT2)",
        "For Unscheduled Retreatment Time Point, Specify Day # (IG_NS_NA_NHLRS1.TX_NS_YH_RSTUDYDAYR)",
        "PET-Based NHL Disease Response (IG_NS_NA_NHLRS2.CL_NS_NH_NHLPET_cl_NS_RSNHLPET1)",
        "CT-Based NHL Disease Response (IG_NS_NA_NHLRS2.CL_NS_NH_NHLCT_cl_NS_RSNHLCT1)",
    ],
    "DSINITLF": [
        "From which Phase is the Subject entering Long-Term Follow-Up? (IG_NS_NA_DSINITLF1.CL_NS_NH_PHASELTFU_cl_NS_PHASE1)",
        "End of Primary Follow-Up Date (IG_NS_NA_DSINITLF1.DT_NS_YH_INITLFPFUENDDAT)",
        "End of Retreatment Date (IG_NS_NA_DSINITLF1.DT_NS_YH_RETXENDDAT)",
        "Provide reason the Subject is entering into the Long-Term Follow-Up Phase (IG_NS_NA_DSINITLF2.CL_NS_NH_LTFUREAS_cl_NS_LTFURE1)",
    ],
    "DSINITRT": [
        "Will the Subject receive Retreatment? (IG_NS_NA_DSINITRT1.CL_NS_NH_RTYN_cl_YS_YN1)",
        "End of Primary Follow-Up Date (IG_NS_NA_DSINITRT1.DT_NS_YH_PFUENDDAT)",
    ],
    "FPTMPIMG": [
        "Tumor SUVmax Percent Change from Baseline (IG_NS_NA_FPTMPIMG5.NM_NS_YH_TMSUVMAXCPBSL)",
        "Tumor SUVmean Percent Change from Baseline (IG_NS_NA_FPTMPIMG5.NM_NS_NH_TMSUVMEANCPBSL)",
        "Tumor Volume Percent Change from Baseline (IG_NS_NA_FPTMPIMG5.NM_NS_NH_TMVOLCPBSL)",
        "Were new lesions identified? (IG_NS_NA_FPTMPIMG6.CL_NS_YH_NEWLESYN_cl_YS_YN1)",
    ],
    "EXCHMO": [
        "Study Phase (IG_NS_NA_EXCHMO1.CL_YS_NH_STUDYPS_cl_YS_STUDYPS1)",
        "Medication (IG_NS_NA_EXCHMO2.CL_NS_NH_EXCCAT_cl_NS_EXCCAT1)",
        "Specify Other Medication (IG_NS_NA_EXCHMO2.TX_NS_NH_EXSCAT)",
    ],
    "DSEOS": [
        "End of Study Date (IG_NS_NA_DSEOS1.DT_NS_YH_EOSDAT)",
        "Reason for End of Study? (IG_NS_NA_DSEOS2.CL_NS_YH_EOSCOD1_cl_NS_EOSREAS1)",
        "Provide Supportive Information (IG_NS_NA_DSEOS2.TX_NS_YH_EOSTERM)",
        "Principal Cause of Death (IG_NS_NA_DSEOS2.CL_NS_NH_PRCDTH_cl_NS_EOSCAD1)",
        "Specify Principal Cause of Death (IG_NS_NA_DSEOS2.TX_NS_NH_PRCDTHOS)",
    ],
}


def _demographics(subject, sex, birth_date, race, ethnicity, gender=None, **extra):
    return {
        "Subject": subject,
        "Event Group Name": "eg_SCR",
        "Event Date": "2026-09-14",
        "Date of Birth (IG_NS_NA_DM1.DT_NS_NH_BRTHDAT)": birth_date,
        "Legal Sex (IG_NS_NA_DM1.CL_NS_YH_SEX_cl_NS_DMSEX1)": sex,
        "Gender Identity (IG_NS_NA_DM1.CL_NS_NH_GENDERID_cl_NS_DMSEX2)": gender or sex,
        "Sex Assigned at Birth (IG_NS_NA_DM1.CL_NS_NH_BRTHSEX_cl_NS_DMSEX3)": sex
        if sex in ("Male", "Female")
        else "Not Reported",
        "Race (IG_NS_NA_DM1.CL_NS_YH_RACE_cl_NS_DMRACE1)": race,
        "Ethnicity (IG_NS_NA_DM1.CL_NS_NH_ETHNIC_cl_NS_DMETHNIC1)": ethnicity,
        **extra,
    }


def _eligibility(subject, consent_date, eligible, **extra):
    return {
        "Subject": subject,
        "Event Group Name": "eg_SCR",
        "Event Date": consent_date,
        "Consent Date (IG_NS_NA_IE1.DT_NS_NH_MAINCDAT)": consent_date,
        "Subject Meets All Study Eligibility (IG_NS_NA_IE3.CL_NS_YH_ELIGYN_cl_YS_YN1)": eligible,
        **extra,
    }


def _infusion(subject, day, administered="Yes", group="eg_PRMTX", **extra):
    return {
        "Subject": subject,
        "Event Group Name": group,
        "Event Date": day,
        "Was infusion administered? (IG_NS_NA_EXINF1.CL_NS_NH_INFADMIN_cl_YS_YN1)": administered,
        "Infusion Date (IG_NS_NA_EXINF1.DT_NS_NH_INFDAT)": day,
        **extra,
    }


def _doses(cell_dose, total_dose, scfv, edhfr, car_edhfr):
    """An infusion's doses (x10^6 cells) and percentages."""
    return {
        "CAR T Cell Dose Administered (IG_NS_NA_EXINF1.NM_NS_NH_TDOS)": cell_dose,
        "x 10 to the power of (IG_NS_NA_EXINF1.CL_NS_NH_TDOSXP_cl_YS_EX10POW1)": 6,
        "Total Cell Dose Administered (IG_NS_NA_EXINF1.NM_NS_NH_TOTDOS)": total_dose,
        "x 10 to the power of (IG_NS_NA_EXINF1.CL_NS_NH_TOTDOSXP_cl_YS_EX10POW1)": 6,
        "Transduction Efficiency (%) (IG_NS_NA_EXINF1.NM_NS_NH_TRANSEFFP)": scfv,
        "eDHFR Expression (%) (IG_NS_NA_EXINF1.NM_NS_NH_EDHFREXP)": edhfr,
        "%CAR+/eDHFR+ cells (%) (IG_NS_NA_EXINF1.NM_NS_NH_CAREDHFR)": car_edhfr,
    }


def _visit(subject, group, group_label, label, day, occurred="Yes", form="DSSV"):
    return {
        "Subject": subject,
        "Event Group Name": group,
        "Event Group Label": group_label,
        "Event Label": label,
        "Event Date": day,
        f"Did the protocol-specified study visit occur? (IG_NS_NA_{form}1.CL_YS_NH_SVOCCUR_cl_YS_YN1)": occurred,
    }


def _adverse_event(subject, seriousness):
    return {
        "Subject": subject,
        "Event Group Name": "eg_LOGS",
        "AE or SAE (IG_NS_NA_AE2.CL_NS_YH_AESEV_cl_NS_AESAE1)": seriousness,
    }


def _end_of_study(subject, day, reason, **extra):
    return {
        "Subject": subject,
        "Event Group Name": "eg_DISP",
        "Event Date": day,
        "End of Study Date (IG_NS_NA_DSEOS1.DT_NS_YH_EOSDAT)": day,
        "Reason for End of Study? (IG_NS_NA_DSEOS2.CL_NS_YH_EOSCOD1_cl_NS_EOSREAS1)": reason,
        **extra,
    }


def _forms():
    """A made-up 30425 export: form name to its rows."""
    return {
        "DM": [
            _demographics(TREATED, "Male", "1970-06-15", "Caucasian", "Non-Hispanic"),
            _demographics(WAITING, "Female", "1980-01-01", "Asian", "Hispanic"),
            _demographics(
                SCREEN_FAILED,
                "X (Nonbinary)",
                "1996-03-01",
                "Other",
                "Unknown",
                gender="(X) Nonbinary",
                **{
                    "Specify Other or Multiple Races (IG_NS_NA_DM1.TX_NS_NH_RACEOTH)": "Middle Eastern"
                },
            ),
            _demographics(
                WITHDRAWN,
                "Male",
                "1960-12-31",
                "Caucasian",
                "Non-Hispanic",
                gender="Other",
                **{
                    "Specify Other Gender Identity (IG_NS_NA_DM1.TX_NS_NH_GENDERIDOTH)": "Genderfluid"
                },
            ),
        ],
        "DSTA": [
            {
                "Subject": subject,
                "Event Group Name": "eg_SCR",
                "Event Date": "2026-09-14",
                "Treatment Arm Assignment (IG_NS_NA_DSTA1.CL_NS_NH_CACHASCOD_cl_NS_TXARM1)": "Treatment Arm A",
            }
            for subject in (TREATED, WAITING, WITHDRAWN)
        ],
        "DSDLA": [
            {
                "Subject": subject,
                "Event Group Name": "eg_DISP",
                "Dose Level Assignment (IG_NS_NA_DSDLA1.CL_NS_YH_DLADOSELV_cl_NS_DOSELV1)": level,
            }
            for subject, level in (
                (TREATED, "Dose Level 1 (DL1)"),
                (WAITING, "Dose Level -1 (DL-1)"),
                (SCREEN_FAILED, "Not Assigned"),
                (WITHDRAWN, "Dose Level 1 (DL1)"),
            )
        ],
        "IE": [
            _eligibility(TREATED, "2026-09-14", "Yes"),
            _eligibility(WAITING, "2026-10-01", "Yes"),
            _eligibility(
                SCREEN_FAILED,
                "2026-10-05",
                "No",
                **{
                    "Screen Failure Reason (IG_NS_NA_IE4.CL_NS_YH_IECAT_cl_NS_IEREASSF1)": "Exclusion Criteria",
                    "Select the Primary Exclusion Criterion Excluding this Subject (IG_NS_NA_IE4.CL_NS_NH_ETESTCD_cl_NS_IEEXCL1)": "Exclusion #4",
                },
            ),
            _eligibility(WITHDRAWN, "2026-09-20", "Yes"),
        ],
        "EXINF": [
            _infusion(TREATED, "2026-12-01", **_doses(7.5, 9.0, 25.5, 30.0, 12.5)),
            _infusion(
                WITHDRAWN,
                "2026-11-20",
                administered="No",
                **{
                    "If no, specify reason not administered (IG_NS_NA_EXINF1.TX_NS_YH_REASNO)": "Product failed release"
                },
            ),
        ],
        "DSEOS": [
            _end_of_study(SCREEN_FAILED, "2026-10-20", "Screen failure"),
            _end_of_study(WITHDRAWN, "2026-11-25", "Subject withdrew consent"),
        ],
        "DSSV": [
            _visit(TREATED, "eg_PTS", PTS, PTS, "2026-11-23"),
            _visit(TREATED, "eg_PRMTX", "Study Treatment", "Day 0", "2026-12-01"),
            _visit(TREATED, "eg_PRMTXFUP", "Day 7", SAFETY_FOLLOW_UP, "2026-12-08"),
            _visit(
                TREATED, "eg_PRMTXFUP", "Day 14", SAFETY_FOLLOW_UP, "2026-12-15", "No"
            ),
            _visit(WAITING, "eg_PTS", PTS, PTS, "2026-11-30"),
        ],
        "AE": [
            _adverse_event(TREATED, "AE"),
            _adverse_event(TREATED, "SAE"),
            _adverse_event(WITHDRAWN, "AE"),
        ],
    }


def _export(forms) -> io.BytesIO:
    """A Corelisting ZIP of *forms*, each with all its columns."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, columns in COLUMNS.items():
            rows = forms.get(name, [])
            for row in rows:
                unknown = set(row) - set(META) - set(columns)
                assert not unknown, f"{name} has no columns {unknown}"
            form = pd.DataFrame(rows, columns=META + columns)
            form["Form Status"] = "Submitted"
            form["Form ILB Status"] = False
            archive.writestr(
                f"30425_huCART19-IL18-eDHFR_{name}.csv", form.to_csv(index=False)
            )
    buffer.seek(0)
    buffer.name = "Core_Listings_30425_huCART19-IL18-eDHFR_2026_12_07.zip"
    return buffer


def _report(forms=None):
    output = dsmb.run(_export(_forms() if forms is None else forms), study="30425")
    return load_workbook(io.BytesIO(output.data))


def _rows(sheet, first_row):
    return [
        list(row)
        for row in sheet.iter_rows(min_row=first_row, values_only=True)
        if any(cell is not None for cell in row)
    ]


def test_30425_has_a_dsmb_report():
    assert "30425" in dsmb.SUPPORTED_STUDIES
    assert dsmb.default_file_name("30425") == "30425 DSMB Report"


def test_the_enrollment_listing_follows_the_mock_up():
    sheet = _report()["DSMB-Enrollment Listing"]

    assert [cell.value for cell in sheet[1]] == [
        "Subject",
        "Treatment Arm",
        "Dose Level Assignment",
        "Legal Sex",
        "Sex Assigned at Birth",
        "Gender Identity",
        "Age at Consent",
        "Race",
        "Ethnicity",
        "Subject meets all study eligibility? (Y/N)",
        "Reason for Screen Failure",
        "Infused (Y/N)",
        "Reason Subject Not Infused",
    ]
    assert _rows(sheet, 2) == [
        [TREATED, "Treatment Arm A", "Dose Level 1 (DL1)", "Male", "Male", "Male"]
        + [56, "Caucasian", "Non-Hispanic", "Yes", None, "Yes", None],
        [WAITING, "Treatment Arm A", "Dose Level -1 (DL-1)", "Female", "Female"]
        + ["Female", 46, "Asian", "Hispanic", "Yes", None, "Pending", None],
        [SCREEN_FAILED, None, "Not Assigned", "X (Nonbinary)", "Not Reported"]
        + ["(X) Nonbinary", 30, "Middle Eastern", "Unknown", "No"]
        + ["Exclusion Criteria Exclusion #4", "No", None],
        [WITHDRAWN, "Treatment Arm A", "Dose Level 1 (DL1)", "Male", "Male"]
        + ["Genderfluid", 65, "Caucasian", "Non-Hispanic", "Yes", None, "No"]
        + ["Product failed release"],
    ]


def _listing(forms):
    """The Enrollment Listing's rows by subject."""
    sheet = _report(forms)["DSMB-Enrollment Listing"]
    return {row[0]: row for row in _rows(sheet, 2)}


@pytest.mark.parametrize("reason", [None, ""])
def test_a_subject_off_study_without_an_infusion_reason_gets_the_end_of_study_one(
    reason,
):
    forms = _forms()
    if reason is None:  # No infusion form at all
        forms["EXINF"] = [row for row in forms["EXINF"] if row["Subject"] != WITHDRAWN]
    else:
        forms["EXINF"][1] = _infusion(
            WITHDRAWN,
            "2026-11-20",
            administered="No",
            **{
                "If no, specify reason not administered (IG_NS_NA_EXINF1.TX_NS_YH_REASNO)": reason
            },
        )

    assert _listing(forms)[WITHDRAWN][11:] == ["No", "Subject withdrew consent"]


def test_off_study_without_eligibility_is_a_screen_failure():
    forms = _forms()
    # Withdrew during screening: no eligibility answer, only an End of Study
    forms["IE"][1] = _eligibility(WAITING, "2026-10-01", None)
    forms["DSEOS"].append(
        _end_of_study(
            WAITING,
            "2026-10-10",
            "Subject withdrew consent",
            **{
                "Provide Supportive Information (IG_NS_NA_DSEOS2.TX_NS_YH_EOSTERM)": "Moved away"
            },
        )
    )

    assert _listing(forms)[WAITING][9:] == ["No", "Moved away", "No", None]


def test_an_infused_subject_off_study_is_never_a_screen_failure():
    forms = _forms()
    forms["IE"][0] = _eligibility(TREATED, "2026-09-14", None)
    forms["DSEOS"].append(_end_of_study(TREATED, "2027-01-15", "Death"))

    report = _report(forms)

    assert _rows(report["DSMB-Enrollment Listing"], 2)[0][9:12] == [None, None, "Yes"]
    assert report["DSMB-Demo Stats Table"]["C2"].value == "Screen Failed\nN=1"


def test_a_report_builds_before_any_eligibility_is_answered():
    forms = _forms()
    forms["IE"] = [
        _eligibility(row["Subject"], row["Event Date"], None) for row in forms["IE"]
    ]
    forms["DSEOS"] = []

    listing = _listing(forms)

    assert [listing[subject][9:12] for subject in (WAITING, SCREEN_FAILED)] == [
        [None, None, "Pending"],
        [None, None, "Pending"],
    ]


def test_a_re_screened_subject_is_back_on_study():
    forms = _forms()
    # Failed screening (End of Study 2026-10-20), then re-consented and was eligible
    forms["IE"].append(
        {
            **_eligibility(SCREEN_FAILED, "2026-11-01", "Yes"),
            "Event Group Name": "eg_SCR2",
        }
    )

    assert _listing(forms)[SCREEN_FAILED][9:] == ["Yes", None, "Pending", None]


def test_the_repeat_end_of_study_form_wins_over_an_undated_first_one():
    forms = _forms()
    forms["EXINF"] = [row for row in forms["EXINF"] if row["Subject"] != WITHDRAWN]
    # Common Forms carry no Event Date in a real export
    forms["DSEOS"][1]["Event Date"] = None
    forms["DSEOS"].append(
        {
            **_end_of_study(
                WITHDRAWN,
                "2026-12-02",
                "Death",
                **{
                    "Principal Cause of Death (IG_NS_NA_DSEOS2.CL_NS_NH_PRCDTH_cl_NS_EOSCAD1)": "Disease Progression"
                },
            ),
            "Event Group Name": "eg_EOS2",
        }
    )

    assert _listing(forms)[WITHDRAWN][12] == "Death (Disease Progression)"


def test_a_retreatment_infusion_alone_doesnt_make_a_subject_infused():
    forms = _forms()
    forms["EXINF"].append(_infusion(WAITING, "2026-12-05", group="eg_PRMTXR"))

    assert _listing(forms)[WAITING][11] == "Pending"


@pytest.mark.parametrize(
    ("category", "details", "shown"),
    [
        (
            "Inclusion Criteria",
            {
                "Select the Primary Inclusion Criterion Excluding this Subject (IG_NS_NA_IE4.CL_NS_NH_ITESTCD_cl_NS_IEINCL1)": "Inclusion #2"
            },
            "Inclusion Criteria Inclusion #2",
        ),
        (
            "Other",
            {"Other Screen Fail Reason (IG_NS_NA_IE4.TX_NS_YH_OTHRSFREAS)": "No donor"},
            "No donor",
        ),
        ("Exclusion Criteria", {}, "Exclusion Criteria"),
    ],
)
def test_the_screen_failure_reason_adds_what_was_specified(category, details, shown):
    forms = _forms()
    forms["IE"][2] = _eligibility(
        SCREEN_FAILED,
        "2026-10-05",
        "No",
        **{
            "Screen Failure Reason (IG_NS_NA_IE4.CL_NS_YH_IECAT_cl_NS_IEREASSF1)": category,
            **details,
        },
    )

    assert _listing(forms)[SCREEN_FAILED][10] == shown


def test_a_subjects_latest_dose_level_assignment_counts():
    forms = _forms()
    # Re-assigned from DL1 to DL-1; the export lists the later form first
    forms["DSDLA"][1] = {**forms["DSDLA"][1], "Form Sequence Number": 2}
    forms["DSDLA"].append(
        {
            **forms["DSDLA"][1],
            "Form Sequence Number": 1,
            "Dose Level Assignment (IG_NS_NA_DSDLA1.CL_NS_YH_DLADOSELV_cl_NS_DOSELV1)": "Dose Level 1 (DL1)",
        }
    )

    assert _listing(forms)[WAITING][2] == "Dose Level -1 (DL-1)"


def test_the_demo_stats_table_counts_all_consented_subjects_then_arm_a():
    sheet = _report()["DSMB-Demo Stats Table"]

    assert sheet["B1"].value == "Overall Study Enrollment"
    assert sheet["F1"].value == "Treatment Arm A Enrollment"
    assert [sheet.cell(2, column).value for column in range(1, 10)] == [
        "Status",
        "Total Consented\nN=4",
        "Screen Failed\nN=1",
        "Eligible\nN=3",
        "Infused\nN=1",
        "Total Consented\nN=3",
        "Screen Failed\nN=0",
        "Eligible\nN=3",
        "Infused\nN=1",
    ]
    assert [sheet.cell(row, 1).value for row in (3, 4, 5, 6, 7, 8, 12, 22)] == [
        "Legal Sex",
        "Male",
        "Female",
        "Nonbinary (X)",
        "Not Reported",
        "Age at Consent",
        "Race",
        "Ethnicity",
    ]
    assert [sheet.cell(4, column).value for column in range(2, 10)] == [
        "2 (50.0%)",
        "0 (0.0%)",
        "2 (66.7%)",
        "1 (100.0%)",
        "2 (66.7%)",
        "0 (0.0%)",
        "2 (66.7%)",
        "1 (100.0%)",
    ]
    assert [sheet.cell(6, column).value for column in range(2, 6)] == [
        "1 (25.0%)",
        "1 (100.0%)",
        "0 (0.0%)",
        "0 (0.0%)",
    ]
    # Race "Other" counts as Other, whatever was specified
    assert sheet.cell(20, 1).value == "Other"
    assert sheet.cell(20, 3).value == "1 (100.0%)"
    # Age at Consent for the one infused subject
    assert [sheet.cell(row, 5).value for row in (9, 10, 11)] == [
        "56.00 (0.00)",
        56,
        "56.00 - 56.00",
    ]


def test_an_export_without_demographics_has_no_report():
    with pytest.raises(dsmb.WorkflowInputError, match="no submitted Demographics"):
        _report({name: [] for name in COLUMNS})


@pytest.mark.parametrize(
    ("reason", "cause", "other_cause", "shown"),
    [
        ("Subject withdrew consent", "", "", "Subject withdrew consent"),
        ("Death", "Disease Progression", "", "Death (Disease Progression)"),
        ("Death", "Other", "Sepsis", "Death (Sepsis)"),
        ("Death", "", "", "Death"),
        (None, None, None, ""),
    ],
)
def test_the_end_of_study_reason_adds_a_deaths_cause(reason, cause, other_cause, shown):
    row = {
        "End of Study Reason": reason,
        "Cause of Death": cause,
        "Other Cause of Death": other_cause,
    }
    assert end_of_study_reason(row) == shown


#: Treatment Arm A, DL-1, infused under its target dose (2026-12-03).
LOW_DOSE = "30425-05"


def _infused_forms():
    """_forms() plus a second Day 0 infusion and a retreatment for TREATED."""
    forms = _forms()
    forms["DM"].append(
        _demographics(LOW_DOSE, "Female", "1975-05-05", "Caucasian", "Non-Hispanic")
    )
    forms["DSTA"].append({**forms["DSTA"][0], "Subject": LOW_DOSE})
    forms["DSDLA"].append({**forms["DSDLA"][1], "Subject": LOW_DOSE})
    forms["IE"].append(_eligibility(LOW_DOSE, "2026-09-25", "Yes"))
    forms["EXINF"] += [
        _infusion(LOW_DOSE, "2026-12-03", **_doses(2.5, 4.0, 1.5, 20.0, 8.0)),
        _infusion(
            TREATED,
            "2027-06-01",
            group="eg_PRMTXR",
            **_doses(5.0, 6.0, 40.0, 35.0, 15.0),
        ),
    ]
    forms["EXCHMO"] = [
        {
            "Subject": TREATED,
            "Event Group Name": "eg_CHEMOR",
            "Event Date": "2027-05-28",
            "Medication (IG_NS_NA_EXCHMO2.CL_NS_NH_EXCCAT_cl_NS_EXCCAT1)": medication,
        }
        for medication in ("Fludarabine", "Cyclophosphamide", "Fludarabine")
    ] + [
        # Not part of the retreatment
        {
            "Subject": TREATED,
            "Event Group Name": "eg_UNSCE",
            "Event Date": "2026-11-20",
            "Study Phase (IG_NS_NA_EXCHMO1.CL_YS_NH_STUDYPS_cl_YS_STUDYPS1)": "Primary Treatment",
            "Medication (IG_NS_NA_EXCHMO2.CL_NS_NH_EXCCAT_cl_NS_EXCCAT1)": "Bendamustine",
        }
    ]
    return forms


def test_the_infusion_listing_has_day_0_and_below_it_day_0_r():
    sheet = _report(_infused_forms())["DSMB-Infusion Listing"]

    assert [sheet.cell(1, column).value for column in (1, 2, 3, 4, 5, 10)] == [
        "Subject ID",
        "Day 0 Infusion Date",
        "Treatment Arm",
        "Dose Level Assignment",
        "Cells Infused",
        "Transduction Efficiency",
    ]
    assert [sheet.cell(2, column).value for column in range(5, 13)] == [
        "Target Cell Dose",
        "Total huCART19-IL18-eDHFR CAR T Cell Dose Administered",
        "Total Cell Dose Administered",
        "Met Target Dose (Y/N)",
        "Dose Level Received",
        "Transduction Efficiency (%scFv Flow)",
        "eDHFR Expression (%)",
        "%CAR+eDHFR+ Cells (%)",
    ]
    # Two Day 0 rows: WITHDRAWN's infusion wasn't given
    assert sheet["A5"].value is None
    assert _rows(sheet, 3)[:2] == [
        [TREATED, "12/01/2026", "Treatment Arm A", "Dose Level 1 (DL1)", "7x10^6"]
        + ["7.5x10^6", "9x10^6", "Yes", None, "25.5%", "30%", "12.5%"],
        [LOW_DOSE, "12/03/2026", "Treatment Arm A", "Dose Level -1 (DL-1)"]
        + ["3x10^6", "2.5x10^6", "4x10^6", "No", None, "1.5%", "20%", "8%"],
    ]
    # Day 0-R two rows below the last Day 0 row
    assert [sheet.cell(7, column).value for column in (1, 2, 3, 4, 6)] == [
        "Subject ID",
        "Day 0-R Infusion Date",
        "Lymphodepleting Chemotherapy Regimen",
        "Cells Infused",
        "Transduction Efficiency",
    ]
    assert [sheet.cell(8, column).value for column in range(4, 9)] == [
        "Total huCART19-IL18-eDHFR Cell Dose",
        "Total Cell Dose Administered",
        "%scFv Flow",
        "eDHFR Expression (%)",
        "%CAR+eDHFR+ Cells (%)",
    ]
    assert [row[:8] for row in _rows(sheet, 9)] == [
        [TREATED, "06/01/2027", "Cyclophosphamide + Fludarabine", "5x10^6"]
        + ["6x10^6", "40%", "35%", "15%"]
    ]


def test_the_new_infusion_statistics_cover_arm_a_day_0_infusions():
    sheet = _report(_infused_forms())["DSMB-New Infusion Statistics"]

    assert [sheet.cell(1, column).value for column in (2, 5, 7)] == [
        "Cells Infused",
        "Transduction Efficiency",
        "CAR+/eDHFR+ Cells",
    ]
    assert [sheet.cell(2, column).value for column in range(2, 9)] == [
        "Total Cells",
        "huCART19-IL18-eDHFR Cells",
        "Met Target Dose",
        "%scFv Flow",
        "Met Target %scFv",
        "%CAR+/eDHFR+ Cells",
        "Met Target %",
    ]
    assert sheet["A3"].value == "Treatment Arm A (N=2)"
    assert [
        [sheet.cell(row, column).value for column in range(1, 9)] for row in (4, 5, 6)
    ] == [
        ["Mean SD", "6.5x10^6 (3.54x10^6)", "5x10^6 (3.54x10^6)", "1 (50.00%)"]
        + ["13.50% (16.97%)", "1 (50.00%)", "10.25% (3.18%)", "1 (50.00%)"],
        ["Median", "6.5x10^6", "5x10^6", None, "13.50%", None, "10.25%", None],
        ["Range", "4x10^6 - 9x10^6", "2.5x10^6 - 7.5x10^6", None]
        + ["1.50% - 25.50%", None, "8.00% - 12.50%", None],
    ]
    assert {"D4:D6", "F4:F6", "H4:H6"} <= {str(r) for r in sheet.merged_cells.ranges}


def test_before_any_infusion_the_infusion_sheets_show_n_0():
    forms = _forms()
    forms["EXINF"] = []

    report = _report(forms)

    statistics = report["DSMB-New Infusion Statistics"]
    assert statistics["A3"].value == "Treatment Arm A (N=0)"
    assert [
        [statistics.cell(row, column).value for column in range(2, 9)]
        for row in (4, 5, 6)
    ] == [
        [None, None, "0 (0.00%)", None, "0 (0.00%)", None, "0 (0.00%)"],
        [None] * 7,
        [None] * 7,
    ]
    listing = report["DSMB-Infusion Listing"]
    assert [row[:8] for row in _rows(listing, 3)] == [
        ["Subject ID", "Day 0-R Infusion Date", "Lymphodepleting Chemotherapy Regimen"]
        + ["Cells Infused", None, "Transduction Efficiency", None, None],
        [None, None, None, "Total huCART19-IL18-eDHFR Cell Dose"]
        + ["Total Cell Dose Administered", "%scFv Flow", "eDHFR Expression (%)"]
        + ["%CAR+eDHFR+ Cells (%)"],
    ]
    assert listing["A6"].value == "Subject ID"


def test_a_dose_level_without_a_target_leaves_met_target_blank():
    forms = _forms()
    forms["DSDLA"][0] = {
        **forms["DSDLA"][0],
        "Dose Level Assignment (IG_NS_NA_DSDLA1.CL_NS_YH_DLADOSELV_cl_NS_DOSELV1)": "Not Assigned",
    }

    report = _report(forms)

    assert _rows(report["DSMB-Infusion Listing"], 3)[0][3:8] == [
        "Not Assigned",
        None,
        "7.5x10^6",
        "9x10^6",
        None,
    ]
    assert report["DSMB-New Infusion Statistics"]["D4"].value == "0 (0.00%)"


def test_one_infusion_gives_statistics_without_a_spread():
    sheet = _report()["DSMB-New Infusion Statistics"]

    assert sheet["A3"].value == "Treatment Arm A (N=1)"
    assert [sheet.cell(4, column).value for column in range(2, 9)] == [
        "9x10^6 (0)",
        "7.5x10^6 (0)",
        "1 (100.00%)",
        "25.50% (0.00%)",
        "1 (100.00%)",
        "12.50% (0.00%)",
        "1 (100.00%)",
    ]


def test_a_dose_or_percentage_at_its_target_meets_it():
    forms = _forms()
    forms["EXINF"][0] = _infusion(
        TREATED, "2026-12-01", **_doses(7.0, 9.0, 2.0, 30.0, 10.0)
    )

    report = _report(forms)

    assert _rows(report["DSMB-Infusion Listing"], 3)[0][7] == "Yes"
    statistics = report["DSMB-New Infusion Statistics"]
    assert [statistics[cell].value for cell in ("D4", "F4", "H4")] == [
        "1 (100.00%)"
    ] * 3


def test_unreadable_doses_and_percentages_are_left_blank():
    forms = _forms()
    forms["EXINF"][0] = _infusion(
        TREATED,
        "2026-12-01",
        **{
            **_doses("7,5", 9.0, None, "n/a", 12.5),
            "x 10 to the power of (IG_NS_NA_EXINF1.CL_NS_NH_TOTDOSXP_cl_YS_EX10POW1)": None,
        },
    )

    report = _report(forms)

    assert _rows(report["DSMB-Infusion Listing"], 3)[0][4:12] == [
        "7x10^6",
        None,
        None,
        None,
        None,
        None,
        None,
        "12.5%",
    ]
    statistics = report["DSMB-New Infusion Statistics"]
    assert [statistics.cell(4, column).value for column in range(2, 9)] == [
        None,
        None,
        "0 (0.00%)",
        None,
        "0 (0.00%)",
        "12.50% (0.00%)",
        "1 (100.00%)",
    ]


def test_a_subjects_first_day_0_infusion_counts():
    forms = _forms()
    forms["EXINF"].insert(
        0, _infusion(TREATED, "2026-12-15", **_doses(1.0, 2.0, 50.0, 50.0, 50.0))
    )

    assert _rows(_report(forms)["DSMB-Infusion Listing"], 3)[0][:3] == [
        TREATED,
        "12/01/2026",
        "Treatment Arm A",
    ]


def test_an_infusion_without_a_demographics_form_is_left_out():
    forms = _forms()
    forms["EXINF"].append(_infusion("30425-77", "2026-12-02"))

    listing = _report(forms)["DSMB-Infusion Listing"]

    assert [row[0] for row in _rows(listing, 3)][:2] == [TREATED, "Subject ID"]


def test_the_retreatment_regimen_takes_every_retreatment_chemotherapy():
    forms = _infused_forms()
    forms["EXCHMO"] = [
        {
            "Subject": TREATED,
            "Event Group Name": "eg_CHEMO2R",
            "Event Date": "2027-05-28",
            "Medication (IG_NS_NA_EXCHMO2.CL_NS_NH_EXCCAT_cl_NS_EXCCAT1)": "Fludarabine",
        },
        # Marked as retreatment, in an unscheduled visit
        {
            "Subject": TREATED,
            "Event Group Name": "eg_UNSCE",
            "Event Date": "2027-05-29",
            "Study Phase (IG_NS_NA_EXCHMO1.CL_YS_NH_STUDYPS_cl_YS_STUDYPS1)": "Retreatment",
            "Medication (IG_NS_NA_EXCHMO2.CL_NS_NH_EXCCAT_cl_NS_EXCCAT1)": "Other",
            "Specify Other Medication (IG_NS_NA_EXCHMO2.TX_NS_NH_EXSCAT)": "bendamustine",
        },
    ]

    listing = _report(forms)["DSMB-Infusion Listing"]

    assert _rows(listing, 9)[0][2] == "bendamustine + Fludarabine"


def _status_rows(forms=None):
    return _rows(_report(forms)["Current Status_Treated Subjects"], 2)


def test_the_current_status_lists_every_eligible_subject():
    sheet = _report()["Current Status_Treated Subjects"]

    assert [cell.value for cell in sheet[1]] == [
        "Subject ID",
        "Study Status",
        "Last Study Visit Performed/Date",
        "End of Study Reason",
        "Off-Study Date",
        "Adverse Events\n(Y/N)",
        "Serious Adverse Events\n(Y/N)",
    ]
    assert _rows(sheet, 2) == [
        [TREATED, "On Study/Primary Follow-up", "Day 7 (12/08/2026)", "N/A", "N/A"]
        + ["Yes", "Yes"],
        [WAITING, "On Study/Pre-Treatment", f"{PTS} (11/30/2026)", "N/A", "N/A"]
        + ["No", "No"],
        [WITHDRAWN, "Off Study", "N/A", "Subject withdrew consent", "11/25/2026"]
        + ["Yes", "No"],
    ]


@pytest.mark.parametrize(
    ("form", "group", "group_label", "label", "status", "visit"),
    [
        (
            "DSSV",
            "eg_PRMTXFUP2",
            "Month 3",
            "Primary Follow-up ",
            "On Study/Primary Follow-up",
            "Month 3",
        ),
        (
            "DSSVLTFU",
            "eg_LTFUP1",
            "LTFU Months 3-12",
            "LTFU Month 6",
            "On Study/LTFU",
            "LTFU Month 6",
        ),
        (
            "DSSVLTFU",
            "eg_LTFUEV1",
            "LTFU Month 30 (Ongoing Persistence)",
            "LTFU Months 30-60 (Ongoing Persistence)",
            "On Study/LTFU",
            "LTFU Month 30 (Ongoing Persistence)",
        ),
        (
            "DSSV",
            "eg_PRMTXFUP2R",
            "Month 2-R",
            "Primary Retreatment Follow-up",
            "On Study/Retreatment",
            "Month 2-R",
        ),
        (
            "DSSVLTFU",
            "eg_LTFUP1R",
            "Retx LTFU Months 3R-12R",
            "Retx LTFU Month 3-R",
            "On Study/Retreatment LTFU",
            "Retx LTFU Month 3-R",
        ),
    ],
)
def test_the_last_visit_sets_the_study_status(
    form, group, group_label, label, status, visit
):
    forms = _forms()
    forms.setdefault(form, []).append(
        _visit(TREATED, group, group_label, label, "2027-03-01", form=form)
    )

    assert _status_rows(forms)[0][1:3] == [status, f"{visit} (03/01/2027)"]


def test_visits_on_the_same_day_follow_the_schedule():
    forms = _forms()
    # A Day 0 listed before its Pre-Treatment Safety Visit, both on 12/01, and an
    # LTFU visit on the day of a Pre-Retreatment Safety Visit
    forms["DSSV"] = [
        _visit(TREATED, "eg_PRMTX", "Study Treatment", "Day 0", "2026-12-01"),
        _visit(TREATED, "eg_PTS", PTS, PTS, "2026-12-01"),
        _visit(WAITING, "eg_PTSR", RETREATMENT_PTS, RETREATMENT_PTS, "2027-05-01"),
    ]
    forms["DSSVLTFU"] = [
        _visit(
            WAITING,
            "eg_LTFUP1",
            "LTFU Months 3-12",
            "LTFU Month 6",
            "2027-05-01",
            form="DSSVLTFU",
        )
    ]

    assert [row[1:3] for row in _status_rows(forms)[:2]] == [
        ["On Study/Primary Follow-up", "Day 0 (12/01/2026)"],
        ["On Study/Retreatment", f"{RETREATMENT_PTS} (05/01/2027)"],
    ]


def test_a_subject_without_a_visit_is_pre_treatment():
    forms = _forms()
    forms["DSSV"] = [row for row in forms["DSSV"] if row["Subject"] != WAITING]

    assert _status_rows(forms)[1][:3] == [WAITING, "On Study/Pre-Treatment", "N/A"]


def test_an_undated_visit_comes_before_the_dated_ones():
    forms = _forms()
    forms["DSSV"].append(
        _visit(TREATED, "eg_PRMTXFUP", "Day 10", SAFETY_FOLLOW_UP, None)
    )
    # WAITING's only visit has no date: its name alone
    forms["DSSV"] = [row for row in forms["DSSV"] if row["Subject"] != WAITING]
    forms["DSSV"].append(_visit(WAITING, "eg_PTS", PTS, PTS, None))

    rows = _status_rows(forms)

    assert [rows[0][2], rows[1][2]] == ["Day 7 (12/08/2026)", PTS]


def test_a_re_screened_subject_is_on_study():
    forms = _forms()
    # Failed screening (End of Study 2026-10-20), then re-consented and was eligible
    forms["IE"].append(
        {
            **_eligibility(SCREEN_FAILED, "2026-11-01", "Yes"),
            "Event Group Name": "eg_SCR2",
        }
    )

    status = {row[0]: row for row in _status_rows(forms)}

    assert status[SCREEN_FAILED][1:5] == ["On Study/Pre-Treatment", "N/A", "N/A", "N/A"]


def test_without_an_eligible_subject_the_status_sheet_has_only_its_headers():
    forms = _forms()
    forms["IE"] = [
        {
            **row,
            "Subject Meets All Study Eligibility (IG_NS_NA_IE3.CL_NS_YH_ELIGYN_cl_YS_YN1)": "No",
        }
        for row in forms["IE"]
    ]
    forms["EXINF"] = []

    sheet = _report(forms)["Current Status_Treated Subjects"]

    assert sheet["A1"].value == "Subject ID"
    assert _rows(sheet, 2) == []


def test_an_infused_subject_without_a_visit_since_is_in_primary_follow_up():
    forms = _forms()
    forms["DSSV"] = [row for row in forms["DSSV"] if row["Event Date"] < "2026-12-01"]

    assert _status_rows(forms)[0][1:3] == [
        "On Study/Primary Follow-up",
        f"{PTS} (11/23/2026)",
    ]


def test_a_death_gives_its_cause_as_the_end_of_study_reason():
    forms = _forms()
    forms["DSEOS"].append(
        _end_of_study(
            TREATED,
            "2027-02-01",
            "Death",
            **{
                "Principal Cause of Death (IG_NS_NA_DSEOS2.CL_NS_NH_PRCDTH_cl_NS_EOSCAD1)": "Disease Progression"
            },
        )
    )

    assert _status_rows(forms)[0][1:5] == [
        "Off Study",
        "Day 7 (12/08/2026)",
        "Death (Disease Progression)",
        "02/01/2027",
    ]


CMR = "Complete Metabolic Response (CMR)"
PMR = "Partial Metabolic Response (PMR)"
NMR = "No Metabolic Response (NMR)"
IR = "Indeterminate Response (IR)"
PMD = "Progressive Metabolic Disease (PMD)"
CR = "Complete Radiologic Response (CR)"
PR = "Partial Response (PR)"
SD = "Stable Disease (SD)"
PD = "Progressive Disease (PD)"


def _assessment(subject, day, time_point, pet, ct, retreatment=False, day_number=None):
    """An NHLRS form: a disease assessment with its PET- and CT-based responses."""
    if retreatment:
        phase = "Retreatment"
        point = "Retreatment Time Point (IG_NS_NA_NHLRS1.CL_NS_NH_RSTPTR_cl_NS_RSTPT2)"
        number = "For Unscheduled Retreatment Time Point, Specify Day # (IG_NS_NA_NHLRS1.TX_NS_YH_RSTUDYDAYR)"
    else:
        phase = "Primary Treatment"
        point = (
            "Primary Treatment Time Point (IG_NS_NA_NHLRS1.CL_NS_NH_RSTPT_cl_NS_RSTPT1)"
        )
        number = "For Unscheduled Primary Treatment Time Point, Specify Day #  (IG_NS_NA_NHLRS1.TX_YS_YH_RSTUDYDAY)"
    return {
        "Subject": subject,
        "Event Group Name": "eg_UNSRS",
        "Event Date": day,
        "Study Phase (IG_NS_NA_NHLRS1.CL_YS_NH_STUDPSRS_cl_NS_STUDYPS2)": phase,
        point: time_point,
        number: day_number,
        "PET-Based NHL Disease Response (IG_NS_NA_NHLRS2.CL_NS_NH_NHLPET_cl_NS_RSNHLPET1)": pet,
        "CT-Based NHL Disease Response (IG_NS_NA_NHLRS2.CL_NS_NH_NHLCT_cl_NS_RSNHLCT1)": ct,
    }


def _ltfu_after_progression(subject, phase, end_date):
    end = (
        "End of Primary Follow-Up Date (IG_NS_NA_DSINITLF1.DT_NS_YH_INITLFPFUENDDAT)"
        if phase == "Primary Follow-Up"
        else "End of Retreatment Date (IG_NS_NA_DSINITLF1.DT_NS_YH_RETXENDDAT)"
    )
    return {
        "Subject": subject,
        "Event Group Name": "eg_DISP",
        "From which Phase is the Subject entering Long-Term Follow-Up? (IG_NS_NA_DSINITLF1.CL_NS_NH_PHASELTFU_cl_NS_PHASE1)": phase,
        end: end_date,
        "Provide reason the Subject is entering into the Long-Term Follow-Up Phase (IG_NS_NA_DSINITLF2.CL_NS_NH_LTFUREAS_cl_NS_LTFURE1)": "Disease progression",
    }


def _response_forms():
    """_infused_forms() with assessments: TREATED (also retreated) and LOW_DOSE."""
    forms = _infused_forms()
    forms["NHLRS"] = [
        # The baseline isn't listed
        _assessment(TREATED, "2026-11-23", PTS, PMD, PD),
        _assessment(TREATED, "2026-12-29", "Day 28", PMR, PR),
        _assessment(TREATED, "2027-02-01", "Month 2", CMR, "Not Assessed"),
        _assessment(TREATED, "2027-03-01", "Month 3", PMR, SD),
        _assessment(TREATED, "2027-04-01", "Unscheduled", None, PD, day_number=120),
        _assessment(LOW_DOSE, "2026-12-31", "Day 28", NMR, SD),
        _assessment(TREATED, "2027-05-20", RETREATMENT_PTS, PMD, PD, retreatment=True),
        _assessment(TREATED, "2027-06-29", "Day 28-R", CMR, CR, retreatment=True),
    ]
    # LOW_DOSE progressed into LTFU before Month 3
    forms["DSINITLF"] = [
        _ltfu_after_progression(LOW_DOSE, "Primary Follow-Up", "2027-02-10")
    ]
    forms["DSINITRT"] = [
        {
            "Subject": TREATED,
            "Event Group Name": "eg_DISP",
            "Will the Subject receive Retreatment? (IG_NS_NA_DSINITRT1.CL_NS_NH_RTYN_cl_YS_YN1)": "Yes",
            "End of Primary Follow-Up Date (IG_NS_NA_DSINITRT1.DT_NS_YH_PFUENDDAT)": "2027-04-15",
        }
    ]
    forms["DSSV"].append(
        _visit(
            TREATED,
            "eg_PRMTXFUPR",
            "Day 28-R",
            "Post Study Retreatment Safety Follow-up",
            "2027-06-29",
        )
    )
    return forms


def test_the_response_listing_has_each_assessed_subjects_responses():
    sheet = _report(_response_forms())["Response Listing"]

    assert [sheet.cell(row, 1).value for row in (1, 2)] == [
        "Treatment Arm A - Primary Follow-up",
        "Subject ID",
    ]
    assert [sheet.cell(2, column).value for column in (2, 6, 10, 12, 13)] == [
        "Current Response",
        "Best Response",
        "Overall Response/Month 3",
        "Retreatment\n(Y/N)",
        "Study Status",
    ]
    assert [sheet.cell(3, column).value for column in range(2, 12)] == [
        "PET-Based Response",
        "Study Timepoint",
        "CT-Based Response",
        "Study Timepoint",
        "Best PET-Based Response",
        "Study Timepoint",
        "Best CT-Based Response",
        "Study Timepoint",
        "PET-Based ORR",
        "CT-Based ORR",
    ]
    rows = [row[:13] for row in _rows(sheet, 4)]
    assert rows == [
        [TREATED, PMR, "Month 3", PD, "Day 120", CMR, "Month 2", PR, "Day 28"]
        + [PMR, SD, "Yes", "On Study/Retreatment"],
        # Progressed into LTFU before Month 3: its ORR is the Day 28 response
        [LOW_DOSE, NMR, "Day 28", SD, "Day 28", NMR, "Day 28", SD, "Day 28"]
        + [NMR, SD, "No", "On Study/Primary Follow-up"],
    ]


def test_the_retreatment_response_listing_starts_at_column_p():
    sheet = _report(_response_forms())["Response Listing"]

    assert sheet["P1"].value == "Treatment Arm A - Retreatment Follow-up"
    assert [sheet.cell(2, column).value for column in (16, 17, 21, 25, 27)] == [
        "Subject ID",
        "Current Response",
        "Best Response",
        "Overall Response/Month 3-R",
        "Study Status",
    ]
    assert [sheet.cell(3, column).value for column in (21, 23)] == [
        "PET-Based Response",
        "CT-Based Response",
    ]
    assert [row[15:27] for row in _rows(sheet, 4)][:1] == [
        [TREATED, CMR, "Day 28-R", CR, "Day 28-R", CMR, "Day 28-R", CR]
        + ["Day 28-R", "Not Reported", "Not Reported", "On Study/Retreatment"]
    ]


def test_the_response_stats_count_best_and_month_3_responses():
    sheet = _report(_response_forms())["DSMB-Response Stats"]

    assert [sheet.cell(row, 1).value for row in (1, 2, 3, 4, 10)] == [
        "Treatment Arm A Subject Response (N=2)",
        "PET-Based Response",
        "Best Overall Response (BOR)",
        CMR,
        "Overall Response Rate (ORR) at Month 3",
    ]
    assert [sheet.cell(row, 3).value for row in range(4, 10)] == [
        CR,
        PR,
        SD,
        IR,
        PD,
        "Not Reported",
    ]
    # BOR, PET then CT
    assert [sheet.cell(row, 2).value for row in range(4, 10)] == [
        "1 (50.0%)",
        "0 (0.0%)",
        "1 (50.0%)",
        "0 (0.0%)",
        "0 (0.0%)",
        "0 (0.0%)",
    ]
    assert [sheet.cell(row, 4).value for row in range(4, 10)] == [
        "0 (0.0%)",
        "1 (50.0%)",
        "1 (50.0%)",
        "0 (0.0%)",
        "0 (0.0%)",
        "0 (0.0%)",
    ]
    # ORR at Month 3
    assert [sheet.cell(row, 2).value for row in range(11, 14)] == [
        "0 (0.0%)",
        "1 (50.0%)",
        "1 (50.0%)",
    ]
    assert sheet["D13"].value == "2 (100.0%)"
    # Retreatment
    assert sheet["A19"].value == "Treatment Arm A Retreatment Subject Response (N=1)"
    assert sheet["A28"].value == "Overall Response Rate (ORR) at Month 3-R"
    assert [sheet[cell].value for cell in ("B22", "D22", "B34", "D34")] == [
        "1 (100.0%)"
    ] * 4


def test_without_assessments_the_response_sheets_show_n_0():
    report = _report()

    stats = report["DSMB-Response Stats"]
    assert [stats[cell].value for cell in ("A1", "B4", "D16", "A19", "B34")] == [
        "Treatment Arm A Subject Response (N=0)",
        "0 (0.0%)",
        "0 (0.0%)",
        "Treatment Arm A Retreatment Subject Response (N=0)",
        "0 (0.0%)",
    ]
    assert _rows(report["Response Listing"], 4) == []


def test_indeterminate_ranks_between_no_response_and_progression():
    forms = _response_forms()
    forms["NHLRS"] = [
        _assessment(TREATED, "2026-12-29", "Day 28", PMD, PD),
        _assessment(TREATED, "2027-02-01", "Month 2", IR, IR),
        _assessment(LOW_DOSE, "2026-12-31", "Day 28", IR, IR),
        _assessment(LOW_DOSE, "2027-01-31", "Month 2", NMR, SD),
    ]

    rows = _rows(_report(forms)["Response Listing"], 4)

    assert [row[5:9] for row in rows] == [
        [IR, "Month 2", IR, "Month 2"],
        [NMR, "Month 2", SD, "Month 2"],
    ]


def test_an_unscheduled_assessment_without_a_day_is_unscheduled():
    forms = _response_forms()
    forms["NHLRS"] = [_assessment(TREATED, "2027-04-01", "Unscheduled", CMR, CR)]

    assert _rows(_report(forms)["Response Listing"], 4)[0][1:3] == [
        CMR,
        "Unscheduled",
    ]


def test_retreatment_before_month_3_takes_the_last_response_as_the_orr():
    forms = _response_forms()
    # Retreated straight from primary follow-up on 2027-02-15, before Month 3
    forms["NHLRS"] = [
        row for row in forms["NHLRS"] if row["Event Date"] != "2027-03-01"
    ]
    forms["DSINITRT"][0][
        "End of Primary Follow-Up Date (IG_NS_NA_DSINITRT1.DT_NS_YH_PFUENDDAT)"
    ] = "2027-02-15"

    # The Month 2 assessment (CMR, CT not assessed)
    assert _rows(_report(forms)["Response Listing"], 4)[0][9:11] == [
        CMR,
        "Not Reported",
    ]


def test_progression_out_of_retreatment_takes_the_last_response_as_the_orr():
    forms = _response_forms()
    forms["DSINITLF"].append(
        _ltfu_after_progression(TREATED, "Retreatment", "2027-07-10")
    )

    assert _rows(_report(forms)["Response Listing"], 4)[0][24:26] == [CMR, CR]


def _response_rows(forms):
    return [row[:13] for row in _rows(_report(forms)["Response Listing"], 4)]


def test_only_assessments_after_the_phases_infusion_are_listed():
    forms = _response_forms()
    forms["NHLRS"] += [
        # Never infused
        _assessment(WAITING, "2027-01-05", "Day 28", CMR, CR),
        # Before TREATED's Day 0 infusion (2026-12-01)
        _assessment(TREATED, "2026-11-28", "Unscheduled", CMR, CR, day_number=0),
    ]
    # TREATED's only retreatment assessment wasn't performed
    forms["NHLRS"] = [
        row
        for row in forms["NHLRS"]
        if row["Study Phase (IG_NS_NA_NHLRS1.CL_YS_NH_STUDPSRS_cl_NS_STUDYPS2)"]
        != "Retreatment"
    ] + [
        {
            **_assessment(TREATED, "2027-06-29", "Day 28-R", None, None, True),
            "Was disease assessment performed? (IG_NS_NA_NHLRS1.CL_NS_NH_NHLRSPERF_cl_NS_YNCA1)": "No",
        }
    ]

    report = _report(forms)

    listing = [row[:9] for row in _rows(report["Response Listing"], 4)]
    assert [row[0] for row in listing] == [TREATED, LOW_DOSE]
    assert listing[0][5:9] == [CMR, "Month 2", PR, "Day 28"]
    assert report["DSMB-Response Stats"]["A19"].value.endswith("(N=0)")


def test_a_repeated_month_3_without_a_response_keeps_the_orr():
    forms = _response_forms()
    forms["NHLRS"].append(_assessment(TREATED, "2027-03-05", "Month 3", None, None))

    assert _response_rows(forms)[0][9:11] == [PMR, SD]


def test_an_unscheduled_assessment_on_a_scheduled_day_counts_as_later():
    forms = _response_forms()
    forms["NHLRS"].insert(
        0, _assessment(TREATED, "2027-03-01", "Unscheduled", CMR, None, day_number=90)
    )

    assert _response_rows(forms)[0][1:3] == [CMR, "Day 90"]


@pytest.mark.parametrize(
    ("day", "shown"),
    [(35.5, "Unscheduled"), (-4, "Unscheduled"), (1234567, "Day 1234567")],
)
def test_only_a_whole_number_of_days_names_an_unscheduled_assessment(day, shown):
    forms = _response_forms()
    forms["NHLRS"] = [
        _assessment(TREATED, "2027-04-01", "Unscheduled", CMR, CR, day_number=day)
    ]

    assert _response_rows(forms)[0][1:3] == [CMR, shown]


def test_an_undated_assessment_doesnt_become_the_current_one():
    forms = _response_forms()
    forms["NHLRS"].append(_assessment(TREATED, None, "Month 4", NMR, None))

    assert _response_rows(forms)[0][1:3] == [PMR, "Month 3"]


def test_the_earlier_end_of_the_primary_phase_counts_for_the_orr():
    forms = _response_forms()
    # LOW_DOSE was set for retreatment on 12/20, before its Day 28 assessment
    forms["DSINITRT"].append(
        {
            **forms["DSINITRT"][0],
            "Subject": LOW_DOSE,
            "End of Primary Follow-Up Date (IG_NS_NA_DSINITRT1.DT_NS_YH_PFUENDDAT)": "2026-12-20",
        }
    )

    assert _response_rows(forms)[1][9:12] == ["Not Reported", "Not Reported", "Yes"]


def test_an_end_of_the_phase_without_a_date_carries_nothing_forward():
    forms = _response_forms()
    forms["DSINITLF"][0][
        "End of Primary Follow-Up Date (IG_NS_NA_DSINITLF1.DT_NS_YH_INITLFPFUENDDAT)"
    ] = None

    assert _response_rows(forms)[1][9:11] == ["Not Reported", "Not Reported"]


def test_a_subject_never_assessed_has_no_best_response_time_point():
    forms = _response_forms()
    forms["NHLRS"] = [
        _assessment(LOW_DOSE, "2026-12-31", "Day 28", "Not Assessed", None)
    ]

    assert _response_rows(forms) == [
        [LOW_DOSE, None, None, None, None, "Not Reported", None, "Not Reported"]
        + [None, "Not Reported", "Not Reported", "No", "On Study/Primary Follow-up"]
    ]


def test_an_infused_subject_is_on_the_status_sheet_whatever_the_ie_form_says():
    forms = _forms()
    forms["IE"][0] = _eligibility(TREATED, "2026-09-14", None)

    assert _status_rows(forms)[0][:2] == [TREATED, "On Study/Primary Follow-up"]


def _scan(
    subject, group, group_label, label, day, changes=(None, None, None), new=None
):
    """An FPTMPIMG row: a scan's tumor changes from baseline and new lesions."""
    suv_max, suv_mean, volume = changes
    return {
        "Subject": subject,
        "Event Group Name": group,
        "Event Group Label": group_label,
        "Event Label": label,
        "Event Date": day,
        "Tumor SUVmax Percent Change from Baseline (IG_NS_NA_FPTMPIMG5.NM_NS_YH_TMSUVMAXCPBSL)": suv_max,
        "Tumor SUVmean Percent Change from Baseline (IG_NS_NA_FPTMPIMG5.NM_NS_NH_TMSUVMEANCPBSL)": suv_mean,
        "Tumor Volume Percent Change from Baseline (IG_NS_NA_FPTMPIMG5.NM_NS_NH_TMVOLCPBSL)": volume,
        "Were new lesions identified? (IG_NS_NA_FPTMPIMG6.CL_NS_YH_NEWLESYN_cl_YS_YN1)": new,
    }


def _fptmp_forms():
    """_infused_forms() with FP-TMP scans for TREATED and LOW_DOSE."""
    forms = _infused_forms()
    follow_up = ("eg_PRMTXFUP", SAFETY_FOLLOW_UP)
    forms["FPTMPIMG"] = [
        # The baseline (PET0) and an unscheduled scan aren't shown
        _scan(TREATED, "eg_PTS", PTS, PTS, "2026-11-23", (0, 0, 0), "No"),
        _scan(
            TREATED,
            follow_up[0],
            "Day 10",
            follow_up[1],
            "2026-12-11",
            (-35.5, -30, -20.25),
            "No",
        ),
        # A second index lesion's row: the scan's values are on the first
        _scan(TREATED, follow_up[0], "Day 10", follow_up[1], "2026-12-11"),
        _scan(
            TREATED,
            follow_up[0],
            "Day 21",
            follow_up[1],
            "2026-12-22",
            (-50, -45, -40),
            "No",
        ),
        _scan(
            TREATED,
            "eg_PRMTXFUP2",
            "Month 3",
            "Primary Follow-up ",
            "2027-03-01",
            (-80, -75, -70),
            "Yes",
        ),
        _scan(
            TREATED,
            "eg_UNSRS",
            "Unscheduled Disease Assessments",
            "Unscheduled Disease Assessments",
            "2027-03-15",
            (-99, -99, -99),
            "Yes",
        ),
        _scan(
            TREATED,
            "eg_PRMTXFUPR",
            "Day 7-R",
            "Post Study Retreatment Safety Follow-up",
            "2027-06-08",
            (-10, -5, 0),
            "No",
        ),
        # Two PET1 visits: the earlier one counts
        _scan(
            LOW_DOSE,
            follow_up[0],
            "Day 14",
            follow_up[1],
            "2026-12-17",
            (12.5, 10, 5),
            "No",
        ),
        _scan(
            LOW_DOSE,
            follow_up[0],
            "Day 7",
            follow_up[1],
            "2026-12-10",
            (1, 2, 3),
            "Yes",
        ),
    ]
    return forms


MEASURES = [
    "Tumor SUV Max % Change from Baseline",
    "Tumor SUV Mean % Change from Baseline",
    "Tumor Volume % Change from Baseline",
    "New Lesions (Y/N)",
]


def test_the_fp_tmp_sheet_places_each_scan_by_its_visit():
    sheet = _report(_fptmp_forms())["FP-TMP"]

    assert {str(cells) for cells in sheet.merged_cells.ranges} == {
        "A1:M1",
        "A2:A3",
        "B2:E2",
        "F2:I2",
        "J2:M2",
        "P1:X1",
        "P2:P3",
        "Q2:T2",
        "U2:X2",
    }
    assert [sheet[cell].value for cell in ("A1", "A2", "B2", "F2", "J2")] == [
        "Treatment Arm A - Primary Follow-up",
        "Subject ID",
        "[18F]FP-TMP PET/CT PET1 (Between Days 7-14)",
        "[18F]FP-TMP Uptake PET/CT PET2 (Day 21 (\N{PLUS-MINUS SIGN}3d))",
        "[18F]FP-TMP Uptake PET/CT PET3 (Month 3 (\N{PLUS-MINUS SIGN}7d))",
    ]
    assert [sheet.cell(3, column).value for column in range(2, 14)] == MEASURES * 3
    assert [row[:13] for row in _rows(sheet, 4)] == [
        [TREATED, "-35.5%", "-30%", "-20.25%", "No", "-50%", "-45%", "-40%", "No"]
        + ["-80%", "-75%", "-70%", "Yes"],
        [LOW_DOSE, "1%", "2%", "3%", "Yes"] + [None] * 8,
    ]


def test_the_fp_tmp_headers_wrap_in_narrow_columns():
    sheet = _report(_fptmp_forms())["FP-TMP"]

    assert [sheet[cell].alignment.wrap_text for cell in ("B2", "B3", "Q2", "X3")] == [
        True
    ] * 4
    widths = [int(sheet.column_dimensions[column].width) for column in "ABCEPQX"]
    assert widths == [14, 15, 16, 13, 14, 15, 13]
    assert [sheet.row_dimensions[row].height for row in (2, 3)] == [30, 45]


def test_the_response_stats_start_at_the_top_in_the_mock_ups_widths():
    sheet = _report()["DSMB-Response Stats"]

    assert {str(cells) for cells in sheet.merged_cells.ranges} == {
        "A1:D1",
        "A2:B2",
        "C2:D2",
        "A3:D3",
        "A10:D10",
        "A19:D19",
        "A20:B20",
        "C20:D20",
        "A21:D21",
        "A28:D28",
    }
    assert [int(sheet.column_dimensions[column].width) for column in "ABCD"] == [
        34,
        21,
        34,
        21,
    ]


def test_the_fp_tmp_sheet_has_the_retreatment_scans_from_column_p():
    sheet = _report(_fptmp_forms())["FP-TMP"]

    assert [sheet[cell].value for cell in ("P1", "P2", "Q2", "U2")] == [
        "Treatment Arm A - Retreatment Follow-up",
        "Subject ID",
        "[18F]FP-TMP PET/CT PET1R (Between Days 7-R to 14-R)",
        "[18F]FP-TMP PET/CT PET2R (Day 21-R (\N{PLUS-MINUS SIGN}3d))",
    ]
    assert [sheet.cell(3, column).value for column in range(17, 25)] == MEASURES * 2
    assert [row[15:24] for row in _rows(sheet, 4)][:1] == [
        [TREATED, "-10%", "-5%", "0%", "No", None, None, None, None]
    ]


def test_an_infused_subject_without_scans_has_a_blank_fp_tmp_row():
    sheet = _report()["FP-TMP"]

    assert _rows(sheet, 4) == [[TREATED] + [None] * 23]


def _fptmp_rows(forms):
    return [row[:13] for row in _rows(_report(forms)["FP-TMP"], 4)]


def test_a_scan_form_without_values_doesnt_count():
    forms = _fptmp_forms()
    # LOW_DOSE's Day 7 scan wasn't performed; WAITING was never infused
    forms["FPTMPIMG"][-1] = _scan(
        LOW_DOSE, "eg_PRMTXFUP", "Day 7", SAFETY_FOLLOW_UP, "2026-12-10"
    )
    forms["FPTMPIMG"].append(
        _scan(
            WAITING, "eg_PRMTXFUP", "Day 7", SAFETY_FOLLOW_UP, "2026-12-10", (1, 1, 1)
        )
    )

    rows = _fptmp_rows(forms)

    assert [row[0] for row in rows] == [TREATED, LOW_DOSE]
    assert rows[1][1:5] == ["12.5%", "10%", "5%", "No"]


def test_two_forms_for_one_scan_dont_mix():
    forms = _fptmp_forms()
    day_21 = ("eg_PRMTXFUP", "Day 21", SAFETY_FOLLOW_UP, "2026-12-22")
    forms["FPTMPIMG"] = [
        row for row in forms["FPTMPIMG"] if row["Event Group Label"] != "Day 21"
    ] + [
        {**_scan(TREATED, *day_21, (-88, -77, -66), "Yes"), "Form Sequence Number": 2},
        # The first form, only partly filled in, counts
        {**_scan(TREATED, *day_21, (-50, None, None)), "Form Sequence Number": 1},
    ]

    assert _fptmp_rows(forms)[0][5:9] == ["-50%", None, None, None]


def test_of_two_undated_forms_for_one_scan_the_first_counts():
    forms = _fptmp_forms()
    month_3 = ("eg_PRMTXFUP2", "Month 3", "Primary Follow-up ", None)
    forms["FPTMPIMG"] = [
        row for row in forms["FPTMPIMG"] if row["Event Group Label"] != "Month 3"
    ] + [
        {**_scan(TREATED, *month_3, (-1, -1, -1), "No"), "Form Sequence Number": 2},
        {**_scan(TREATED, *month_3, (-80, -75, -70), "Yes"), "Form Sequence Number": 1},
    ]

    assert _fptmp_rows(forms)[0][9:13] == ["-80%", "-75%", "-70%", "Yes"]


def test_a_scans_values_repeated_on_each_lesion_row_are_shown_once():
    forms = _fptmp_forms()
    # As a real export has them: the scan's values on every index lesion's row
    lesion_rows = [
        row for row in forms["FPTMPIMG"] if row["Event Group Label"] == "Day 21"
    ]
    forms["FPTMPIMG"] += lesion_rows * 2

    assert _fptmp_rows(forms)[0][5:9] == ["-50%", "-45%", "-40%", "No"]


def test_unreadable_changes_from_baseline_are_left_blank():
    forms = _fptmp_forms()
    forms["FPTMPIMG"] = [
        _scan(
            TREATED,
            "eg_PRMTXFUP",
            "Day 10",
            SAFETY_FOLLOW_UP,
            "2026-12-11",
            ("n/a", "12,5", "1e3"),
            "No",
        )
    ]

    assert _fptmp_rows(forms)[0][1:5] == [None, None, "1000%", "No"]
