import io

import openpyxl
import pandas as pd

from cci_automation.enrollment_log.EnrollmentLog import EnrollmentLog
from cci_automation.enrollment_log.EnrollmentLog27225 import (
    DM_DOB,
    DM_ETHNICITY,
    DM_LEGAL_SEX,
    DM_PRESCREENING_CONSENT_DATE,
    DM_RACE,
    DM_SEX_AT_BIRTH,
    DSDLA_DOSE_LEVEL,
    DSEOS_EOS_DATE,
    DSINITLF_LAST_VISIT_PFU,
    DSINITLF_LAST_VISIT_RETX,
    DSINITLF_PFU_END_DATE,
    DSINITLF_PHASE,
    DSINITLF_RETX_END_DATE,
    DSINITRT_LAST_VISIT_PFU,
    DSINITRT_LTFU_END_DATE,
    DSINITRT_PFU_END_DATE,
    DSINITRT_PHASE,
    EXCHMO_START_DATE,
    EXINF_INFUSION_DATE,
    IE_ELIGIBILITY_MONITOR_DATE,
    IE_ELIGIBILITY_PI_DATE,
    IE_MAIN_CONSENT_DATE,
    PRAPH_APHERESIS_DATE,
    PRAPH_APHERESIS_TYPE,
    EnrollmentLog27225,
)

EVENT_GROUP = "Event Group Label"
SUBJECT = "DEMO-01"


def _dm(subjects=(SUBJECT,), consent=("2026-01-10",), dob=("1980-01-11",)):
    count = len(subjects)
    return pd.DataFrame(
        {
            "Subject": list(subjects),
            DM_RACE: ["Asian"] * count,
            DM_ETHNICITY: ["Non-Hispanic"] * count,
            DM_SEX_AT_BIRTH: ["Female"] * count,
            DM_LEGAL_SEX: ["Female"] * count,
            DM_DOB: list(dob),
            DM_PRESCREENING_CONSENT_DATE: list(consent),
        }
    )


def _ie(main_consent, subject=SUBJECT):
    count = len(main_consent)
    return pd.DataFrame(
        {
            "Subject": [subject] * count,
            IE_MAIN_CONSENT_DATE: list(main_consent),
            IE_ELIGIBILITY_PI_DATE: ["2026-02-03", "2026-03-03"][:count],
            IE_ELIGIBILITY_MONITOR_DATE: ["2026-02-04", "2026-03-04"][:count],
        }
    )


def _row(log):
    assert len(log) == 1
    return log.iloc[0].to_dict()


def test_the_log_has_the_requested_columns_in_order_without_a_demographics_form():
    log = EnrollmentLog27225({})

    assert list(log.columns) == [
        "Subject ID#",
        "Assigned Dose Level",
        "Race",
        "Ethnicity",
        "Sex Assigned at Birth",
        "Legal Sex",
        "Age at Consent",
        "Pre-Screening Consent Date",
        "Main Consent Date",
        "Date Physician-Investigator Confirmed Eligibility",
        "Date of Monitoring Visit for Eligibility",
        "Apheresis Type (Fresh or Historical)",
        "Date of Apheresis Collection",
        "Date of TCR1188-ABC Cell Infusion [Day 0]",
        "Last Study Visit Completed in Primary Follow-Up",
        "Initiation of LTFU Date",
        "Initiation of Retx Date",
        "Date of Initiation of Retx LD Chemo",
        "Date of TCR1188-ABC Cell Retreatment Infusion [Day 0]",
        "Last Study Visit Completed in Retreatment",
        "Initiation of Retreatment LTFU Date",
        "End of Study Date",
    ]
    assert len(log) == 0


def test_a_subject_with_only_demographics_gets_one_row_with_the_rest_blank():
    row = _row(EnrollmentLog27225({"DM": _dm()}))

    assert row["Subject ID#"] == "DEMO-01"
    assert row["Race"] == "Asian"
    assert row["Ethnicity"] == "Non-Hispanic"
    assert row["Sex Assigned at Birth"] == "Female"
    assert row["Legal Sex"] == "Female"
    assert row["Pre-Screening Consent Date"] == "01/10/2026"
    assert row["Age at Consent"] == 45  # The 46th birthday is the next day.
    blank = [name for name, value in row.items() if pd.isna(value)]
    assert blank == [
        "Assigned Dose Level",
        "Main Consent Date",
        "Date Physician-Investigator Confirmed Eligibility",
        "Date of Monitoring Visit for Eligibility",
        "Apheresis Type (Fresh or Historical)",
        "Date of Apheresis Collection",
        "Date of TCR1188-ABC Cell Infusion [Day 0]",
        "Last Study Visit Completed in Primary Follow-Up",
        "Initiation of LTFU Date",
        "Initiation of Retx Date",
        "Date of Initiation of Retx LD Chemo",
        "Date of TCR1188-ABC Cell Retreatment Infusion [Day 0]",
        "Last Study Visit Completed in Retreatment",
        "Initiation of Retreatment LTFU Date",
        "End of Study Date",
    ]


def test_age_is_at_the_pre_screening_consent_when_there_is_one():
    data = {"DM": _dm(), "IE": _ie(["2026-01-11"])}

    row = _row(EnrollmentLog27225(data))

    assert row["Age at Consent"] == 45
    assert row["Main Consent Date"] == "01/11/2026"


def test_age_is_at_the_main_consent_without_a_pre_screening_consent():
    data = {"DM": _dm(consent=[None]), "IE": _ie(["2026-01-11"])}

    row = _row(EnrollmentLog27225(data))

    assert row["Age at Consent"] == 46
    assert pd.isna(row["Pre-Screening Consent Date"])


def test_age_is_blank_without_a_consent_or_a_date_of_birth():
    data = {
        "DM": _dm(
            subjects=["DEMO-01", "DEMO-02"],
            consent=[None, "2026-01-10"],
            dob=["1980-01-11", None],
        )
    }

    log = EnrollmentLog27225(data)

    assert log["Age at Consent"].isna().tolist() == [True, True]


def test_subjects_are_listed_in_order_with_their_dose_levels():
    data = {
        "DM": _dm(
            subjects=["DEMO-02", "DEMO-01"],
            consent=["2026-01-10", "2026-01-12"],
            dob=["1980-01-11", "1990-06-01"],
        ),
        "DSDLA": pd.DataFrame(
            {"Subject": ["DEMO-02"], DSDLA_DOSE_LEVEL: ["Dose Level 1 (DL1)"]}
        ),
    }

    log = EnrollmentLog27225(data)

    assert log["Subject ID#"].tolist() == ["DEMO-01", "DEMO-02"]
    assert pd.isna(log["Assigned Dose Level"][0])
    assert log["Assigned Dose Level"][1] == "Dose Level 1 (DL1)"


def test_repeated_forms_give_one_row_with_the_latest_record():
    data = {
        "DM": _dm(
            subjects=[SUBJECT, SUBJECT],
            consent=["2026-01-20", "2026-01-10"],
            dob=["1980-01-11", "1980-01-11"],
        ),
        "IE": _ie(["2026-02-01", "2026-03-01"]),
        "PRAPH": pd.DataFrame(
            {
                "Subject": [SUBJECT] * 3,
                PRAPH_APHERESIS_TYPE: ["Fresh", "Historical", None],
                PRAPH_APHERESIS_DATE: ["2026-03-20", "2026-03-10", None],
            }
        ),
        "DSEOS": pd.DataFrame(
            {
                "Subject": [SUBJECT] * 2,
                DSEOS_EOS_DATE: ["2026-12-01", "2026-11-01"],
            }
        ),
    }

    row = _row(EnrollmentLog27225(data))

    assert row["Pre-Screening Consent Date"] == "01/20/2026"
    assert row["Main Consent Date"] == "03/01/2026"
    assert row["Date Physician-Investigator Confirmed Eligibility"] == "03/03/2026"
    assert row["Date of Monitoring Visit for Eligibility"] == "03/04/2026"
    assert row["Apheresis Type (Fresh or Historical)"] == "Fresh"
    assert row["Date of Apheresis Collection"] == "03/20/2026"
    assert row["End of Study Date"] == "12/01/2026"


def _treated(**forms):
    return {
        "DM": _dm(),
        "EXINF": pd.DataFrame(
            {
                "Subject": [SUBJECT] * 2,
                EVENT_GROUP: ["Study Retreatment", "Study Treatment"],
                EXINF_INFUSION_DATE: ["2026-09-15", "2026-04-01"],
            }
        ),
        **forms,
    }


def _ltfu(phases, last_pfu, pfu_end, last_retx, retx_end):
    return pd.DataFrame(
        {
            "Subject": [SUBJECT] * len(phases),
            DSINITLF_PHASE: phases,
            DSINITLF_LAST_VISIT_PFU: last_pfu,
            DSINITLF_PFU_END_DATE: pfu_end,
            DSINITLF_LAST_VISIT_RETX: last_retx,
            DSINITLF_RETX_END_DATE: retx_end,
        }
    )


def _retreatment(phase, last_pfu, pfu_end, ltfu_end):
    return pd.DataFrame(
        {
            "Subject": [SUBJECT],
            DSINITRT_PHASE: [phase],
            DSINITRT_LAST_VISIT_PFU: [last_pfu],
            DSINITRT_PFU_END_DATE: [pfu_end],
            DSINITRT_LTFU_END_DATE: [ltfu_end],
        }
    )


def test_the_infusions_come_from_their_own_event_groups():
    row = _row(EnrollmentLog27225(_treated()))

    assert row["Date of TCR1188-ABC Cell Infusion [Day 0]"] == "04/01/2026"
    assert row["Date of TCR1188-ABC Cell Retreatment Infusion [Day 0]"] == "09/15/2026"


def test_retreatment_from_long_term_follow_up():
    data = _treated(
        DSINITLF=_ltfu(
            phases=["Retreatment", "Primary Follow-Up"],
            last_pfu=[None, "Month 6"],
            pfu_end=[None, "2026-07-01"],
            last_retx=["Month 3-R", None],
            retx_end=["2026-12-15", None],
        ),
        DSINITRT=_retreatment("Long-Term Follow-Up", None, None, "2026-09-01"),
    )

    row = _row(EnrollmentLog27225(data))

    assert row["Last Study Visit Completed in Primary Follow-Up"] == "Month 6"
    assert row["Initiation of LTFU Date"] == "07/01/2026"
    assert row["Initiation of Retx Date"] == "09/01/2026"
    assert row["Last Study Visit Completed in Retreatment"] == "Month 3-R"
    assert row["Initiation of Retreatment LTFU Date"] == "12/15/2026"


def test_retreatment_straight_from_primary_follow_up_has_no_ltfu_date():
    data = _treated(
        DSINITRT=_retreatment("Primary Follow-Up", "Month 3", "2026-08-01", None)
    )

    row = _row(EnrollmentLog27225(data))

    assert row["Last Study Visit Completed in Primary Follow-Up"] == "Month 3"
    assert row["Initiation of LTFU Date"] == "N/A"
    assert row["Initiation of Retx Date"] == "08/01/2026"


def _chemo(groups, starts):
    return pd.DataFrame(
        {
            "Subject": [SUBJECT] * len(groups),
            EVENT_GROUP: groups,
            EXCHMO_START_DATE: starts,
        }
    )


def test_retreatment_chemo_starts_on_its_first_day_not_the_primary_one():
    data = _treated(
        EXCHMO=_chemo(
            [
                "Lymphodepleting Chemotherapy",
                "Retreatment Lymphodepleting Chemotherapy",
                "Retreatment Lymphodepleting Chemotherapy",
            ],
            ["2026-03-27", "2026-09-11", "2026-09-10"],
        )
    )

    row = _row(EnrollmentLog27225(data))

    assert row["Date of Initiation of Retx LD Chemo"] == "09/10/2026"


def test_a_repeat_retreatment_chemo_replaces_the_first_one():
    data = _treated(
        EXCHMO=_chemo(
            [
                "Retreatment Lymphodepleting Chemotherapy",
                "Repeat Retreatment Lymphodepleting Chemotherapy",
                "Repeat Retreatment Lymphodepleting Chemotherapy",
            ],
            ["2026-09-10", "2026-10-02", "2026-10-01"],
        )
    )

    row = _row(EnrollmentLog27225(data))

    assert row["Date of Initiation of Retx LD Chemo"] == "10/01/2026"


def test_the_workbook_has_one_sheet_with_dates_and_the_text_values():
    data = _treated(
        DSINITRT=_retreatment("Primary Follow-Up", "Month 3", "2026-08-01", None),
        DSEOS=pd.DataFrame({"Subject": [SUBJECT], DSEOS_EOS_DATE: ["2026-12-01"]}),
    )

    workbook = openpyxl.load_workbook(
        io.BytesIO(EnrollmentLog(data, "27225").to_excel_bytes())
    )

    assert workbook.sheetnames == ["Enrollment Log 27225"]
    sheet = workbook.active
    cells = {sheet.cell(1, col).value: sheet.cell(2, col) for col in range(1, 23)}
    assert cells["Subject ID#"].value == "DEMO-01"
    assert cells["Age at Consent"].value == 45
    infusion = cells["Date of TCR1188-ABC Cell Infusion [Day 0]"]
    assert (infusion.value.date().isoformat(), infusion.number_format) == (
        "2026-04-01",
        "m/d/yyyy",
    )
    assert cells["Last Study Visit Completed in Primary Follow-Up"].value == "Month 3"
    assert cells["Initiation of LTFU Date"].value == "N/A"
    assert cells["End of Study Date"].value.date().isoformat() == "2026-12-01"
    fills = [sheet.cell(1, col).fill.fgColor.rgb[2:] for col in range(1, 23)]
    assert fills == (
        ["B7DEE8"] * 7
        + ["7030A0"] * 4
        + ["C4D79B"] * 4
        + ["FABF8F"]
        + ["E5D6F5"] * 5
        + ["FFFF00"]
    )
