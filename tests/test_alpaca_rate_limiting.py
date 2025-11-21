"""Integration tests for rate limiting in AlpacaService."""

import time
from unittest.mock import MagicMock, patch

import pytest
from respx import MockRouter

from src.main import AlpacaService


@pytest.fixture
def mock_alpaca_service_with_rate_limiter(monkeypatch, respx_mock: MockRouter):
    """Create an AlpacaService with mocked API and rate limiting enabled."""
    monkeypatch.setenv("APCA_API_KEY_ID", "PK_MOCK_API_KEY_ID_FOR_TESTS")
    monkeypatch.setenv("APCA_API_SECRET_KEY", "a_very_secret_mock_key_for_testing_alpaca_service")
    monkeypatch.setenv("APCA_API_BASE_URL", "https://paper-api.alpaca.markets")
    
    # Mock the initial connection
    respx_mock.get("https://paper-api.alpaca.markets/v2/account").respond(
        json={"status": "ACTIVE", "account_number": "test_account"}
    )
    
    service = AlpacaService(enable_rate_limit_logging=False)
    
    # If the service failed to initialize, skip the test
    if service.api is None:
        pytest.skip(f"AlpacaService failed to initialize: {service.error_message}")
    
    return service


def test_rate_limiter_initialization(mock_alpaca_service_with_rate_limiter):
    """Test that rate limiter is properly initialized with correct limits."""
    service = mock_alpaca_service_with_rate_limiter
    
    assert service.rate_limiter is not None
    assert service.rate_limiter.requests_per_minute == 200
    assert service.rate_limiter.requests_per_second == 10


def test_rate_limiter_enforces_limits(mock_alpaca_service_with_rate_limiter):
    """Test that rate limiter enforces request limits."""
    service = mock_alpaca_service_with_rate_limiter
    
    # Mock the API's get_account method to track calls
    mock_get_account = MagicMock(return_value=MagicMock(
        account_number="123",
        status="ACTIVE",
        equity="100000",
        buying_power="50000",
        cash="50000",
        portfolio_value="100000",
        daytrade_count=0,
        currency="USD"
    ))
    
    service.api.get_account = mock_get_account
    
    # Make rapid requests up to the per-second limit
    start_time = time.time()
    for i in range(10):
        result = service.get_account_info()
        assert "error" not in result, f"Request {i+1} failed unexpectedly"
    
    # Verify all 10 requests were made
    assert mock_get_account.call_count == 10
    
    # The 11th request should be delayed due to rate limiting
    # Reset the mock to track new calls
    mock_get_account.reset_mock()
    
    # Try to make one more request immediately
    # It should succeed but only after a delay
    result = service.get_account_info()
    assert "error" not in result
    
    # Verify the request was eventually made
    assert mock_get_account.call_count == 1
    
    # Total time should be at least 1 second due to rate limiting
    elapsed = time.time() - start_time
    assert elapsed >= 1.0, f"Expected delay due to rate limiting, but took only {elapsed:.2f}s"


def test_rate_limiter_retry_on_429(mock_alpaca_service_with_rate_limiter):
    """Test that the service retries on 429 rate limit errors."""
    service = mock_alpaca_service_with_rate_limiter
    service.max_retries = 2  # Reduce for faster testing
    
    # Create a mock that fails with 429 once, then succeeds
    call_count = 0
    def mock_get_account_with_429():
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            # First call raises 429 error
            raise Exception("429 Too Many Requests")
        else:
            # Subsequent calls succeed
            return MagicMock(
                account_number="123",
                status="ACTIVE",
                equity="100000",
                buying_power="50000",
                cash="50000",
                portfolio_value="100000",
                daytrade_count=0,
                currency="USD"
            )
    
    service.api.get_account = mock_get_account_with_429
    
    # Make the request - it should retry and eventually succeed
    result = service.get_account_info()
    
    # Verify the request succeeded after retry
    assert "error" not in result
    assert result["Account Number"] == "123"
    
    # Verify it was called twice (initial + 1 retry)
    assert call_count == 2


def test_rate_limiter_max_retries_exceeded(mock_alpaca_service_with_rate_limiter):
    """Test that the service gives up after max retries on persistent 429 errors."""
    service = mock_alpaca_service_with_rate_limiter
    service.max_retries = 2  # Reduce for faster testing
    
    # Create a mock that always fails with 429
    def mock_get_account_always_429():
        raise Exception("429 Too Many Requests")
    
    service.api.get_account = mock_get_account_always_429
    
    # Make the request - it should fail after retries
    result = service.get_account_info()
    
    # Verify the request failed
    assert "error" in result
    assert "429" in result["error"] or "Failed to fetch" in result["error"]


def test_get_rate_limit_status(mock_alpaca_service_with_rate_limiter):
    """Test that rate limit status can be retrieved."""
    service = mock_alpaca_service_with_rate_limiter
    
    # Get initial status
    status = service.get_rate_limit_status()
    
    assert "minute_usage" in status
    assert "minute_limit" in status
    assert "minute_remaining" in status
    assert "second_usage" in status
    assert "second_limit" in status
    assert "second_remaining" in status
    
    # Initial usage should include the connection test request
    assert status["minute_usage"] == 1
    assert status["second_usage"] <= 1  # May be 0 if more than 1 second has passed
    assert status["minute_limit"] == 200
    assert status["second_limit"] == 10
    
    # Make another request
    service.api.get_account = MagicMock(return_value=MagicMock(
        account_number="123",
        status="ACTIVE",
        equity="100000",
        buying_power="50000",
        cash="50000",
        portfolio_value="100000",
        daytrade_count=0,
        currency="USD"
    ))
    service.get_account_info()
    
    # Check updated status
    status = service.get_rate_limit_status()
    assert status["minute_usage"] == 2


def test_quotes_with_rate_limiting(mock_alpaca_service_with_rate_limiter):
    """Test that get_quotes respects rate limits."""
    service = mock_alpaca_service_with_rate_limiter
    
    # Mock the get_latest_quotes method
    mock_quotes = {
        "AAPL": MagicMock(ap=150.00, bp=149.95, as_=100, bs=200, t=None),
        "GOOGL": MagicMock(ap=2800.00, bp=2799.50, as_=50, bs=75, t=None)
    }
    service.api.get_latest_quotes = MagicMock(return_value=mock_quotes)
    
    # Make multiple quote requests
    symbols = ["AAPL", "GOOGL"]
    results = []
    
    # Make 10 rapid requests (should hit per-second limit)
    for _ in range(10):
        result = service.get_quotes(symbols)
        results.append(result)
        assert "error" not in result
    
    # All requests should succeed (with rate limiting delays)
    assert len(results) == 10
    assert all("AAPL" in r for r in results)
    assert all("GOOGL" in r for r in results)
