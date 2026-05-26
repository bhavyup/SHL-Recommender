from __future__ import annotations
from typing import List, Literal
from pydantic import BaseModel, HttpUrl, Field

class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1)

class ChatRequest(BaseModel):
    messages: List[Message] = Field(min_length=1)

class RecommendationItem(BaseModel):
    name: str
    url: HttpUrl
    test_type: str  # keep as string (e.g., "K","P","S"...)

class ChatResponse(BaseModel):
    reply: str
    recommendations: List[RecommendationItem]
    end_of_conversation: bool