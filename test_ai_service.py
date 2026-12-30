import pytest

from ai_service import InvalidAIResponseError, validate_ai_response


def test_valid_ai_response():
    result = validate_ai_response(
        '{"response":"A suitable option.","recommended_product_ids":["P001"]}'
    )
    assert result.recommended_product_ids == ["P001"]


def test_invalid_ai_response():
    with pytest.raises(InvalidAIResponseError):
        validate_ai_response("not json")


def test_price_sanitization():
    result = validate_ai_response(
        '{"response":"It costs ₹19,999.","recommended_product_ids":[]}'
    )
    assert "₹" not in result.response
    assert "catalogue price" in result.response
