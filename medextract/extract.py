import os
from pathlib import Path

import instructor
from dotenv import load_dotenv
from groq import Groq

from medextract.models import ExtractionResult, Medication

load_dotenv()

SYSTEM_PROMPT = """You are a clinical pharmacist reviewing hospital discharge summaries.
Extract every medication mentioned in the text.
For each medication, capture:
- name: the drug name exactly as written in the text
- dose: the numeric value only (e.g. 500, not "500 mg")
- unit: the unit of the dose (e.g. mg, ml, mcg, units)
- frequency: how often it is taken (e.g. once daily, twice daily, every 8 hours)

If a field is not mentioned for a medication, leave it null.
Do not infer or guess values that are not explicitly stated in the text.
Include every medication, even if dose or frequency is missing."""


def extract_medications(text: str) -> list[Medication]:
    client = instructor.from_groq(Groq(api_key=os.getenv("GROQ_API_KEY")))
    result = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": text},
        ],
        response_model=ExtractionResult,
    )
    return result.medications


def extract_from_files(paths: list[Path]) -> dict[str, list[Medication]]:
    results = {}
    for path in paths:
        text = path.read_text(encoding="utf-8")
        try:
            medications = extract_medications(text)
        except Exception as e:
            print(f"  warning: {path.name} failed — {e}")
            medications = []
        results[path.stem] = medications
        print(f"  {path.name}: {len(medications)} medications extracted")
    return results
