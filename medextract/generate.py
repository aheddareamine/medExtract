import os
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

DATA_DIR = Path("data/synthetic")

SYSTEM_PROMPT = """You are a hospital physician writing discharge summaries.
Write realistic but entirely fictional patient discharge summaries in English.
Each summary must mention between 4 and 7 medications, each with a name, numeric dose, unit, and frequency.
Vary the conditions across summaries: include things like type 2 diabetes, hypertension, heart failure, pneumonia, and chronic pain.
Occasionally include edge cases: a medication mentioned without a dose, or a drug referenced twice under different names.
Keep each summary between 150 and 200 words. Write only the summary text, no titles or labels."""


def generate_discharge_texts(n: int = 10) -> list[Path]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    client = Groq(api_key=os.getenv("GROQ_API_KEY"))

    paths = []
    for i in range(n):
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Write discharge summary number {i + 1} for a different patient and condition than previous ones."},
            ],
            temperature=0.9,
        )
        text = response.choices[0].message.content
        path = DATA_DIR / f"discharge_{i + 1:02d}.txt"
        path.write_text(text, encoding="utf-8")
        paths.append(path)
        print(f"  generated {path.name}")

    return paths


if __name__ == "__main__":
    generate_discharge_texts(n=10)
