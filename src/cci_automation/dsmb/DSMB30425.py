"""Study 30425's DSMB report (huCART19-IL18-eDHFR, Treatment Arm A).

Laid out after the study team's mock-up, "261201-30425 DSMB Report Automation
FINAL", and modelled on study 12423's report, whose forms 30425 shares.
"""

from typing import NamedTuple

import numpy as np
import pandas as pd
from dateutil.relativedelta import relativedelta

from cci_automation.dsmb.DSMB_util import (
    convert_float_2_sci_notation,
    get_stats_df,
    get_stats_perc_df,
    get_stats_percentage2,
)
from cci_automation.util import get_data_from_dict
from clinical_reporting.export import get_named_excel_formats

SUBJECT = "Subject"
EVENT_GROUP_NAME = "Event Group Name"
EVENT_GROUP_LABEL = "Event Group Label"
EVENT_LABEL = "Event Label"
EVENT_DATE = "Event Date"
FORM_SEQUENCE = "Form Sequence Number"

# DM (Demographics)
DM_LEGAL_SEX = "Legal Sex (IG_NS_NA_DM1.CL_NS_YH_SEX_cl_NS_DMSEX1)"
DM_BIRTH_SEX = "Sex Assigned at Birth (IG_NS_NA_DM1.CL_NS_NH_BRTHSEX_cl_NS_DMSEX3)"
DM_GENDER = "Gender Identity (IG_NS_NA_DM1.CL_NS_NH_GENDERID_cl_NS_DMSEX2)"
DM_GENDER_OTHER = "Specify Other Gender Identity (IG_NS_NA_DM1.TX_NS_NH_GENDERIDOTH)"
DM_DOB = "Date of Birth (IG_NS_NA_DM1.DT_NS_NH_BRTHDAT)"
DM_RACE = "Race (IG_NS_NA_DM1.CL_NS_YH_RACE_cl_NS_DMRACE1)"
DM_RACE_OTHER = "Specify Other or Multiple Races (IG_NS_NA_DM1.TX_NS_NH_RACEOTH)"
DM_ETHNICITY = "Ethnicity (IG_NS_NA_DM1.CL_NS_NH_ETHNIC_cl_NS_DMETHNIC1)"

# DSTA (Treatment Arm Assignment) and DSDLA (Dose Level Assignment)
DSTA_ARM = "Treatment Arm Assignment (IG_NS_NA_DSTA1.CL_NS_NH_CACHASCOD_cl_NS_TXARM1)"
DSDLA_DOSE_LEVEL = (
    "Dose Level Assignment (IG_NS_NA_DSDLA1.CL_NS_YH_DLADOSELV_cl_NS_DOSELV1)"
)

# IE (Eligibility)
IE_CONSENT_DATE = "Consent Date (IG_NS_NA_IE1.DT_NS_NH_MAINCDAT)"
IE_ELIGIBLE = (
    "Subject Meets All Study Eligibility (IG_NS_NA_IE3.CL_NS_YH_ELIGYN_cl_YS_YN1)"
)
IE_SF_REASON = "Screen Failure Reason (IG_NS_NA_IE4.CL_NS_YH_IECAT_cl_NS_IEREASSF1)"
IE_SF_INCLUSION = "Select the Primary Inclusion Criterion Excluding this Subject (IG_NS_NA_IE4.CL_NS_NH_ITESTCD_cl_NS_IEINCL1)"
IE_SF_EXCLUSION = "Select the Primary Exclusion Criterion Excluding this Subject (IG_NS_NA_IE4.CL_NS_NH_ETESTCD_cl_NS_IEEXCL1)"
IE_SF_OTHER = "Other Screen Fail Reason (IG_NS_NA_IE4.TX_NS_YH_OTHRSFREAS)"

# EXINF (huCART19-IL18-eDHFR Infusion)
EXINF_ADMINISTERED = (
    "Was infusion administered? (IG_NS_NA_EXINF1.CL_NS_NH_INFADMIN_cl_YS_YN1)"
)
EXINF_REASON_NOT_GIVEN = (
    "If no, specify reason not administered (IG_NS_NA_EXINF1.TX_NS_YH_REASNO)"
)
EXINF_DATE = "Infusion Date (IG_NS_NA_EXINF1.DT_NS_NH_INFDAT)"
EXINF_CART_DOSE = "CAR T Cell Dose Administered (IG_NS_NA_EXINF1.NM_NS_NH_TDOS)"
EXINF_CART_POWER = (
    "x 10 to the power of (IG_NS_NA_EXINF1.CL_NS_NH_TDOSXP_cl_YS_EX10POW1)"
)
EXINF_TOTAL_DOSE = "Total Cell Dose Administered (IG_NS_NA_EXINF1.NM_NS_NH_TOTDOS)"
EXINF_TOTAL_POWER = (
    "x 10 to the power of (IG_NS_NA_EXINF1.CL_NS_NH_TOTDOSXP_cl_YS_EX10POW1)"
)
#: The infusion's percentages, under the names the report gives them.
EXINF_PERCENTAGES = {
    "%scFv Flow": "Transduction Efficiency (%) (IG_NS_NA_EXINF1.NM_NS_NH_TRANSEFFP)",
    "eDHFR Expression": "eDHFR Expression (%) (IG_NS_NA_EXINF1.NM_NS_NH_EDHFREXP)",
    "%CAR+eDHFR+ Cells": "%CAR+/eDHFR+ cells (%) (IG_NS_NA_EXINF1.NM_NS_NH_CAREDHFR)",
}

# EXCHMO (Lymphodepleting Chemotherapy)
EXCHMO_PHASE = "Study Phase (IG_NS_NA_EXCHMO1.CL_YS_NH_STUDYPS_cl_YS_STUDYPS1)"
EXCHMO_MEDICATION = "Medication (IG_NS_NA_EXCHMO2.CL_NS_NH_EXCCAT_cl_NS_EXCCAT1)"
EXCHMO_MEDICATION_OTHER = "Specify Other Medication (IG_NS_NA_EXCHMO2.TX_NS_NH_EXSCAT)"

# DSEOS (End of Study)
DSEOS_DATE = "End of Study Date (IG_NS_NA_DSEOS1.DT_NS_YH_EOSDAT)"
DSEOS_REASON = (
    "Reason for End of Study? (IG_NS_NA_DSEOS2.CL_NS_YH_EOSCOD1_cl_NS_EOSREAS1)"
)
DSEOS_SUPPORT = "Provide Supportive Information (IG_NS_NA_DSEOS2.TX_NS_YH_EOSTERM)"
DSEOS_DEATH_CAUSE = (
    "Principal Cause of Death (IG_NS_NA_DSEOS2.CL_NS_NH_PRCDTH_cl_NS_EOSCAD1)"
)
DSEOS_DEATH_CAUSE_OTHER = (
    "Specify Principal Cause of Death (IG_NS_NA_DSEOS2.TX_NS_NH_PRCDTHOS)"
)

# DSSV and DSSVLTFU (Study Visits, and Long-Term Follow-Up visits)
DSSV_OCCURRED = "Did the protocol-specified study visit occur? (IG_NS_NA_DSSV1.CL_YS_NH_SVOCCUR_cl_YS_YN1)"
DSSVLTFU_OCCURRED = "Did the protocol-specified study visit occur? (IG_NS_NA_DSSVLTFU1.CL_YS_NH_SVOCCUR_cl_YS_YN1)"

# AE (Adverse Events)
AE_SERIOUS = "AE or SAE (IG_NS_NA_AE2.CL_NS_YH_AESEV_cl_NS_AESAE1)"

# NHLRS (NHL Disease Response)
NHLRS_PHASE = "Study Phase (IG_NS_NA_NHLRS1.CL_YS_NH_STUDPSRS_cl_NS_STUDYPS2)"
NHLRS_PERFORMED = (
    "Was disease assessment performed? (IG_NS_NA_NHLRS1.CL_NS_NH_NHLRSPERF_cl_NS_YNCA1)"
)
NHLRS_PRIMARY_TIME_POINT = (
    "Primary Treatment Time Point (IG_NS_NA_NHLRS1.CL_NS_NH_RSTPT_cl_NS_RSTPT1)"
)
NHLRS_PRIMARY_DAY = "For Unscheduled Primary Treatment Time Point, Specify Day #  (IG_NS_NA_NHLRS1.TX_YS_YH_RSTUDYDAY)"
NHLRS_RETREATMENT_TIME_POINT = (
    "Retreatment Time Point (IG_NS_NA_NHLRS1.CL_NS_NH_RSTPTR_cl_NS_RSTPT2)"
)
NHLRS_RETREATMENT_DAY = "For Unscheduled Retreatment Time Point, Specify Day # (IG_NS_NA_NHLRS1.TX_NS_YH_RSTUDYDAYR)"
NHLRS_PET = (
    "PET-Based NHL Disease Response (IG_NS_NA_NHLRS2.CL_NS_NH_NHLPET_cl_NS_RSNHLPET1)"
)
NHLRS_CT = (
    "CT-Based NHL Disease Response (IG_NS_NA_NHLRS2.CL_NS_NH_NHLCT_cl_NS_RSNHLCT1)"
)

# FPTMPIMG (FP-TMP PET/CT Imaging)
FPTMP_SUV_MAX_CHANGE = "Tumor SUVmax Percent Change from Baseline (IG_NS_NA_FPTMPIMG5.NM_NS_YH_TMSUVMAXCPBSL)"
FPTMP_SUV_MEAN_CHANGE = "Tumor SUVmean Percent Change from Baseline (IG_NS_NA_FPTMPIMG5.NM_NS_NH_TMSUVMEANCPBSL)"
FPTMP_VOLUME_CHANGE = (
    "Tumor Volume Percent Change from Baseline (IG_NS_NA_FPTMPIMG5.NM_NS_NH_TMVOLCPBSL)"
)
FPTMP_NEW_LESIONS = (
    "Were new lesions identified? (IG_NS_NA_FPTMPIMG6.CL_NS_YH_NEWLESYN_cl_YS_YN1)"
)
#: The tumor's changes from baseline (numbers, in %).
FPTMP_CHANGES = [FPTMP_SUV_MAX_CHANGE, FPTMP_SUV_MEAN_CHANGE, FPTMP_VOLUME_CHANGE]

# DSINITLF (Initiation of Long-Term Follow-Up)
DSINITLF_PHASE = "From which Phase is the Subject entering Long-Term Follow-Up? (IG_NS_NA_DSINITLF1.CL_NS_NH_PHASELTFU_cl_NS_PHASE1)"
DSINITLF_PRIMARY_END = (
    "End of Primary Follow-Up Date (IG_NS_NA_DSINITLF1.DT_NS_YH_INITLFPFUENDDAT)"
)
DSINITLF_RETREATMENT_END = (
    "End of Retreatment Date (IG_NS_NA_DSINITLF1.DT_NS_YH_RETXENDDAT)"
)
DSINITLF_REASON = "Provide reason the Subject is entering into the Long-Term Follow-Up Phase (IG_NS_NA_DSINITLF2.CL_NS_NH_LTFUREAS_cl_NS_LTFURE1)"

# DSINITRT (Initiation of Retreatment)
DSINITRT_WILL_RECEIVE = (
    "Will the Subject receive Retreatment? (IG_NS_NA_DSINITRT1.CL_NS_NH_RTYN_cl_YS_YN1)"
)
DSINITRT_PRIMARY_END = (
    "End of Primary Follow-Up Date (IG_NS_NA_DSINITRT1.DT_NS_YH_PFUENDDAT)"
)

#: The End of Study columns the report uses, and what it calls them.
END_OF_STUDY_COLUMNS = {
    DSEOS_DATE: "End of Study Date",
    DSEOS_REASON: "End of Study Reason",
    DSEOS_SUPPORT: "Supportive Information",
    DSEOS_DEATH_CAUSE: "Cause of Death",
    DSEOS_DEATH_CAUSE_OTHER: "Other Cause of Death",
}

#: The event group of the primary infusion (Day 0).
PRIMARY_INFUSION_GROUP = "eg_PRMTX"
#: The event group of the retreatment infusion (Day 0-R).
RETREATMENT_INFUSION_GROUP = "eg_PRMTXR"
#: The event groups of the retreatment lymphodepleting chemotherapy.
RETREATMENT_CHEMO_GROUPS = ("eg_CHEMOR", "eg_CHEMO2R")
#: The study's only treatment arm.
TREATMENT_ARM_A = "Treatment Arm A"

#: The study phase of each event group with a study visit form (DSSV or
#: DSSVLTFU), for the Study Status ("On Study/<phase>"). In the schedule's
#: order, which orders visits on the same day.
PHASE_OF_GROUP = {
    **dict.fromkeys(
        ["eg_SCR", "eg_SCR2", "eg_APH", "eg_APH2", "eg_PTS", "eg_PTS2"],
        "Pre-Treatment",
    ),
    **dict.fromkeys(["eg_PRMTX", "eg_PRMTXFUP", "eg_PRMTXFUP2"], "Primary Follow-up"),
    **dict.fromkeys(
        ["eg_LTFUP1", "eg_LTFUP2", "eg_LTFUEV1", "eg_LTFUEV2", "eg_LTFUPNV"], "LTFU"
    ),
    **dict.fromkeys(
        [
            "eg_PTSR",
            "eg_PTS2R",
            "eg_CHEMOR",
            "eg_CHEMO2R",
            "eg_PRMTXR",
            "eg_PRMTXFUPR",
            "eg_PRMTXFUP2R",
        ],
        "Retreatment",
    ),
    **dict.fromkeys(
        ["eg_LTFUP1R", "eg_LTFUP2R", "eg_LTFUEV1R", "eg_LTFUEV2R", "eg_LTFUPNVR"],
        "Retreatment LTFU",
    ),
}
#: Repeating event groups: their Event Group Label names the visit ("Day 7",
#: "Month 3"), where other groups' Event Label does.
REPEATING_GROUPS = {
    "eg_PRMTXFUP",
    "eg_PRMTXFUP2",
    "eg_LTFUEV1",
    "eg_LTFUEV2",
    "eg_LTFUPNV",
    "eg_PRMTXFUPR",
    "eg_PRMTXFUP2R",
    "eg_LTFUEV1R",
    "eg_LTFUEV2R",
    "eg_LTFUPNVR",
}

#: Each dose level's target CAR T cell dose; at or above it meets the target.
TARGET_CELL_DOSE = {
    "Dose Level 1 (DL1)": 7_000_000,
    "Dose Level -1 (DL-1)": 3_000_000,
}
#: The targets for %scFv Flow (transduction efficiency) and %CAR+/eDHFR+ cells.
SCFV_TARGET = 2
CAR_EDHFR_TARGET = 10

LEGAL_SEX_CODELIST = ["Male", "Female", "X (Nonbinary)", "Not Reported"]
#: The Demo Stats Table's row labels (the mock-up writes "Nonbinary (X)").
LEGAL_SEX_LABELS = ["Male", "Female", "Nonbinary (X)", "Not Reported"]
STAT_LABELS = ["Mean SD", "Median", "Range"]
RACE_LABELS = [
    "African American",
    "Alaska Native",
    "American Indian",
    "Asian",
    "Caucasian",
    "Multiple Races",
    "Pacific Islander",
    "Other",
    "Unknown",
]
ETHNICITY_LABELS = ["Hispanic", "Non-Hispanic", "Unknown"]

#: The Enrollment Listing's columns: header to the enrollment_df column it shows.
ENROLLMENT_LISTING_COLUMNS = {
    "Subject": "Subject",
    "Treatment Arm": "Treatment Arm",
    "Dose Level Assignment": "Dose Level Assignment",
    "Legal Sex": "Legal Sex",
    "Sex Assigned at Birth": "Sex Assigned at Birth",
    "Gender Identity": "Gender Identity (Listing)",
    "Age at Consent": "Age at Consent",
    "Race": "Race (Listing)",
    "Ethnicity": "Ethnicity",
    "Subject meets all study eligibility? (Y/N)": "Eligible",
    "Reason for Screen Failure": "Reason for Screen Failure",
    "Infused (Y/N)": "Infused",
    "Reason Subject Not Infused": "Reason Not Infused",
}
#: The responses in the Response Stats' order, each with its rank for the best
#: response (lower is better; "Not Assessed" counts as "Not Reported").
PET_RANKS = {
    "Complete Metabolic Response (CMR)": 1,
    "Partial Metabolic Response (PMR)": 2,
    "No Metabolic Response (NMR)": 3,
    "Indeterminate Response (IR)": 4,
    "Progressive Metabolic Disease (PMD)": 5,
    "Not Reported": 10,
}
CT_RANKS = {
    "Complete Radiologic Response (CR)": 1,
    "Partial Response (PR)": 2,
    "Stable Disease (SD)": 3,
    "Indeterminate Response (IR)": 4,
    "Progressive Disease (PD)": 5,
    "Not Reported": 10,
}
#: A response listing's columns (both phases), before the phase's own ones.
RESPONSE_COLUMNS = [
    SUBJECT,
    "Current PET",
    "Current PET Time Point",
    "Current CT",
    "Current CT Time Point",
    "Best PET",
    "Best PET Time Point",
    "Best CT",
    "Best CT Time Point",
    "PET ORR",
    "CT ORR",
]

#: The FP-TMP scan each visit holds (PET0/PET0R, the baselines, aren't shown).
FPTMP_SCAN_OF_VISIT = {
    "Day 7": "PET1",
    "Day 10": "PET1",
    "Day 14": "PET1",
    "Day 21": "PET2",
    "Month 3": "PET3",
    "Day 7-R": "PET1R",
    "Day 10-R": "PET1R",
    "Day 14-R": "PET1R",
    "Day 21-R": "PET2R",
}
#: The FP-TMP sheet's scans and their headers, each phase's in order.
PRIMARY_FPTMP_SCANS = {
    "PET1": "[18F]FP-TMP PET/CT PET1 (Between Days 7-14)",
    "PET2": "[18F]FP-TMP Uptake PET/CT PET2 (Day 21 (\N{PLUS-MINUS SIGN}3d))",
    "PET3": "[18F]FP-TMP Uptake PET/CT PET3 (Month 3 (\N{PLUS-MINUS SIGN}7d))",
}
RETREATMENT_FPTMP_SCANS = {
    "PET1R": "[18F]FP-TMP PET/CT PET1R (Between Days 7-R to 14-R)",
    "PET2R": "[18F]FP-TMP PET/CT PET2R (Day 21-R (\N{PLUS-MINUS SIGN}3d))",
}

#: The Response Stats' column widths: a response and its count, PET then CT.
RESPONSE_STATS_WIDTHS = (34, 21, 34, 21)
#: The FP-TMP sheet's widths (Subject ID, then a scan's measures) and header
#: row heights, narrow enough for the headers to wrap.
FPTMP_SUBJECT_WIDTH = 14
FPTMP_MEASURE_WIDTHS = (15, 16, 16, 13)
FPTMP_SCAN_ROW_HEIGHT = 30
FPTMP_MEASURE_ROW_HEIGHT = 45
#: The header shading of the mock-up's response and FP-TMP sheets.
HEADER_SHADES = {"light": "#F2F2F2", "medium": "#D9D9D9", "dark": "#BFBFBF"}

#: The Current Status sheet's columns: header to the status_df column it shows.
STATUS_COLUMNS = {
    "Subject ID": SUBJECT,
    "Study Status": "Study Status",
    "Last Study Visit Performed/Date": "Last Study Visit",
    "End of Study Reason": "End of Study",
    "Off-Study Date": "Off-Study Date",
    "Adverse Events\n(Y/N)": "AE",
    "Serious Adverse Events\n(Y/N)": "SAE",
}
#: The New Infusion Statistics' column headers (row 2).
INFUSION_STATS_HEADERS = [
    "Total Cells",
    "huCART19-IL18-eDHFR Cells",
    "Met Target Dose",
    "%scFv Flow",
    "Met Target %scFv",
    "%CAR+/eDHFR+ Cells",
    "Met Target %",
]


def end_of_study_reason(row):
    """The End of Study reason as the report shows it.

    The reason alone, except a death, which adds its cause, e.g.
    "Death (Disease Progression)"; an "Other" cause shows what was specified.
    """
    reason = _text(row["End of Study Reason"])
    if reason != "Death":
        return reason
    cause = _text(row["Cause of Death"])
    if cause == "Other" and _text(row["Other Cause of Death"]):
        cause = _text(row["Other Cause of Death"])
    return f"Death ({cause})" if cause else reason


def _text(value):
    """*value* as stripped text; blank for a missing value."""
    return "" if pd.isna(value) else str(value).strip()


def _texts(series):
    """Each of *series*'s values as stripped text (even when it's empty)."""
    return series.map(_text).astype(str)


def _by_form_sequence(form_df):
    """*form_df* with each subject's repeats of the form in their order.

    ``get_data_from_dict`` keeps the last row of a subject's latest Event
    Date, so the latest repeat of a form without dates wins.
    """
    if FORM_SEQUENCE not in form_df:
        return form_df
    order = pd.to_numeric(form_df[FORM_SEQUENCE], errors="coerce").to_numpy()
    # A repeat without a number goes first, so a numbered one wins
    return form_df.iloc[np.argsort(np.nan_to_num(order, nan=-np.inf), kind="stable")]


def _cell_dose(dose, power):
    """A dose in cells, from its number and its "x 10 to the power of"."""
    return pd.to_numeric(dose, errors="coerce") * 10 ** pd.to_numeric(
        power, errors="coerce"
    )


def _sci(value):
    """A cell dose in the report's notation, e.g. "7.5x10^6"."""
    return convert_float_2_sci_notation(value) if pd.notna(value) else ""


def _percent(value):
    """A percentage as the report shows it, e.g. "25.5%"."""
    return f"{value:g}%" if pd.notna(value) else ""


def _date(value):
    """A date as the report shows it, MM/DD/YYYY."""
    return value.strftime("%m/%d/%Y") if pd.notna(value) else ""


def _visit_names(form_df):
    """The name of the visit each of *form_df*'s rows is at: "Day 7", "Month 3".

    A repeating event group's Event Group Label names the visit, another
    group's Event Label; the other label if that one is blank.
    """
    repeating = form_df[EVENT_GROUP_NAME].isin(REPEATING_GROUPS)
    group_label = _texts(form_df[EVENT_GROUP_LABEL])
    label = _texts(form_df[EVENT_LABEL])
    name = label.where(~repeating, group_label)
    return name.where(name != "", label.where(repeating, group_label))


def _visit_text(visit):
    """A visit as the Current Status shows it, e.g. "Month 3 (01/15/2027)".

    A visit without a date shows its name alone.
    """
    if pd.isna(visit[EVENT_DATE]):
        return visit["Visit"]
    return f"{visit['Visit']} ({_date(visit[EVENT_DATE])})"


def _formatted(frame, columns):
    """A table of *frame*'s *columns* shown as text.

    *columns* maps each header to the column of *frame* under it and the
    formatter that shows its values.
    """
    return pd.DataFrame(
        {
            header: frame[column].map(formatter)
            for header, (column, formatter) in columns.items()
        }
    )


#: The Infusion Listing's Day 0 table: header to the infusion_df column under
#: it and how it's shown. The first four headers span both header rows.
DAY_0_COLUMNS = {
    "Subject ID": (SUBJECT, _text),
    "Day 0 Infusion Date": ("Infusion Date", _date),
    "Treatment Arm": ("Treatment Arm", _text),
    "Dose Level Assignment": ("Dose Level Assignment", _text),
    "Target Cell Dose": ("Target Cell Dose", _sci),
    "Total huCART19-IL18-eDHFR CAR T Cell Dose Administered": (
        "CAR T Cell Dose",
        _sci,
    ),
    "Total Cell Dose Administered": ("Total Cell Dose", _sci),
    "Met Target Dose (Y/N)": ("Met Target Dose", _text),
    "Dose Level Received": ("Dose Level Received", _text),
    "Transduction Efficiency (%scFv Flow)": ("%scFv Flow", _percent),
    "eDHFR Expression (%)": ("eDHFR Expression", _percent),
    "%CAR+eDHFR+ Cells (%)": ("%CAR+eDHFR+ Cells", _percent),
}
#: The Infusion Listing's Day 0-R table, likewise; the first three headers
#: span both header rows.
DAY_0_R_COLUMNS = {
    "Subject ID": (SUBJECT, _text),
    "Day 0-R Infusion Date": ("Infusion Date", _date),
    "Lymphodepleting Chemotherapy Regimen": (
        "Lymphodepleting Chemotherapy Regimen",
        _text,
    ),
    "Total huCART19-IL18-eDHFR Cell Dose": ("CAR T Cell Dose", _sci),
    "Total Cell Dose Administered": ("Total Cell Dose", _sci),
    "%scFv Flow": ("%scFv Flow", _percent),
    "eDHFR Expression (%)": ("eDHFR Expression", _percent),
    "%CAR+eDHFR+ Cells (%)": ("%CAR+eDHFR+ Cells", _percent),
}


def _stats(frame, column, percent=False):
    """The Mean SD, Median and Range of *frame*'s *column*; blank without values."""
    if frame[column].notna().sum() == 0:
        return ["", "", ""]
    stats = (get_stats_perc_df if percent else get_stats_df)(column, frame)
    return stats.iloc[:, 0].tolist()


def _met_count(met):
    """How many of *met* (one boolean a subject) are true, e.g. "1 (50.00%)"."""
    total = len(met)
    count = int(met.sum())
    return f"{count} ({count / total:.2%})" if total else "0 (0.00%)"


#: Each FP-TMP scan's columns: header to the FPTMPIMG column and its formatter.
FPTMP_MEASURES = {
    "Tumor SUV Max % Change from Baseline": (FPTMP_SUV_MAX_CHANGE, _percent),
    "Tumor SUV Mean % Change from Baseline": (FPTMP_SUV_MEAN_CHANGE, _percent),
    "Tumor Volume % Change from Baseline": (FPTMP_VOLUME_CHANGE, _percent),
    "New Lesions (Y/N)": (FPTMP_NEW_LESIONS, _text),
}


class ResponsePhase(NamedTuple):
    """Where a phase's disease responses are on NHLRS, and how they're read."""

    #: NHLRS's Study Phase, its time point column and its "Specify Day #"
    #: column for an unscheduled assessment (shown as "Day 35<day_suffix>").
    study_phase: str
    time_point: str
    unscheduled_day: str
    day_suffix: str
    #: The assessment before the infusion, which isn't listed.
    baseline: str
    #: The time point of the ORR.
    orr_time_point: str
    #: DSINITLF's phase and end date for a subject who leaves the phase for
    #: LTFU (an ORR from earlier then counts, after progression).
    ltfu_from: str
    ltfu_end: str
    #: The primary phase, which retreatment can end too, and which lists
    #: whether the subject is retreated.
    primary: bool


PRIMARY = ResponsePhase(
    study_phase="Primary Treatment",
    time_point=NHLRS_PRIMARY_TIME_POINT,
    unscheduled_day=NHLRS_PRIMARY_DAY,
    day_suffix="",
    baseline="Pre-Treatment Safety Visit",
    orr_time_point="Month 3",
    ltfu_from="Primary Follow-Up",
    ltfu_end=DSINITLF_PRIMARY_END,
    primary=True,
)
RETREATMENT = ResponsePhase(
    study_phase="Retreatment",
    time_point=NHLRS_RETREATMENT_TIME_POINT,
    unscheduled_day=NHLRS_RETREATMENT_DAY,
    day_suffix="-R",
    baseline="Pre-Retreatment Safety Visit",
    orr_time_point="Month 3-R",
    ltfu_from="Retreatment",
    ltfu_end=DSINITLF_RETREATMENT_END,
    primary=False,
)


def _shown_response(response):
    """A response as the report counts it: blank or "Not Assessed" is "Not Reported"."""
    return "Not Reported" if response in ("", "Not Assessed") else response


def _subject_responses(subject, rows, orr_time_point, orr_end_date):
    """One subject's row of a response listing.

    *rows* are the subject's assessments in date order. The current response
    is the latest one reported; the best is the best ranked (the earliest of
    equals). The ORR is the latest one at *orr_time_point* with a
    response, or without one, the last response up to *orr_end_date* (when
    the subject left the phase before it).
    """
    responses = {SUBJECT: subject}
    for kind, ranks in (("PET", PET_RANKS), ("CT", CT_RANKS)):
        shown = rows[kind].map(_shown_response)
        reported = shown[shown != "Not Reported"]
        latest = reported.index[-1] if len(reported) else None
        responses[f"Current {kind}"] = "" if latest is None else shown[latest]
        responses[f"Current {kind} Time Point"] = (
            "" if latest is None else rows.at[latest, "Time Point"]
        )
        best = shown.map(ranks).fillna(ranks["Not Reported"]).idxmin()
        responses[f"Best {kind}"] = shown[best]
        responses[f"Best {kind} Time Point"] = (
            "" if shown[best] == "Not Reported" else rows.at[best, "Time Point"]
        )

    at_time_point = rows[rows["Time Point"] == orr_time_point]
    answered = at_time_point[(at_time_point["PET"] != "") | (at_time_point["CT"] != "")]
    source = (
        answered.iloc[-1]
        if len(answered)
        else at_time_point.iloc[-1]
        if len(at_time_point)
        else None
    )
    if (source is None or not (source["PET"] or source["CT"])) and pd.notna(
        orr_end_date
    ):
        earlier = rows[
            (rows["Date"] <= orr_end_date) & ((rows["PET"] != "") | (rows["CT"] != ""))
        ]
        if len(earlier):
            source = earlier.iloc[-1]
    for kind in ("PET", "CT"):
        responses[f"{kind} ORR"] = (
            "Not Reported" if source is None else _shown_response(source[kind])
        )
    return responses


def _write_response_listing(
    worksheet,
    first_col,
    *,
    title,
    orr_heading,
    best_labels,
    extra_headers,
    frame,
    title_format,
    header_format,
    data_format,
):
    """Write a Response Listing table from column *first_col* on, as the mock-up has it.

    Three header rows: *title* across the table; then Subject ID, Current
    Response, Best Response (*best_labels* name its PET and CT columns),
    *orr_heading* and the *extra_headers*; the rows of *frame* follow.
    *title_format* shades the title and Subject ID, *header_format* the
    other headers.
    """
    medium, light = title_format, header_format
    last_col = first_col + len(frame.columns) - 1
    worksheet.merge_range(0, first_col, 0, last_col, title, medium)
    worksheet.merge_range(1, first_col, 2, first_col, "Subject ID", medium)
    for offset, width, heading in (
        (1, 4, "Current Response"),
        (5, 4, "Best Response"),
        (9, 2, orr_heading),
    ):
        col = first_col + offset
        worksheet.merge_range(1, col, 1, col + width - 1, heading, light)
    for offset, header in enumerate(extra_headers, start=11):
        col = first_col + offset
        worksheet.merge_range(1, col, 2, col, header, light)
    for offset, header in enumerate(
        [
            "PET-Based Response",
            "Study Timepoint",
            "CT-Based Response",
            "Study Timepoint",
            best_labels[0],
            "Study Timepoint",
            best_labels[1],
            "Study Timepoint",
            "PET-Based ORR",
            "CT-Based ORR",
        ],
        start=1,
    ):
        worksheet.write(2, first_col + offset, header, light)
    _write_frame(worksheet, frame, 3, first_col, data_format)


def _write_frame(worksheet, frame, first_row, first_col, cell_format):
    """Write *frame*'s values (no headers) from (*first_row*, *first_col*) on.

    Missing and infinite values are written as blank cells.
    """
    values = frame.replace([np.inf, -np.inf], np.nan).astype(object)
    values = values.where(values.notna(), "")
    for i, row in enumerate(values.itertuples(index=False)):
        for j, value in enumerate(row):
            worksheet.write(first_row + i, first_col + j, value, cell_format)


class DSMB30425:
    def __init__(
        self,
        data,
        output_dir,
        output_file_name,
    ):
        self.data = data
        self.output_dir = output_dir
        self.output_file_name = output_file_name

    def run(self):
        """Build the report's tables and write the workbook.

        An export without a Demographics form gets no workbook (the DSMB
        workflow says why).
        """
        if self.data["DM"][SUBJECT].count() == 0:
            return
        self.enrollment_df = self.enrollment_listing()
        self.enrollment_stat_table(self.enrollment_df)
        self.infusion_df, self.retreatment_df = self.infusion_listing()
        self.infusion_stats(self.infusion_df)
        self.status_df = self.status_listing()
        self.primary_response_df = self.response_listing(PRIMARY)
        self.retreatment_response_df = self.response_listing(RETREATMENT)
        self.primary_fptmp_df = self.fptmp_listing(
            PRIMARY_FPTMP_SCANS, self.infusion_df
        )
        self.retreatment_fptmp_df = self.fptmp_listing(
            RETREATMENT_FPTMP_SCANS, self.retreatment_df
        )
        self.export(self.output_dir, self.output_file_name)

    def enrollment_listing(self):
        """One row per subject with a Demographics form.

        Holds the Enrollment Listing's columns and what the statistics need:
        the raw Race and Gender Identity, and the consent and End of Study
        dates.
        """
        # Both assignment forms repeat: a subject's latest form is its assignment
        data = {
            **self.data,
            "DSTA": _by_form_sequence(self.data["DSTA"]),
            "DSDLA": _by_form_sequence(self.data["DSDLA"]),
        }
        input_dict = {
            "DM": {
                DM_LEGAL_SEX: "Legal Sex",
                DM_BIRTH_SEX: "Sex Assigned at Birth",
                DM_GENDER: "Gender Identity",
                DM_GENDER_OTHER: "Other Gender",
                DM_DOB: "Date of Birth",
                DM_RACE: "Race",
                DM_RACE_OTHER: "Other Race",
                DM_ETHNICITY: "Ethnicity",
            },
            "DSTA": {DSTA_ARM: "Treatment Arm"},
            "DSDLA": {DSDLA_DOSE_LEVEL: "Dose Level Assignment"},
            "IE": {
                IE_CONSENT_DATE: "Consent Date",
                IE_ELIGIBLE: "Eligible",
                IE_SF_REASON: "Reason for Screen Failure",
                IE_SF_INCLUSION: "SF Inclusion",
                IE_SF_EXCLUSION: "SF Exclusion",
                IE_SF_OTHER: "SF Other",
            },
        }
        enrollment_df = get_data_from_dict(data, input_dict)

        # End of Study: the latest one (there's a Repeat End of Study form), not
        # counting one dated before the latest consent (re-screened since)
        eos_df = data["DSEOS"][[SUBJECT, *END_OF_STUDY_COLUMNS]].rename(
            columns=END_OF_STUDY_COLUMNS
        )
        eos_df["End of Study Date"] = pd.to_datetime(
            eos_df["End of Study Date"], errors="coerce"
        )
        consent_date = eos_df[SUBJECT].map(
            enrollment_df.set_index(SUBJECT)["Consent Date"]
        )
        eos_df = (
            eos_df[~(eos_df["End of Study Date"] < consent_date)]
            .sort_values([SUBJECT, "End of Study Date"], na_position="first")
            .drop_duplicates(subset=[SUBJECT], keep="last")
        )
        enrollment_df = pd.merge(enrollment_df, eos_df, on=SUBJECT, how="left")

        # Age at Consent: whole years from the Date of Birth to the Consent Date
        both_dates = (
            enrollment_df["Date of Birth"].notna()
            & enrollment_df["Consent Date"].notna()
        )
        enrollment_df["Age at Consent"] = np.nan
        enrollment_df.loc[both_dates, "Age at Consent"] = [
            relativedelta(consent, birth).years
            for birth, consent in zip(
                enrollment_df.loc[both_dates, "Date of Birth"],
                enrollment_df.loc[both_dates, "Consent Date"],
            )
        ]

        # Reason for Screen Failure: the criterion or the reason that was specified
        reason = _texts(enrollment_df["Reason for Screen Failure"])
        for category, detail in (
            ("Inclusion Criteria", "SF Inclusion"),
            ("Exclusion Criteria", "SF Exclusion"),
        ):
            criterion = _texts(enrollment_df[detail])
            specified = (reason == category) & (criterion != "")
            reason = reason.where(~specified, category + " " + criterion)
        other_reason = _texts(enrollment_df["SF Other"])
        reason = reason.where(
            ~((reason == "Other") & (other_reason != "")), other_reason
        )

        # A Day 0 infusion that was given
        primary_df = data["EXINF"][
            data["EXINF"][EVENT_GROUP_NAME] == PRIMARY_INFUSION_GROUP
        ]
        infused = set(primary_df.loc[primary_df[EXINF_ADMINISTERED] == "Yes", SUBJECT])

        # Off study, not infused and without having met eligibility: a screen
        # failure, with the End of Study's supportive information if the IE
        # form gives no reason
        off_study = enrollment_df["End of Study Date"].notna()
        screen_failed_off_study = (
            (enrollment_df["Eligible"] != "Yes")
            & off_study
            & ~enrollment_df[SUBJECT].isin(infused)
        )
        enrollment_df["Eligible"] = _texts(enrollment_df["Eligible"]).where(
            ~screen_failed_off_study, "No"
        )
        reason = reason.where(
            ~(screen_failed_off_study & (reason == "")),
            _texts(enrollment_df["Supportive Information"]),
        )
        enrollment_df["Reason for Screen Failure"] = reason

        # Infused: "Pending" while on study
        screen_failed = enrollment_df["Eligible"] == "No"
        enrollment_df["Infused"] = np.select(
            [
                enrollment_df[SUBJECT].isin(infused),
                screen_failed | off_study,
            ],
            ["Yes", "No"],
            default="Pending",
        )

        # Reason Subject Not Infused: for eligible subjects off study without
        # an infusion, the infusion form's reason, or else the End of Study's
        not_given_df = primary_df[primary_df[EXINF_ADMINISTERED] == "No"]
        not_given_reason = (
            _texts(not_given_df[EXINF_REASON_NOT_GIVEN])
            .groupby(not_given_df[SUBJECT])
            .agg(lambda reasons: next((r for r in reasons if r), ""))
        )
        not_infused = (enrollment_df["Infused"] == "No") & ~screen_failed
        enrollment_df["Reason Not Infused"] = ""
        enrollment_df.loc[not_infused, "Reason Not Infused"] = [
            not_given_reason.get(row[SUBJECT]) or end_of_study_reason(row)
            for _, row in enrollment_df[not_infused].iterrows()
        ]

        # The listing shows the Gender Identity and Race that were specified
        for column, specified in (
            ("Gender Identity", "Other Gender"),
            ("Race", "Other Race"),
        ):
            listing_value = _texts(enrollment_df[column])
            specified_value = _texts(enrollment_df[specified])
            enrollment_df[f"{column} (Listing)"] = listing_value.where(
                ~((listing_value == "Other") & (specified_value != "")),
                specified_value,
            )

        return enrollment_df.sort_values(SUBJECT).reset_index(drop=True)

    def enrollment_stat_table(self, enrollment_df):
        """The Demo Stats Table: all consented subjects, then Treatment Arm A."""
        consented_df = enrollment_df[enrollment_df["Consent Date"].notna()]
        self.status_list = []
        self.legal_sex_list = []
        self.age_list = []
        self.race_list = []
        self.ethnicity_list = []
        for group_df in (
            consented_df,
            consented_df[consented_df["Treatment Arm"] == TREATMENT_ARM_A],
        ):
            groups = (
                group_df,
                group_df[group_df["Eligible"] == "No"],
                group_df[group_df["Eligible"] == "Yes"],
                group_df[group_df["Infused"] == "Yes"],
            )
            self.status_list.append(
                dict(
                    zip(
                        ["Total Consented", "Screen Failed", "Eligible", "Infused"],
                        [len(df) for df in groups],
                    )
                )
            )
            self.legal_sex_list.append(
                get_stats_percentage2("Legal Sex", LEGAL_SEX_CODELIST, *groups)
            )
            self.age_list.append(get_stats_df("Age at Consent", *groups))
            self.race_list.append(get_stats_percentage2("Race", RACE_LABELS, *groups))
            self.ethnicity_list.append(
                get_stats_percentage2("Ethnicity", ETHNICITY_LABELS, *groups)
            )

    def infusion_listing(self):
        """The Day 0 and the Day 0-R infusions that were given, a row a subject.

        Only subjects with a Demographics form, like the other sheets. Doses
        are in cells and percentages are numbers; export() shows them.
        """
        exinf_df = self.data["EXINF"]
        given_df = exinf_df[
            (exinf_df[EXINF_ADMINISTERED] == "Yes")
            & exinf_df[SUBJECT].isin(self.enrollment_df[SUBJECT])
        ].copy()
        given_df["Infusion Date"] = pd.to_datetime(
            given_df[EXINF_DATE], errors="coerce"
        )
        given_df["CAR T Cell Dose"] = _cell_dose(
            given_df[EXINF_CART_DOSE], given_df[EXINF_CART_POWER]
        )
        given_df["Total Cell Dose"] = _cell_dose(
            given_df[EXINF_TOTAL_DOSE], given_df[EXINF_TOTAL_POWER]
        )
        for column, source in EXINF_PERCENTAGES.items():
            given_df[column] = pd.to_numeric(given_df[source], errors="coerce")
        assignments = self.enrollment_df.set_index(SUBJECT)
        for column in ("Treatment Arm", "Dose Level Assignment"):
            given_df[column] = given_df[SUBJECT].map(assignments[column])
        given_df = given_df.sort_values([SUBJECT, "Infusion Date"])

        infusion_df = given_df[
            given_df[EVENT_GROUP_NAME] == PRIMARY_INFUSION_GROUP
        ].drop_duplicates(subset=[SUBJECT])
        infusion_df["Target Cell Dose"] = infusion_df["Dose Level Assignment"].map(
            TARGET_CELL_DOSE
        )
        infusion_df["Met Target Dose"] = np.select(
            [
                infusion_df["CAR T Cell Dose"].isna()
                | infusion_df["Target Cell Dose"].isna(),
                infusion_df["CAR T Cell Dose"] >= infusion_df["Target Cell Dose"],
            ],
            ["", "Yes"],
            default="No",
        )
        # Left blank for the coordinator
        infusion_df["Dose Level Received"] = ""

        retreatment_df = given_df[
            given_df[EVENT_GROUP_NAME] == RETREATMENT_INFUSION_GROUP
        ].drop_duplicates(subset=[SUBJECT])
        retreatment_df["Lymphodepleting Chemotherapy Regimen"] = retreatment_df[
            SUBJECT
        ].map(self.retreatment_regimens())
        return infusion_df.reset_index(drop=True), retreatment_df.reset_index(drop=True)

    def retreatment_regimens(self):
        """Each subject's retreatment lymphodepleting chemotherapy.

        The medications given, joined in alphabetical order, e.g.
        "Cyclophosphamide + Fludarabine"; an "Other" one shows what was
        specified.
        """
        exchmo_df = self.data["EXCHMO"]
        medication = _texts(exchmo_df[EXCHMO_MEDICATION])
        other = _texts(exchmo_df[EXCHMO_MEDICATION_OTHER])
        medication = medication.where(~((medication == "Other") & (other != "")), other)
        retreatment = exchmo_df[EVENT_GROUP_NAME].isin(RETREATMENT_CHEMO_GROUPS) | (
            exchmo_df[EXCHMO_PHASE] == "Retreatment"
        )
        given = medication[retreatment & (medication != "")]
        return given.groupby(exchmo_df.loc[given.index, SUBJECT]).agg(
            lambda names: " + ".join(sorted(set(names), key=str.casefold))
        )

    def infusion_stats(self, infusion_df):
        """The New Infusion Statistics: Treatment Arm A's Day 0 infusions.

        One entry a column, in the mock-up's order: a measure's Mean SD,
        Median and Range, or a "Met Target" count out of the arm's N.
        """
        arm_df = infusion_df[infusion_df["Treatment Arm"] == TREATMENT_ARM_A]
        self.infusion_count = len(arm_df)
        self.infusion_stats_columns = [
            _stats(arm_df, "Total Cell Dose"),
            _stats(arm_df, "CAR T Cell Dose"),
            _met_count(arm_df["Met Target Dose"] == "Yes"),
            _stats(arm_df, "%scFv Flow", percent=True),
            _met_count(arm_df["%scFv Flow"] >= SCFV_TARGET),
            _stats(arm_df, "%CAR+eDHFR+ Cells", percent=True),
            _met_count(arm_df["%CAR+eDHFR+ Cells"] >= CAR_EDHFR_TARGET),
        ]

    def visits(self):
        """The scheduled study visits that took place, latest last.

        From DSSV and DSSVLTFU (unscheduled visits have neither form). Has
        each visit's Subject, Event Group Name, Event Date and "Visit", its
        name: "Day 7", "Month 3", "LTFU Month 6", "Pre-Treatment Safety
        Visit". Visits on the same day are in the schedule's order.
        """
        visits_df = pd.concat(
            [
                form_df.loc[
                    form_df[occurred] == "Yes",
                    [
                        SUBJECT,
                        EVENT_GROUP_NAME,
                        EVENT_GROUP_LABEL,
                        EVENT_LABEL,
                        EVENT_DATE,
                    ],
                ]
                for form_df, occurred in (
                    (self.data["DSSV"], DSSV_OCCURRED),
                    (self.data["DSSVLTFU"], DSSVLTFU_OCCURRED),
                )
            ],
            ignore_index=True,
        )
        visits_df = visits_df[visits_df[EVENT_GROUP_NAME].isin(PHASE_OF_GROUP)].copy()
        visits_df[EVENT_DATE] = pd.to_datetime(visits_df[EVENT_DATE], errors="coerce")
        visits_df["Visit"] = _visit_names(visits_df)
        # PHASE_OF_GROUP lists the groups in the schedule's order
        schedule_order = {group: i for i, group in enumerate(PHASE_OF_GROUP)}
        visits_df["Schedule Order"] = visits_df[EVENT_GROUP_NAME].map(schedule_order)
        return visits_df.sort_values(
            [SUBJECT, EVENT_DATE, "Schedule Order"], na_position="first"
        )

    def status_listing(self):
        """Current Status: each eligible subject's status and last visit.

        Also the End of Study, and whether the subject had an AE or an SAE
        (the AE form only). The status is "Off Study" after an End of Study,
        or else the phase of the subject's last visit.
        """
        # (An infused subject was eligible, whatever the IE form says)
        status_df = self.enrollment_df[
            (self.enrollment_df["Eligible"] == "Yes")
            | (self.enrollment_df["Infused"] == "Yes")
        ].copy()
        visits_df = self.visits()

        last_visit = visits_df.drop_duplicates(subset=[SUBJECT], keep="last")

        # Study Status: the phase of the last visit (an infused subject
        # without a visit since is in Primary Follow-up)
        last_phase = last_visit.set_index(SUBJECT)[EVENT_GROUP_NAME].map(PHASE_OF_GROUP)
        phase = _texts(status_df[SUBJECT].map(last_phase))
        infused = status_df["Infused"] == "Yes"
        phase = phase.where(~((phase == "") & ~infused), "Pre-Treatment")
        phase = phase.where(
            ~(phase.isin(["", "Pre-Treatment"]) & infused), "Primary Follow-up"
        )
        off_study = status_df["End of Study Date"].notna()
        status_df["Study Status"] = ("On Study/" + phase).where(~off_study, "Off Study")

        # Last Study Visit Performed/Date, e.g. "Month 3 (01/15/2027)"
        visit_text = pd.Series(
            [_visit_text(visit) for _, visit in last_visit.iterrows()],
            index=last_visit[SUBJECT],
            dtype=object,
        )
        status_df["Last Study Visit"] = status_df[SUBJECT].map(visit_text).fillna("N/A")

        # End of Study
        status_df["End of Study"] = [
            end_of_study_reason(row) if off else "N/A"
            for (_, row), off in zip(status_df.iterrows(), off_study)
        ]
        status_df["Off-Study Date"] = (
            status_df["End of Study Date"].map(_date).where(off_study, "N/A")
        )

        # Adverse Events and Serious Adverse Events
        ae_df = self.data["AE"]
        serious = set(ae_df.loc[ae_df[AE_SERIOUS] == "SAE", SUBJECT])
        status_df["AE"] = np.where(status_df[SUBJECT].isin(ae_df[SUBJECT]), "Yes", "No")
        status_df["SAE"] = np.where(status_df[SUBJECT].isin(serious), "Yes", "No")
        return status_df.reset_index(drop=True)

    def orr_end_dates(self, phase):
        """When subjects left *phase* early enough to miss its ORR assessment.

        As 12423 does: a subject who entered LTFU from the phase after
        disease progression, or (the primary phase) went on to retreatment,
        gets the last response up to the date the phase ended.
        """
        initlf_df = self.data["DSINITLF"]
        progressed = initlf_df[
            (_texts(initlf_df[DSINITLF_REASON]) == "Disease progression")
            & (initlf_df[DSINITLF_PHASE] == phase.ltfu_from)
        ]
        ends = [progressed[[SUBJECT, phase.ltfu_end]]]
        if phase.primary:
            ends.append(self.data["DSINITRT"][[SUBJECT, DSINITRT_PRIMARY_END]])
        end_df = pd.concat(
            [df.set_axis([SUBJECT, "End"], axis=1) for df in ends], ignore_index=True
        )
        end_df["End"] = pd.to_datetime(end_df["End"], errors="coerce")
        return end_df.dropna(subset=["End"]).groupby(SUBJECT)["End"].min()

    def response_listing(self, phase):
        """One row a subject assessed in *phase* after its infusion.

        The subject's current, best and ORR (Month 3) PET- and CT-based
        responses, each with its time point, and the Study Status; the
        primary phase also has whether the subject is to be retreated.
        Only subjects infused in the phase are listed, with the disease
        assessments performed on or after the infusion, but not the
        baseline one.
        """
        infusion_dates = (
            self.infusion_df if phase.primary else self.retreatment_df
        ).set_index(SUBJECT)["Infusion Date"]
        nhlrs_df = self.data["NHLRS"]
        rows = nhlrs_df[
            (nhlrs_df[NHLRS_PHASE] == phase.study_phase)
            & nhlrs_df[SUBJECT].isin(infusion_dates.index)
            & (nhlrs_df[NHLRS_PERFORMED] != "No")
        ].copy()
        # An unscheduled assessment's time point is its day, e.g. "Day 35",
        # when that's a whole number of days
        time_point = _texts(rows[phase.time_point])
        day = pd.to_numeric(rows[phase.unscheduled_day], errors="coerce")
        whole_day = (day >= 0) & (day == day.round())
        rows["Time Point"] = time_point.where(
            ~(time_point.isin(["Unscheduled", ""]) & whole_day),
            day.map(lambda number: f"Day {number:.0f}{phase.day_suffix}"),
        )
        rows["Date"] = pd.to_datetime(rows[EVENT_DATE], errors="coerce")
        # (reindex: map() can't take an empty Series of dates)
        infusion_date = infusion_dates.reindex(rows[SUBJECT]).to_numpy()
        rows = rows[
            (rows["Time Point"] != phase.baseline) & ~(rows["Date"] < infusion_date)
        ]
        rows["PET"] = _texts(rows[NHLRS_PET])
        rows["CT"] = _texts(rows[NHLRS_CT])
        # On the same day, an unscheduled assessment counts as the later one
        rows["Unscheduled"] = time_point.isin(["Unscheduled", ""])
        rows = rows.sort_values([SUBJECT, "Date", "Unscheduled"], na_position="first")

        end_dates = self.orr_end_dates(phase)
        listing_df = pd.DataFrame(
            [
                _subject_responses(
                    subject, subject_rows, phase.orr_time_point, end_dates.get(subject)
                )
                for subject, subject_rows in rows.groupby(SUBJECT)
            ],
            columns=RESPONSE_COLUMNS,
        )
        if phase.primary:
            initrt_df = self.data["DSINITRT"]
            retreated = initrt_df.loc[
                initrt_df[DSINITRT_WILL_RECEIVE] == "Yes", SUBJECT
            ]
            listing_df["Retreatment"] = np.where(
                listing_df[SUBJECT].isin(retreated), "Yes", "No"
            )
        listing_df["Study Status"] = (
            listing_df[SUBJECT]
            .map(self.status_df.set_index(SUBJECT)["Study Status"])
            .fillna("")
        )
        return listing_df

    def fptmp_listing(self, scans, infused_df):
        """A phase's FP-TMP table: a row each subject of *infused_df*.

        For each of *scans*, the tumor SUVmax, SUVmean and volume changes
        from baseline and whether new lesions were found, from the FP-TMP
        imaging form at the scan's visit; unscheduled scans aren't shown. A
        form without values (not performed) doesn't count, and of two forms
        for one scan, the earliest counts. The values are shown as text.
        """
        img_df = self.data["FPTMPIMG"].copy()
        img_df["Scan"] = _visit_names(img_df).map(FPTMP_SCAN_OF_VISIT)
        for column in FPTMP_CHANGES:
            img_df[column] = pd.to_numeric(img_df[column], errors="coerce")
        measures = [column for column, _ in FPTMP_MEASURES.values()]
        img_df = img_df[
            img_df["Scan"].isin(scans)
            & img_df[SUBJECT].isin(infused_df[SUBJECT])
            & (
                img_df[FPTMP_CHANGES].notna().any(axis=1)
                | (_texts(img_df[FPTMP_NEW_LESIONS]) != "")
            )
        ].copy()

        # One form a scan: the earliest dated, then the first of its repeats
        img_df["Date"] = pd.to_datetime(img_df[EVENT_DATE], errors="coerce")
        img_df["Sequence"] = pd.to_numeric(img_df[FORM_SEQUENCE], errors="coerce")
        img_df["Form"] = (
            _texts(img_df[EVENT_GROUP_NAME])
            + "|"
            + _texts(img_df[EVENT_GROUP_LABEL])
            + "|"
            + _texts(img_df[FORM_SEQUENCE])
        )
        img_df = img_df.sort_values(["Date", "Sequence"], na_position="last")
        chosen_form = img_df.groupby([SUBJECT, "Scan"])["Form"].transform("first")
        img_df = img_df[img_df["Form"] == chosen_form]
        # The form's values repeat on each of its index lesions' rows
        found = img_df.groupby([SUBJECT, "Scan"])[measures].first().to_dict("index")
        rows = []
        for subject in infused_df[SUBJECT]:
            row = {SUBJECT: subject}
            for scan in scans:
                values = found.get((subject, scan), {})
                for header, (column, formatter) in FPTMP_MEASURES.items():
                    row[f"{scan} {header}"] = formatter(values.get(column, np.nan))
            rows.append(row)
        return pd.DataFrame(
            rows,
            columns=[SUBJECT]
            + [f"{scan} {header}" for scan in scans for header in FPTMP_MEASURES],
        )

    def export(self, output_dir, output_file_name):
        """Write the report's sheets to ``<output_dir>/<output_file_name>.xlsx``."""
        with pd.ExcelWriter(
            output_dir + "/" + output_file_name + ".xlsx", engine="xlsxwriter"
        ) as writer:
            formats = get_named_excel_formats(writer.book)
            bold_11_format = formats["bold_11_format"]
            bold_12_format = formats["bold_12_format"]
            bold_12_wrap_format = formats["bold_12_wrap_format"]
            bold_11_wrap_format = formats["bold_11_wrap_format"]
            normal_data_format = formats["normal_data_format"]

            # DSMB-Demo Stats Table
            worksheet1 = writer.book.add_worksheet("DSMB-Demo Stats Table")
            worksheet1.merge_range("B1:E1", "Overall Study Enrollment", bold_12_format)
            worksheet1.merge_range(
                "F1:I1", "Treatment Arm A Enrollment", bold_12_format
            )
            worksheet1.write(1, 0, "Status", bold_11_format)
            for i, status in enumerate(self.status_list):
                for j, (name, count) in enumerate(status.items()):
                    worksheet1.write(
                        1, 1 + j + i * 4, f"{name}\nN={count}", bold_11_wrap_format
                    )
            for title, first_row, labels, tables in (
                ("Legal Sex", 2, LEGAL_SEX_LABELS, self.legal_sex_list),
                ("Age at Consent", 7, STAT_LABELS, self.age_list),
                ("Race", 11, RACE_LABELS, self.race_list),
                ("Ethnicity", 21, ETHNICITY_LABELS, self.ethnicity_list),
            ):
                worksheet1.merge_range(
                    first_row, 0, first_row, 8, title, bold_11_format
                )
                for k, label in enumerate(labels):
                    worksheet1.write(first_row + 1 + k, 0, label, bold_11_format)
                for i, table in enumerate(tables):
                    _write_frame(
                        worksheet1, table, first_row + 1, 1 + i * 4, normal_data_format
                    )
            worksheet1.autofit()

            # DSMB-Enrollment Listing
            worksheet2 = writer.book.add_worksheet("DSMB-Enrollment Listing")
            for j, header in enumerate(ENROLLMENT_LISTING_COLUMNS):
                worksheet2.write(0, j, header, bold_11_format)
            _write_frame(
                worksheet2,
                self.enrollment_df[list(ENROLLMENT_LISTING_COLUMNS.values())],
                1,
                0,
                normal_data_format,
            )
            worksheet2.autofit()

            # DSMB-New Infusion Statistics
            worksheet3 = writer.book.add_worksheet("DSMB-New Infusion Statistics")
            worksheet3.merge_range("B1:D1", "Cells Infused", bold_12_wrap_format)
            worksheet3.merge_range(
                "E1:F1", "Transduction Efficiency", bold_12_wrap_format
            )
            worksheet3.merge_range("G1:H1", "CAR+/eDHFR+ Cells", bold_12_wrap_format)
            for col, header in enumerate(INFUSION_STATS_HEADERS, start=1):
                worksheet3.write(1, col, header, bold_12_wrap_format)
            worksheet3.merge_range(
                "A3:H3",
                f"Treatment Arm A (N={self.infusion_count})",
                bold_12_wrap_format,
            )
            for k, label in enumerate(STAT_LABELS):
                worksheet3.write(3 + k, 0, label, bold_11_format)
            for col, values in enumerate(self.infusion_stats_columns, start=1):
                if isinstance(values, str):  # A Met Target count spans the rows
                    worksheet3.merge_range(3, col, 5, col, values, normal_data_format)
                else:
                    for k, value in enumerate(values):
                        worksheet3.write(3 + k, col, value, normal_data_format)
            worksheet3.autofit()

            # DSMB-Infusion Listing: Day 0, and two rows below it Day 0-R
            worksheet4 = writer.book.add_worksheet("DSMB-Infusion Listing")
            day_0_rows = _formatted(self.infusion_df, DAY_0_COLUMNS)
            for col, header in enumerate(DAY_0_COLUMNS):
                if col < 4:
                    worksheet4.merge_range(0, col, 1, col, header, bold_12_wrap_format)
                else:
                    worksheet4.write(1, col, header, bold_12_wrap_format)
            worksheet4.merge_range("E1:I1", "Cells Infused", bold_12_wrap_format)
            worksheet4.merge_range(
                "J1:L1", "Transduction Efficiency", bold_12_wrap_format
            )
            _write_frame(worksheet4, day_0_rows, 2, 0, normal_data_format)

            # Where the mock-up has it below a one-row Day 0 table
            top = 2 + max(len(day_0_rows), 1) + 2
            for col, header in enumerate(DAY_0_R_COLUMNS):
                if col < 3:
                    worksheet4.merge_range(
                        top, col, top + 1, col, header, bold_12_wrap_format
                    )
                else:
                    worksheet4.write(top + 1, col, header, bold_12_wrap_format)
            worksheet4.merge_range(top, 3, top, 4, "Cells Infused", bold_12_wrap_format)
            worksheet4.merge_range(
                top, 5, top, 7, "Transduction Efficiency", bold_12_wrap_format
            )
            _write_frame(
                worksheet4,
                _formatted(self.retreatment_df, DAY_0_R_COLUMNS),
                top + 2,
                0,
                normal_data_format,
            )
            worksheet4.autofit()

            # The mock-up's header shading on the response and FP-TMP sheets
            shaded = {
                shade: writer.book.add_format(
                    {
                        "bg_color": color,
                        "valign": "vcenter",
                        "align": "center",
                        "font_name": "Calibri",
                        "border": 1,
                        "bold": True,
                        "text_wrap": True,
                        "font_size": 11,
                    }
                )
                for shade, color in HEADER_SHADES.items()
            }

            # DSMB-Response Stats: primary from the first row, then retreatment
            # two rows below it, in the mock-up's column widths
            worksheet5 = writer.book.add_worksheet("DSMB-Response Stats")
            for top, title, orr_heading, listing_df in (
                (
                    0,
                    "Treatment Arm A Subject Response",
                    "Overall Response Rate (ORR) at Month 3",
                    self.primary_response_df,
                ),
                (
                    18,
                    "Treatment Arm A Retreatment Subject Response",
                    "Overall Response Rate (ORR) at Month 3-R",
                    self.retreatment_response_df,
                ),
            ):
                worksheet5.merge_range(
                    top, 0, top, 3, f"{title} (N={len(listing_df)})", shaded["dark"]
                )
                worksheet5.merge_range(
                    top + 1, 0, top + 1, 1, "PET-Based Response", shaded["light"]
                )
                worksheet5.merge_range(
                    top + 1, 2, top + 1, 3, "CT-Based Response", shaded["light"]
                )
                for heading_row, heading, pet_column, ct_column in (
                    (top + 2, "Best Overall Response (BOR)", "Best PET", "Best CT"),
                    (top + 9, orr_heading, "PET ORR", "CT ORR"),
                ):
                    worksheet5.merge_range(
                        heading_row, 0, heading_row, 3, heading, shaded["medium"]
                    )
                    for col, column, ranks in (
                        (0, pet_column, PET_RANKS),
                        (2, ct_column, CT_RANKS),
                    ):
                        for k, response in enumerate(ranks):
                            worksheet5.write(
                                heading_row + 1 + k, col, response, bold_11_format
                            )
                        _write_frame(
                            worksheet5,
                            get_stats_percentage2(column, list(ranks), listing_df),
                            heading_row + 1,
                            col + 1,
                            normal_data_format,
                        )
            for col, width in enumerate(RESPONSE_STATS_WIDTHS):
                worksheet5.set_column(col, col, width)

            # FP-TMP: primary follow-up, and from column P retreatment
            worksheet6 = writer.book.add_worksheet("FP-TMP")
            for first_col, title, scans, table in (
                (
                    0,
                    "Treatment Arm A - Primary Follow-up",
                    PRIMARY_FPTMP_SCANS,
                    self.primary_fptmp_df,
                ),
                (
                    15,
                    "Treatment Arm A - Retreatment Follow-up",
                    RETREATMENT_FPTMP_SCANS,
                    self.retreatment_fptmp_df,
                ),
            ):
                last_col = first_col + len(FPTMP_MEASURES) * len(scans)
                worksheet6.merge_range(
                    0, first_col, 0, last_col, title, shaded["light"]
                )
                worksheet6.merge_range(
                    1, first_col, 2, first_col, "Subject ID", shaded["medium"]
                )
                for k, header in enumerate(scans.values()):
                    col = first_col + 1 + k * len(FPTMP_MEASURES)
                    worksheet6.merge_range(
                        1,
                        col,
                        1,
                        col + len(FPTMP_MEASURES) - 1,
                        header,
                        shaded["medium"],
                    )
                    for j, measure in enumerate(FPTMP_MEASURES):
                        worksheet6.write(2, col + j, measure, shaded["light"])
                _write_frame(worksheet6, table, 3, first_col, normal_data_format)
                # Narrow columns, so the long headers wrap as in the mock-up
                worksheet6.set_column(first_col, first_col, FPTMP_SUBJECT_WIDTH)
                for k in range(len(scans)):
                    for j, width in enumerate(FPTMP_MEASURE_WIDTHS):
                        col = first_col + 1 + k * len(FPTMP_MEASURES) + j
                        worksheet6.set_column(col, col, width)
            worksheet6.set_row(1, FPTMP_SCAN_ROW_HEIGHT)
            worksheet6.set_row(2, FPTMP_MEASURE_ROW_HEIGHT)

            # Response Listing: primary follow-up, and from column P retreatment
            worksheet7 = writer.book.add_worksheet("Response Listing")
            _write_response_listing(
                worksheet7,
                0,
                title="Treatment Arm A - Primary Follow-up",
                orr_heading="Overall Response/Month 3",
                best_labels=("Best PET-Based Response", "Best CT-Based Response"),
                extra_headers=["Retreatment\n(Y/N)", "Study Status"],
                frame=self.primary_response_df,
                title_format=shaded["medium"],
                header_format=shaded["light"],
                data_format=normal_data_format,
            )
            _write_response_listing(
                worksheet7,
                15,
                title="Treatment Arm A - Retreatment Follow-up",
                orr_heading="Overall Response/Month 3-R",
                best_labels=("PET-Based Response", "CT-Based Response"),
                extra_headers=["Study Status"],
                frame=self.retreatment_response_df,
                title_format=shaded["medium"],
                header_format=shaded["light"],
                data_format=normal_data_format,
            )
            worksheet7.autofit()

            # Current Status_Treated Subjects
            worksheet8 = writer.book.add_worksheet("Current Status_Treated Subjects")
            for col, header in enumerate(STATUS_COLUMNS):
                worksheet8.write(0, col, header, bold_11_wrap_format)
            _write_frame(
                worksheet8,
                self.status_df[list(STATUS_COLUMNS.values())],
                1,
                0,
                normal_data_format,
            )
            worksheet8.autofit()
