from pathlib import Path

import pandas as pd
from rapidfuzz import fuzz, process

from medextract.models import Medication

_df = pd.read_csv(Path("data/atc_reference.csv"))
_df["name_lower"] = _df["drug_name"].str.lower()
_NAME_TO_ATC = dict(zip(_df["name_lower"], _df["atc_code"]))
_DRUG_NAMES = _df["name_lower"].tolist()

MATCH_THRESHOLD = 80


def assign_atc_code(drug_name: str) -> str | None:
    match = process.extractOne(
        drug_name.lower().strip(),
        _DRUG_NAMES,
        scorer=fuzz.WRatio,
        score_cutoff=MATCH_THRESHOLD,
    )
    if match is None:
        return None
    return _NAME_TO_ATC[match[0]]


def code_medications(medications: list[Medication]) -> list[Medication]:
    for med in medications:
        med.atc_code = assign_atc_code(med.name)
    return medications
