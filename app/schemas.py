from typing import Literal

from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .chat_model import ACTIVE, STANDARD
from .profiles import DEFAULT_MODEL, ImageModel, ImageSize, resolve_settings


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Message(Input):
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1, max_length=6000)


class ChatRequest(Input):
    model: Literal["qwen2.5-1.5b", "qwen2.5-1.5b-abliterated"] = ACTIVE.id
    messages: list[Message] = Field(min_length=1, max_length=32)
    temperature: float = Field(default=0.7, ge=0, le=2)
    max_tokens: int = Field(default=384, ge=1, le=1024)
    stream: Literal[False] = False

    @model_validator(mode="after")
    def validate_history(self):
        # Older clients send the original ID for the single local chat slot.
        if self.model == STANDARD.id:
            self.model = ACTIVE.id
        if self.model != ACTIVE.id:
            raise ValueError(f"Only {ACTIVE.id} is loaded.")
        if sum(len(m.content) for m in self.messages) > 10000:
            raise ValueError("Conversation too long. Start a new chat.")
        return self


class ImageRequest(Input):
    model: ImageModel = DEFAULT_MODEL
    prompt: str = Field(min_length=1, max_length=600, pattern=r"^[^\x00]+$")
    size: ImageSize | None = None
    steps: int | None = Field(default=None, ge=1, le=25)
    seed: int | None = Field(default=None, ge=0, le=2147483647)
    n: Literal[1] = 1
    response_format: Literal["b64_json"] = "b64_json"

    @model_validator(mode="after")
    def apply_preset(self):
        self.size, self.steps = resolve_settings(self.model, self.size, self.steps)
        if "<lora:" in self.prompt.lower():
            raise ValueError("Choose an image preset instead of supplying LoRA tags.")
        return self


class ImageEdit(ImageRequest):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    source: bytes
    strength: float
    model_mask: bytes
    original: Image.Image
    alpha: Image.Image
    region: tuple[int, int, int, int]
    content: tuple[int, int, int, int]
