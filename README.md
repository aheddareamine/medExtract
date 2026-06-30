# MedExtract — Handoff Document

## What This Project Does

A pipeline that reads synthetic hospital discharge summaries and produces structured,
standards-compliant medication data. Five stages in sequence:

1. Generate synthetic discharge texts with an LLM
2. Extract medications (name, dose, unit, frequency) from each text using structured LLM output
3. Assign each medication its WHO ATC code via fuzzy string matching
4. Wrap each coded medication into a valid FHIR MedicationStatement resource
5. Store everything in SQLite and print a metrics report

No real patient data is used anywhere.

---

## Project Structure

```
medExtract/
├── medextract/
│   ├── __init__.py          empty — makes the folder an importable package
│   ├── models.py            shared Pydantic data models
│   ├── generate.py          Step 1 — text generation          [done]
│   ├── extract.py           Step 2 — medication extraction    [done]
│   ├── code.py              Step 3 — ATC coding               [done]
│   ├── fhir_build.py        Step 4 — FHIR resource builder    [to build]
│   ├── db.py                Step 5 — SQLite persistence       [to build]
│   └── report.py            Step 6 — metrics report           [to build]
├── data/
│   ├── synthetic/           .txt files generated at runtime
│   └── atc_reference.csv    drug name → ATC code lookup table
├── main.py                  pipeline entry point
├── requirements.txt
├── .env                     GROQ_API_KEY=... (not committed)
└── .gitignore
```

---

## Dependencies

```
instructor      structured LLM output (forces the model to fill a Pydantic schema)
pydantic        data validation and schema definition
rapidfuzz       fuzzy string matching
fhir-resources  Python classes for FHIR resource types
pandas          reads the ATC reference CSV
groq            Groq LLM API client
python-dotenv   loads .env into environment variables
```

Install: `pip install -r requirements.txt`
API key: create `.env` with `GROQ_API_KEY=your_key_here` (get it free at console.groq.com)

---

## Implemented Modules

### `models.py`
Defines two classes used everywhere in the pipeline:
- `Medication` — fields: `name (str)`, `dose (float|None)`, `unit (str|None)`,
  `frequency (str|None)`, `atc_code (str|None)`
- `ExtractionResult` — wrapper containing `medications: list[Medication]`, used as the
  LLM response type

### `generate.py`
**Input:** `n` (int, number of documents to generate)
**Output:** `list[Path]` — paths to saved `.txt` files in `data/synthetic/`

Calls the Groq API to produce `n` fictional discharge summaries, each with 4–7 medications.
Saves them to disk for reproducible pipeline runs.

### `extract.py`
**Input:** `list[Path]` (discharge text files)
**Output:** `dict[str, list[Medication]]` — document id mapped to extracted medications

Uses `instructor` to wrap the Groq call with `response_model=ExtractionResult`. The LLM
is forced to return structured JSON matching the schema instead of freeform text. Failed
documents are logged as warnings and produce an empty list rather than aborting the batch.

### `code.py`
**Input:** `list[Medication]` (from extract step)
**Output:** same list, with `atc_code` filled in on each object

Loads `data/atc_reference.csv` once at import time. For each medication name, runs fuzzy
matching against the reference using `rapidfuzz.fuzz.WRatio` with a score threshold of 80.
Sets `med.atc_code = None` when no match clears the threshold.

### `main.py` (current state)
```python
paths = generate_discharge_texts(n=10)
extractions = extract_from_files(paths)
for meds in extractions.values():
    code_medications(meds)
# steps 4, 5, 6 to be added here
```

---

## What Needs to Be Built

---

### Step 4 — `medextract/fhir_build.py`

**What it produces:** a plain `dict` (JSON-serializable) representing a valid FHIR
MedicationStatement for one medication.

**Function signature:**
```python
def build_medication_statement(med: Medication, patient_id: str) -> dict:
```

**Implementation steps:**
1. Import from `fhir.resources.medicationstatement`, `fhir.resources.codeableconcept`,
   `fhir.resources.coding`, `fhir.resources.dosage`, `fhir.resources.quantity`
2. Build a `Coding` with `system="http://www.whocc.no/atc"` and `code=med.atc_code`
   (only if `med.atc_code` is not None)
3. Build a `CodeableConcept` with `coding=[...]` and `text=med.name`
4. Build a `Quantity` with `value=med.dose` and `unit=med.unit`
   (only if `med.dose` is not None)
5. Build a `Dosage` with `text=med.frequency` and `doseAndRate` containing the quantity
6. Instantiate `MedicationStatement` with:
   - `status="active"`
   - `subject={"reference": f"Patient/{patient_id}"}`
   - `medicationCodeableConcept=...`
   - `dosage=[...]`
7. Return `json.loads(statement.model_dump_json())`

**Concepts to learn:**
- What FHIR is and what a MedicationStatement represents
- The CodeableConcept pattern — `coding` array (system + code) plus `text` fallback
- ATC coding system URI: `http://www.whocc.no/atc`
- How `fhir-resources` works: Pydantic-based classes, `.model_dump_json()` for serialisation
- Why nullable fields must be guarded before building sub-objects

**Wire into `main.py`:**
```python
from medextract.fhir_build import build_medication_statement

fhir_results = {}
for doc_id, medications in extractions.items():
    fhir_results[doc_id] = [
        build_medication_statement(med, patient_id=doc_id) for med in medications
    ]
```

---

### Step 5 — `medextract/db.py`

**What it produces:** a SQLite database file `medextract.db` with two tables and query
helpers used by the report.

**Functions to implement:**
```python
def init_db(db_path: str = "medextract.db") -> sqlite3.Connection
def store_results(conn, doc_id: str, medications: list[Medication], fhir_statements: list[dict]) -> None
def get_stats(conn) -> dict
```

**Schema:**
```sql
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    processed_at TEXT
);

CREATE TABLE IF NOT EXISTS medications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id TEXT REFERENCES documents(id),
    name TEXT,
    dose REAL,
    unit TEXT,
    frequency TEXT,
    atc_code TEXT,
    fhir_json TEXT
);
```

**Implementation steps:**
1. `init_db` — `sqlite3.connect(db_path)`, execute both `CREATE TABLE` statements, commit,
   return the connection
2. `store_results` — insert one row into `documents`, then for each medication insert a row
   into `medications`; use `med.model_dump()` for field values; store the FHIR dict as
   `json.dumps(fhir_statement)` in the `fhir_json` column
3. `get_stats` — run a single query with aggregate counts:
   total docs, total meds, meds with non-null `atc_code`, meds with non-null `fhir_json`

**Concepts to learn:**
- `sqlite3` module: `connect`, `cursor`, `execute`, `commit`, `fetchone`, `fetchall`
- `CREATE TABLE IF NOT EXISTS`, `INSERT INTO`, `AUTOINCREMENT`
- SQL aggregates: `COUNT(*)` and `COUNT(CASE WHEN col IS NOT NULL THEN 1 END)`
- `Medication.model_dump()` → dict for clean insertion
- JSON-in-SQL pattern: storing serialised JSON as a TEXT column

**Wire into `main.py`:**
```python
from medextract.db import init_db, store_results

conn = init_db()
for doc_id, medications in extractions.items():
    store_results(conn, doc_id, medications, fhir_results[doc_id])
conn.close()
```

---

### Step 6 — `medextract/report.py`

**What it produces:** a formatted summary printed to stdout.

**Function to implement:**
```python
def print_report(db_path: str = "medextract.db") -> None
```

**Expected output:**
```
===== MedExtract Pipeline Report =====
Documents processed :  10
Medications found   :  52
ATC match rate      :  44 / 52  (84.6%)
FHIR validity rate  :  41 / 52  (78.8%)
=======================================
```

**Implementation steps:**
1. Open a connection, call `get_stats(conn)` from `db.py`
2. Compute rates: `atc_coded / total_meds`, `fhir_valid / total_meds`
3. Print with f-strings; use `:.1%` for percentages

**Concepts to learn:**
- Reading from SQLite with aggregate queries
- f-string formatting: `:.1%` for percentage, `:<20` or `:>5` for alignment

**Wire into `main.py`:**
```python
from medextract.report import print_report

print_report()
```

---

### Step 7 (optional) — `app.py` with Streamlit

**What it produces:** a local web UI where a user pastes a discharge text and sees the
extracted, coded medications in a table.

**Implementation steps:**
1. `pip install streamlit`
2. `st.text_area` for input, `st.button` to run
3. On click: call `extract_medications` → `code_medications` → `build_medication_statement`
4. Show results with `st.dataframe`; show raw FHIR JSON with `st.json`
5. Run with `streamlit run app.py`

**Concepts to learn:**
- Streamlit's execution model: the entire script reruns on every user interaction
- `st.session_state` for keeping data between reruns
- `st.spinner` for showing a loading indicator during API calls

---

## Complete `main.py` (target state)

```python
from medextract.code import code_medications
from medextract.db import init_db, store_results
from medextract.extract import extract_from_files
from medextract.fhir_build import build_medication_statement
from medextract.generate import generate_discharge_texts
from medextract.report import print_report


def main():
    print("Step 1 — generating discharge texts...")
    paths = generate_discharge_texts(n=10)

    print("Step 2 — extracting medications...")
    extractions = extract_from_files(paths)

    print("Step 3 — assigning ATC codes...")
    for meds in extractions.values():
        code_medications(meds)

    print("Step 4 — building FHIR resources...")
    fhir_results = {
        doc_id: [build_medication_statement(med, doc_id) for med in meds]
        for doc_id, meds in extractions.items()
    }

    print("Step 5 — storing to database...")
    conn = init_db()
    for doc_id, meds in extractions.items():
        store_results(conn, doc_id, meds, fhir_results[doc_id])
    conn.close()

    print("Step 6 — report")
    print_report()


if __name__ == "__main__":
    main()
```

---

## Data Flow

```
list[Path]                  ← generate_discharge_texts()
  ↓
dict[str, list[Medication]] ← extract_from_files()          name/dose/unit/frequency set
  ↓
dict[str, list[Medication]] ← code_medications()            atc_code filled in place
  ↓
dict[str, list[dict]]       ← build_medication_statement()  FHIR JSON per medication
  ↓
medextract.db               ← store_results()               persisted to SQLite
  ↓
stdout                      ← print_report()                metrics summary
```

---

## Possible Extensions

- Replace hand-curated CSV with the full WHO ATC index or RxNorm for broader coverage
- Async Groq calls to process documents in parallel
- Export a FHIR Bundle JSON for submission to a real FHIR server
- FastAPI wrapper so the pipeline is callable as a REST endpoint
- Gold-standard test set with precision/recall evaluation of the extraction step
- Structured logging (Python `logging` module) instead of `print`
- Store the fuzzy match confidence score alongside each ATC code
