from typing import Literal

from pydantic import BaseModel, Field


class GenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=2000)
    output_type: Literal["text", "image", "audio", "video"] = "image"
