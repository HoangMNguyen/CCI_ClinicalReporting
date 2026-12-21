"""Study 27225's enrollment log.

One row per subject. Where a form can be entered more than once (a repeat
pre-screening, a re-screening, a repeat apheresis, a second Long-Term
Follow-Up or Retreatment initiation, a repeat End of Study), the log shows
the record with the latest date.
"""

import numpy as np
import pandas as pd
from dateutil.relativedelta import relativedelta

SUBJECT = "Subject"
EVENT_GROUP_LABEL = "Event Group Label"

# DM (Demographics)
DM_RACE = "Race (IG_NS_NA_DM1.CL_NS_YH_RACE_cl_NS_DMRACE1)"
DM_ETHNICITY = "Ethnicity (IG_NS_NA_DM1.CL_NS_NH_ETHNIC_cl_NS_DMETHNIC1)"
DM_SEX_AT_BIRTH = "Sex Assigned at Birth (IG_NS_NA_DM1.CL_NS_NH_BRTHSEX_cl_NS_DMSEX3)"
DM_LEGAL_SEX = "Legal Sex (IG_NS_NA_DM1.CL_NS_YH_SEX_cl_NS_DMSEX1)"
DM_DOB = "Date of Birth (IG_NS_NA_DM1.DT_NS_NH_BRTHDAT)"
DM_PRESCREENING_CONSENT_DATE = (
    "Pre-Screening Consent Date (IG_NS_NA_DM1.DT_NS_YH_RFICDAT)"
)

# DSDLA (Dose Level Assignment)
DSDLA_DOSE_LEVEL = (
    "Dose Level Assignment (IG_NS_NA_DSDLA1.CL_NS_YH_DLADOSELV_cl_NS_DOSELV1)"
)

# IE (Eligibility)
IE_MAIN_CONSENT_DATE = "Main Consent Date (IG_NS_NA_IE1.DT_NS_NH_MAINCDAT)"
IE_ELIGIBILITY_PI_DATE = "Date of Eligibility Confirmation by Physician-Investigator (IG_NS_NA_IE5.DT_NS_YH_ELIGPIDAT)"
IE_ELIGIBILITY_MONITOR_DATE = "Date of Completion of Monitoring Visit for Eligibility (IG_NS_NA_IE5.DT_NS_YH_ELIGMONDAT)"

# PRAPH (Apheresis)
PRAPH_APHERESIS_TYPE = "Apheresis Type (IG_NS_NA_PRAPH1.CL_NS_YH_APHTP_cl_NS_APHTP1)"
PRAPH_APHERESIS_DATE = "Apheresis Date (IG_NS_NA_PRAPH1.DT_NS_NH_APHDAT)"

# EXINF (TCR1188-ABC Cell Infusion)
EXINF_INFUSION_DATE = "Infusion Date (IG_NS_NA_EXINF1.DT_NS_NH_INFDAT)"
EXINF_TREATMENT_EVENT_GROUP = "Study Treatment"
EXINF_RETREATMENT_EVENT_GROUP = "Study Retreatment"

# EXCHMO (Lymphodepleting Chemotherapy)
EXCHMO_START_DATE = "Start Date (IG_NS_NA_EXCHMO2.DT_NS_NH_EXSTDAT)"
EXCHMO_RETREATMENT_EVENT_GROUP = "Retreatment Lymphodepleting Chemotherapy"
EXCHMO_REPEAT_RETREATMENT_EVENT_GROUP = (
    "Repeat Retreatment Lymphodepleting Chemotherapy"
)

# DSINITLF (Initiation of Long-Term Follow-Up)
DSINITLF_PHASE = "From which Phase is the Subject entering Long-Term Follow-Up? (IG_NS_NA_DSINITLF1.CL_NS_NH_PHASELTFU_cl_NS_PHASE1)"
DSINITLF_LAST_VISIT_PFU = "Last Study Visit Completed in Primary Follow-Up (IG_NS_NA_DSINITLF1.CL_NS_NH_LVCPFU_cl_YS_LVCPFU1)"
DSINITLF_PFU_END_DATE = (
    "End of Primary Follow-Up Date (IG_NS_NA_DSINITLF1.DT_NS_YH_INITLFPFUENDDAT)"
)
DSINITLF_LAST_VISIT_RETX = "Last Study Visit Completed in Retreatment (IG_NS_NA_DSINITLF1.CL_NS_NH_LVCRETX_cl_NS_LVCPFUR1)"
DSINITLF_RETX_END_DATE = (
    "End of Retreatment Date (IG_NS_NA_DSINITLF1.DT_NS_YH_RETXENDDAT)"
)

# DSINITRT (Initiation of Retreatment)
DSINITRT_LAST_VISIT_PFU = "Last Visit Completed in Primary Follow-Up (IG_NS_NA_DSINITRT1.CL_NS_NH_RELVCPFU_cl_YS_LVCPFU1)"
DSINITRT_PHASE = "From which Phase is the Subject entering Retreatment? (IG_NS_NA_DSINITRT1.CL_NS_NH_PHASER_cl_NS_PHASE2)"
DSINITRT_PFU_END_DATE = (
    "End of Primary Follow-Up Date (IG_NS_NA_DSINITRT1.DT_NS_YH_PFUENDDAT)"
)
DSINITRT_LTFU_END_DATE = (
    "End of Long-Term Follow-Up Date (IG_NS_NA_DSINITRT1.DT_NS_YH_LTFUENDDAT)"
)

# DSEOS (End of Study)
DSEOS_EOS_DATE = "End of Study Date (IG_NS_NA_DSEOS1.DT_NS_YH_EOSDAT)"

# The log's columns, in order.
SUBJECT_ID = "Subject ID#"
DOSE_LEVEL = "Assigned Dose Level"
AGE_AT_CONSENT = "Age at Consent"
PRESCREENING_CONSENT_DATE = "Pre-Screening Consent Date"
MAIN_CONSENT_DATE = "Main Consent Date"
ELIGIBILITY_PI_DATE = "Date Physician-Investigator Confirmed Eligibility"
ELIGIBILITY_MONITOR_DATE = "Date of Monitoring Visit for Eligibility"
APHERESIS_TYPE = "Apheresis Type (Fresh or Historical)"
APHERESIS_DATE = "Date of Apheresis Collection"
INFUSION_DATE = "Date of TCR1188-ABC Cell Infusion [Day 0]"
LAST_VISIT_PFU = "Last Study Visit Completed in Primary Follow-Up"
LTFU_DATE = "Initiation of LTFU Date"
RETX_DATE = "Initiation of Retx Date"
RETX_CHEMO_DATE = "Date of Initiation of Retx LD Chemo"
RETX_INFUSION_DATE = "Date of TCR1188-ABC Cell Retreatment Infusion [Day 0]"
LAST_VISIT_RETX = "Last Study Visit Completed in Retreatment"
RETX_LTFU_DATE = "Initiation of Retreatment LTFU Date"
EOS_DATE = "End of Study Date"

COLUMNS = [
    SUBJECT_ID,
    DOSE_LEVEL,
    "Race",
    "Ethnicity",
    "Sex Assigned at Birth",
    "Legal Sex",
    AGE_AT_CONSENT,
    PRESCREENING_CONSENT_DATE,
    MAIN_CONSENT_DATE,
    ELIGIBILITY_PI_DATE,
    ELIGIBILITY_MONITOR_DATE,
    APHERESIS_TYPE,
    APHERESIS_DATE,
    INFUSION_DATE,
    LAST_VISIT_PFU,
    LTFU_DATE,
    RETX_DATE,
    RETX_CHEMO_DATE,
    RETX_INFUSION_DATE,
    LAST_VISIT_RETX,
    RETX_LTFU_DATE,
    EOS_DATE,
]
DATE_COLUMNS = [
    PRESCREENING_CONSENT_DATE,
    MAIN_CONSENT_DATE,
    ELIGIBILITY_PI_DATE,
    ELIGIBILITY_MONITOR_DATE,
    APHERESIS_DATE,
    INFUSION_DATE,
    LTFU_DATE,
    RETX_DATE,
    RETX_CHEMO_DATE,
    RETX_INFUSION_DATE,
    RETX_LTFU_DATE,
    EOS_DATE,
]

_PHASE = "Phase entering Retreatment"
_RETX_LAST_VISIT_PFU = "Last Visit Completed in Primary Follow-Up (Retreatment)"
_DOB = "Date of Birth"


def _latest(form, date_column, columns):
    """One row per subject from *form*: the one with the latest *date_column*.

    *columns* maps the form's columns to the log's names; *date_column* is
    one of them and comes back as dates. A record without a date is only
    used when the subject has no dated one.
    """
    rows = form[[SUBJECT, *columns]].rename(columns=columns)
    rows[columns[date_column]] = pd.to_datetime(
        rows[columns[date_column]], errors="coerce"
    )
    return rows.sort_values(
        [SUBJECT, columns[date_column]], na_position="first"
    ).drop_duplicates(subset=[SUBJECT], keep="last")


def _in_event_group(form, *labels):
    return form[form[EVENT_GROUP_LABEL].isin(labels)]


def _retreatment_chemo_start(chemo):
    """Each subject's first retreatment chemotherapy start date.

    A subject with dated Repeat Retreatment Lymphodepleting Chemotherapy
    rows gets the first of those instead.
    """
    rows = _in_event_group(
        chemo, EXCHMO_RETREATMENT_EVENT_GROUP, EXCHMO_REPEAT_RETREATMENT_EVENT_GROUP
    )[[SUBJECT, EVENT_GROUP_LABEL, EXCHMO_START_DATE]].copy()
    rows[RETX_CHEMO_DATE] = pd.to_datetime(rows[EXCHMO_START_DATE], errors="coerce")
    rows = rows.dropna(subset=[RETX_CHEMO_DATE])
    rows["Repeat"] = rows[EVENT_GROUP_LABEL] == EXCHMO_REPEAT_RETREATMENT_EVENT_GROUP
    rows = rows.sort_values(
        [SUBJECT, "Repeat", RETX_CHEMO_DATE], ascending=[True, False, True]
    ).drop_duplicates(subset=[SUBJECT])
    return rows[[SUBJECT, RETX_CHEMO_DATE]]


def _age(row):
    consent = row[PRESCREENING_CONSENT_DATE]
    if pd.isna(consent):
        consent = row[MAIN_CONSENT_DATE]
    if pd.isna(consent) or pd.isna(row[_DOB]):
        return np.nan
    return relativedelta(consent, row[_DOB]).years


def EnrollmentLog27225(final_data):
    def form(name):
        data = final_data.get(name)
        return None if data is None or data.empty else data

    demographics = form("DM")
    if demographics is None:
        return pd.DataFrame(columns=COLUMNS)

    log = _latest(
        demographics,
        DM_PRESCREENING_CONSENT_DATE,
        {
            DM_RACE: "Race",
            DM_ETHNICITY: "Ethnicity",
            DM_SEX_AT_BIRTH: "Sex Assigned at Birth",
            DM_LEGAL_SEX: "Legal Sex",
            DM_DOB: _DOB,
            DM_PRESCREENING_CONSENT_DATE: PRESCREENING_CONSENT_DATE,
        },
    )
    log[_DOB] = pd.to_datetime(log[_DOB], errors="coerce")

    def add(rows):
        nonlocal log
        log = pd.merge(log, rows, on=SUBJECT, how="left")

    if (dose_level := form("DSDLA")) is not None:
        add(
            dose_level[[SUBJECT, DSDLA_DOSE_LEVEL]]
            .rename(columns={DSDLA_DOSE_LEVEL: DOSE_LEVEL})
            .drop_duplicates(subset=[SUBJECT], keep="last")
        )

    if (eligibility := form("IE")) is not None:
        add(
            _latest(
                eligibility,
                IE_MAIN_CONSENT_DATE,
                {
                    IE_MAIN_CONSENT_DATE: MAIN_CONSENT_DATE,
                    IE_ELIGIBILITY_PI_DATE: ELIGIBILITY_PI_DATE,
                    IE_ELIGIBILITY_MONITOR_DATE: ELIGIBILITY_MONITOR_DATE,
                },
            )
        )

    if (apheresis := form("PRAPH")) is not None:
        add(
            _latest(
                apheresis,
                PRAPH_APHERESIS_DATE,
                {
                    PRAPH_APHERESIS_TYPE: APHERESIS_TYPE,
                    PRAPH_APHERESIS_DATE: APHERESIS_DATE,
                },
            )
        )

    if (infusion := form("EXINF")) is not None:
        add(
            _latest(
                _in_event_group(infusion, EXINF_TREATMENT_EVENT_GROUP),
                EXINF_INFUSION_DATE,
                {EXINF_INFUSION_DATE: INFUSION_DATE},
            )
        )
        add(
            _latest(
                _in_event_group(infusion, EXINF_RETREATMENT_EVENT_GROUP),
                EXINF_INFUSION_DATE,
                {EXINF_INFUSION_DATE: RETX_INFUSION_DATE},
            )
        )

    if (ltfu := form("DSINITLF")) is not None:
        from_retreatment = ltfu[DSINITLF_PHASE] == "Retreatment"
        add(
            _latest(
                ltfu[~from_retreatment],
                DSINITLF_PFU_END_DATE,
                {
                    DSINITLF_LAST_VISIT_PFU: LAST_VISIT_PFU,
                    DSINITLF_PFU_END_DATE: LTFU_DATE,
                },
            )
        )
        add(
            _latest(
                ltfu[from_retreatment],
                DSINITLF_RETX_END_DATE,
                {
                    DSINITLF_LAST_VISIT_RETX: LAST_VISIT_RETX,
                    DSINITLF_RETX_END_DATE: RETX_LTFU_DATE,
                },
            )
        )

    if (retreatment := form("DSINITRT")) is not None:
        # Retreatment starts when the phase the subject comes from ends.
        retreatment = retreatment.copy()
        retreatment[DSINITRT_PFU_END_DATE] = pd.to_datetime(
            retreatment[DSINITRT_PFU_END_DATE], errors="coerce"
        ).fillna(pd.to_datetime(retreatment[DSINITRT_LTFU_END_DATE], errors="coerce"))
        add(
            _latest(
                retreatment,
                DSINITRT_PFU_END_DATE,
                {
                    DSINITRT_PHASE: _PHASE,
                    DSINITRT_LAST_VISIT_PFU: _RETX_LAST_VISIT_PFU,
                    DSINITRT_PFU_END_DATE: RETX_DATE,
                },
            )
        )

    if (chemo := form("EXCHMO")) is not None:
        add(_retreatment_chemo_start(chemo))

    if (end_of_study := form("DSEOS")) is not None:
        add(_latest(end_of_study, DSEOS_EOS_DATE, {DSEOS_EOS_DATE: EOS_DATE}))

    log = log.sort_values(SUBJECT).rename(columns={SUBJECT: SUBJECT_ID})
    for column in [*COLUMNS, _PHASE, _RETX_LAST_VISIT_PFU]:
        if column not in log.columns:
            log[column] = pd.NaT if column in DATE_COLUMNS else np.nan

    log[AGE_AT_CONSENT] = log.apply(_age, axis=1).astype("float64")
    # A subject who went from Primary Follow-Up to Retreatment has the last
    # Primary Follow-Up visit on the Retreatment form, and no Long-Term
    # Follow-Up to start before it.
    log[LAST_VISIT_PFU] = log[LAST_VISIT_PFU].fillna(log[_RETX_LAST_VISIT_PFU])
    for column in DATE_COLUMNS:
        log[column] = (
            pd.to_datetime(log[column]).dt.strftime("%m/%d/%Y").astype("object")
        )
    log.loc[(log[_PHASE] == "Primary Follow-Up") & log[LTFU_DATE].isna(), LTFU_DATE] = (
        "N/A"
    )

    return log[COLUMNS].reset_index(drop=True)
