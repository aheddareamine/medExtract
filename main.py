from medextract.code import code_medications
from medextract.extract import extract_from_files
from medextract.generate import generate_discharge_texts


def main():
    print("Step 1 — generating synthetic discharge texts...")
    paths = generate_discharge_texts(n=10)
    print(f"Done. {len(paths)} files saved.\n")

    print("Step 2 — extracting medications...")
    extractions = extract_from_files(paths)
    total_meds = sum(len(meds) for meds in extractions.values())
    print(
        f"Done. {total_meds} medications extracted across {len(extractions)} documents.\n"
    )

    print("Step 3 — assigning ATC codes...")
    for medications in extractions.values():
        code_medications(medications)
    coded = sum(1 for meds in extractions.values() for m in meds if m.atc_code)
    print(f"Done. {coded}/{total_meds} medications matched to an ATC code.\n")


if __name__ == "__main__":
    main()
