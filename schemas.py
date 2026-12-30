from pydantic import BaseModel, Field
from typing import Literal


class Specifications(BaseModel):
    brand: str
    model: str
    storage: str | None = None
    ram: str | None = None
    display: str | None = None
    battery: str | None = None
    processor: str | None = None
    camera: str | None = None
    connectivity: str | None = None
    size: str | None = None
    material: str | None = None
    capacity: str | None = None
    power: str | None = None
    type: str | None = None
    warranty: str | None = None
    compatibility: str | None = None
    noise_cancellation: str | None = None
    features: str | None = None


class Product(BaseModel):
    id: str
    name: str
    category: str
    price: float
    description: str
    specifications: dict[str, str]
    availability: bool
    image_url: str


class HistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: list[HistoryMessage] = Field(default_factory=list, max_length=5)


class AIResponse(BaseModel):
    response: str
    recommended_product_ids: list[str]


class ChatResponse(BaseModel):
    response: str
    recommended_product_ids: list[str]
    products: list[Product]
