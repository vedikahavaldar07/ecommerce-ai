import json
import re
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError

if __package__:
    from .ai_service import (
        AIService, GeminiQuotaError, GeminiTimeoutError, GeminiUnavailableError,
        InvalidAIResponseError, MissingAPIKeyError, SHOPPING_ONLY, UNAVAILABLE,
    )
    from .config import settings
    from .rate_limiter import InMemoryRateLimiter
    from .schemas import ChatRequest, ChatResponse, Product
else:
    from ai_service import (
        AIService, GeminiQuotaError, GeminiTimeoutError, GeminiUnavailableError,
        InvalidAIResponseError, MissingAPIKeyError, SHOPPING_ONLY, UNAVAILABLE,
    )
    from config import settings
    from rate_limiter import InMemoryRateLimiter
    from schemas import ChatRequest, ChatResponse, Product


BASE_DIR = Path(__file__).resolve().parent
PRODUCTS_FILE = BASE_DIR / "products.json"
settings.validate()
PRODUCTS = [Product.model_validate(item) for item in json.loads(PRODUCTS_FILE.read_text(encoding="utf-8"))]
PRODUCT_MAP = {p.id: p for p in PRODUCTS}
rate_limiter = InMemoryRateLimiter(settings.max_requests_per_minute)
ai_service = AIService()

app = FastAPI(title="AI-Powered E-commerce API", version="1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _is_shopping_query(message: str) -> bool:
    words = _tokens(message)
    shopping = {
        "shop", "shopping", "product", "products", "price", "prices", "cheap",
        "cheapest", "available", "availability", "category", "categories",
        "compare", "comparison", "spec", "specs", "specification",
        "recommend", "suggest", "find", "show", "buy", "order", "delivery",
        "payment", "cart", "laptop", "phone", "smartphone", "headphone",
        "headphones", "camera", "watch", "shirt", "shoe", "shoes", "bag",
        "appliance", "electronics", "fashion", "accessories", "home",
        "return", "returns", "shipping", "warranty", "discount", "offer",
    }
    return bool(words & shopping) or any(p.name.lower() in message.lower() for p in PRODUCTS)


def _is_cheapest_query(message: str) -> bool:
    return bool(re.search(r"\b(cheapest|lowest price|minimum price)\b", message.lower()))


def _has_unknown_product_name(message: str) -> bool:
    common = {
        "Find", "Show", "Suggest", "Compare", "Which", "What", "Where",
        "Tell", "I", "Please", "Can", "Could", "Do", "Does", "Is", "Are",
    }
    known = {
        p.name for p in PRODUCTS
    } | {
        str(p.specifications.get("brand", "")) for p in PRODUCTS
    }
    known_lower = {item.lower() for item in known if item}
    for product in PRODUCTS:
        known_lower.update(_tokens(product.name))
    proper_nouns = re.findall(r"\b[A-Z][A-Za-z0-9-]*\b", message)
    return any(
        noun not in common and noun.lower() not in known_lower
        for noun in proper_nouns
    )


def _retrieve_products(message: str) -> list[Product]:
    query = message.lower()
    query_tokens = _tokens(query)
    scored: list[tuple[int, Product]] = []
    for product in PRODUCTS:
        searchable = " ".join([
            product.id, product.name, product.category, product.description,
            " ".join(product.specifications.values()),
        ]).lower()
        score = 0
        if product.category.lower() in query:
            score += 8
        if product.name.lower() in query:
            score += 12
        if product.id.lower() in query:
            score += 15
        score += len(query_tokens & _tokens(searchable)) * 2
        if "smartphone" in query and product.category.lower() == "electronics" and "phone" in searchable:
            score += 5
        if "headphone" in query and "headphone" in searchable:
            score += 8
        if "laptop" in query and "laptop" in searchable:
            score += 8
        if score:
            scored.append((score, product))
    scored.sort(key=lambda item: (-item[0], item[1].price))
    return [product for _, product in scored[:settings.max_products_per_request]]


@app.get("/")
def root():
    return {"name": "AI-Powered E-commerce API", "docs": "/docs", "health": "/api/health"}


@app.get("/api/products")
def list_products():
    return PRODUCTS


@app.get("/api/products/{product_id}")
def get_product(product_id: str):
    product = PRODUCT_MAP.get(product_id.upper())
    if not product:
        raise HTTPException(status_code=404, detail="Product not found.")
    return product


@app.get("/api/categories")
def categories():
    return sorted({p.category for p in PRODUCTS})


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "api_key_configured": bool(settings.gemini_api_key),
        "model": settings.gemini_model,
    }


@app.post("/api/ai/chat", response_model=ChatResponse)
async def ai_chat(request: Request, payload: ChatRequest):
    if not rate_limiter.allow(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Please wait one minute.")
    message = payload.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")
    if len(message) > settings.max_input_characters:
        raise HTTPException(status_code=400, detail="Message exceeds the configured character limit.")
    if not _is_shopping_query(message):
        return ChatResponse(response=SHOPPING_ONLY, recommended_product_ids=[], products=[])
    if _has_unknown_product_name(message):
        return ChatResponse(response=UNAVAILABLE, recommended_product_ids=[], products=[])
    relevant = _retrieve_products(message)
    if not relevant:
        return ChatResponse(response=UNAVAILABLE, recommended_product_ids=[], products=[])
    history = [item.model_dump() for item in payload.history[-5:]]
    try:
        ai = await ai_service.generate(message, [p.model_dump() for p in relevant], history)
    except MissingAPIKeyError as exc:
        raise HTTPException(status_code=503, detail="Gemini API key is missing or invalid.") from exc
    except GeminiQuotaError as exc:
        raise HTTPException(status_code=429, detail="Gemini quota exceeded. Please try later.") from exc
    except GeminiTimeoutError as exc:
        raise HTTPException(status_code=504, detail="Gemini request timed out.") from exc
    except GeminiUnavailableError as exc:
        raise HTTPException(status_code=503, detail="Gemini API unavailable.") from exc
    except InvalidAIResponseError as exc:
        raise HTTPException(status_code=502, detail="Invalid response from Gemini.") from exc
    valid_ids = []
    for pid in ai.recommended_product_ids:
        if pid in PRODUCT_MAP and pid not in valid_ids:
            valid_ids.append(pid)
    products = [PRODUCT_MAP[pid] for pid in valid_ids]
    response_text = ai.response
    if _is_cheapest_query(message) and relevant:
        cheapest = min(relevant, key=lambda p: p.price)
        valid_ids = [cheapest.id]
        products = [cheapest]
        response_text = (
            f"The cheapest matching product is {cheapest.name} "
            f"at ₹{cheapest.price:,.0f}."
        )
    return ChatResponse(
        response=response_text,
        recommended_product_ids=valid_ids,
        products=products,
    )


@app.exception_handler(ValidationError)
async def validation_error_handler(_, exc):
    return JSONResponse(status_code=422, content={"detail": "Invalid request input."})
