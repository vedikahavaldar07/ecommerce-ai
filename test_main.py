from unittest.mock import AsyncMock
from fastapi.testclient import TestClient

import main
from ai_service import AIService
from schemas import AIResponse


client = TestClient(main.app)


def test_product_api():
    response = client.get("/api/products")
    assert response.status_code == 200
    assert len(response.json()) >= 15


def test_product_retrieval_and_unknown():
    assert client.get("/api/products/P001").status_code == 200
    assert client.get("/api/products/P999").status_code == 404


def test_categories_and_search_retrieval():
    assert "Electronics" in client.get("/api/categories").json()
    assert main._retrieve_products("available laptops")
    assert main._retrieve_products("which headphones are available")


def test_ai_endpoint_mocked(monkeypatch):
    monkeypatch.setattr(main.ai_service, "generate", AsyncMock(
        return_value=AIResponse(response="Nova X Pro is a suitable option.", recommended_product_ids=["P001"])
    ))
    response = client.post("/api/ai/chat", json={"message":"Suggest a smartphone under 20000"})
    assert response.status_code == 200
    assert response.json()["recommended_product_ids"] == ["P001"]
    assert response.json()["products"][0]["price"] == 18999


def test_unknown_product_request():
    response = client.post("/api/ai/chat", json={"message":"Find XYZ phone"})
    assert response.status_code == 200
    assert "not available" in response.json()["response"].lower()


def test_unrelated_question():
    response = client.post("/api/ai/chat", json={"message":"What is the capital of France?"})
    assert response.status_code == 200
    assert "only assist" in response.json()["response"].lower()


def test_empty_and_long_input():
    assert client.post("/api/ai/chat", json={"message":"   "}).status_code == 400
    assert client.post("/api/ai/chat", json={"message":"x" * 2001}).status_code == 422


def test_rate_limiting(monkeypatch):
    original = main.rate_limiter
    main.rate_limiter = main.InMemoryRateLimiter(1)
    try:
        assert client.post("/api/ai/chat", json={"message":"What is capital?"}).status_code == 200
        response = client.post("/api/ai/chat", json={"message":"What is capital?"})
        assert response.status_code == 429
    finally:
        main.rate_limiter = original


def test_missing_api_key():
    service = AIService(api_key="")
    try:
        service._call_gemini("test")
        assert False, "Missing API key should raise"
    except Exception as exc:
        assert exc.__class__.__name__ == "MissingAPIKeyError"
