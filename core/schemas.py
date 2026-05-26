from __future__ import annotations
from typing import List, Literal, Optional
from pydantic import BaseModel, HttpUrl, Field

class RawCatalogItem(BaseModel):
    entity_id: str
    name: str
    link: HttpUrl
    scraped_at: str

    job_levels: List[str] = Field(default_factory=list)
    languages: List[str] = Field(default_factory=list)
    duration: str = ""
    status: str = "ok"

    remote: Optional[str] = None
    adaptive: Optional[str] = None
    description: str = ""

    keys: List[str] = Field(default_factory=list)

class Assessment(BaseModel):
    # Normalized internal record used at runtime
    entity_id: str
    name: str
    url: HttpUrl

    description: str
    keys: List[str]
    job_levels: List[str]
    languages: List[str]
    duration: str
    remote: Optional[str] = None
    adaptive: Optional[str] = None

    # derived
    test_type: str
    doc_text: str  # concatenated text for retrieval grounding