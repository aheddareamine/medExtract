from typing import Optional

from pydantic import BaseModel, Field


class Medication(BaseModel):
    name: str = Field(description="Drug name exactly as written in the text")
    dose: Optional[float] = Field(None, description="Numeric dose only, e.g. 500")
    unit: Optional[str] = Field(None, description="Unit of dose, e.g. mg, ml, mcg")
    frequency: Optional[str] = Field(
        None, description="How often, e.g. twice daily, once at bedtime"
    )
    atc_code: Optional[str] = Field(
        None, description="ATC code assigned in the coding step, not extracted"
    )


class ExtractionResult(BaseModel):
    medications: list[Medication]
