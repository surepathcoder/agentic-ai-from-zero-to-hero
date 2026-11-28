"""Offline tests for the API tools, using httpx's MockTransport.

No network: each test supplies a fake server function.
"""

import httpx
import pytest
import shopper_agent


def use_fake_server(monkeypatch, handler):
    """Replace the shared HTTP client with one that calls `handler`."""
    client = httpx.Client(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(shopper_agent, "HTTP", client)


# region tests
def test_convert_price_uses_the_rate(monkeypatch):
    def server(request: httpx.Request) -> httpx.Response:
        assert request.url.params["symbols"] == "EUR"
        return httpx.Response(
            200, json={"date": "2026-11-27", "rates": {"EUR": 0.9}}
        )

    use_fake_server(monkeypatch, server)
    result = shopper_agent.convert_price.invoke(
        {"amount": 100, "to_currency": "eur"}
    )
    assert result["converted"] == 90.0
    assert result["rate_date"] == "2026-11-27"


def test_timeout_becomes_a_friendly_error(monkeypatch):
    def server(request):
        raise httpx.ReadTimeout("too slow", request=request)

    use_fake_server(monkeypatch, server)
    result = shopper_agent.get_weather.invoke({"city": "Toronto"})
    assert "timed out" in result["error"]


@pytest.mark.parametrize("code", ["EURO", "12", ""])
def test_bad_currency_codes_never_reach_the_api(monkeypatch, code):
    def server(request):
        raise AssertionError("The API should not be called")

    use_fake_server(monkeypatch, server)
    result = shopper_agent.convert_price.invoke(
        {"amount": 10, "to_currency": code}
    )
    assert "error" in result


def test_unknown_city(monkeypatch):
    use_fake_server(monkeypatch, lambda r: httpx.Response(200, json={}))
    result = shopper_agent.get_weather.invoke({"city": "Atlantis"})
    assert result == {"error": "Unknown city: Atlantis"}


# endregion
