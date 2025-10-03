import pytest
from unittest.mock import MagicMock, patch
from dotenv import load_dotenv, find_dotenv

# Load .env file before importing AlpacaService.
load_dotenv(find_dotenv(), override=True)

from src.main import AlpacaService
from alpaca_trade_api.entity import Account, Quote

@pytest.fixture
def mock_valid_api_credentials(monkeypatch):
    """Sets valid mock API credentials as environment variables."""
    monkeypatch.setenv("APCA_API_KEY_ID", "valid_mock_key")
    monkeypatch.setenv("APCA_API_SECRET_KEY", "valid_mock_secret")
    monkeypatch.setenv("APCA_API_BASE_URL", "https://paper-api.alpaca.markets")

@pytest.fixture
def mock_no_api_keys(monkeypatch):
    """Ensures no API keys are set in environment variables."""
    monkeypatch.delenv("APCA_API_KEY_ID", raising=False)
    monkeypatch.delenv("APCA_API_SECRET_KEY", raising=False)

def test_alpaca_service_init_no_keys(mock_no_api_keys):
    """Test AlpacaService initialization with missing API keys."""
    service = AlpacaService(use_rate_limiter=False)
    assert service.api is None
    assert "API keys not found" in service.error_message

@patch("alpaca_trade_api.REST")
def test_get_account_info_success(mock_rest, mock_valid_api_credentials):
    """Test successful retrieval of account information."""
    mock_account_entity = Account({
        "account_number": "123456789", "status": "ACTIVE", "equity": "100000.00",
        "buying_power": "200000.00", "cash": "50000.00", "portfolio_value": "100000.00",
        "daytrade_count": 0, "currency": "USD"
    })
    mock_rest.return_value.get_account.return_value = mock_account_entity
    
    service = AlpacaService(use_rate_limiter=False)
    account_info = service.get_account_info()

    mock_rest.return_value.get_account.assert_called_once()
    assert "error" not in account_info
    assert account_info["Account Number"] == "123456789"

@patch("alpaca_trade_api.REST")
def test_get_account_info_api_error(mock_rest, mock_valid_api_credentials):
    """Test handling of API error when retrieving account information."""
    mock_rest.return_value.get_account.side_effect = Exception("API Error")
    
    service = AlpacaService(use_rate_limiter=False)
    account_info = service.get_account_info()

    assert "error" in account_info
    assert "Failed to fetch account info" in account_info["error"]
    assert "API Error" in account_info["error"]

@patch("alpaca_trade_api.REST")
def test_get_quotes_success(mock_rest, mock_valid_api_credentials):
    """Test successful retrieval of quotes."""
    symbols = ["AAPL", "MSFT"]
    
    # Create mock Quote objects using MagicMock to ensure correct attribute access
    mock_aapl_quote = MagicMock()
    mock_aapl_quote.ap = 150.12
    mock_aapl_quote.bp = 150.10
    mock_aapl_quote.as_ = 10
    mock_aapl_quote.bs = 12
    mock_aapl_quote.t.isoformat.return_value = "2023-10-26T10:00:00Z"

    mock_msft_quote = MagicMock()
    mock_msft_quote.ap = 330.50
    mock_msft_quote.bp = 330.45
    mock_msft_quote.as_ = 8
    mock_msft_quote.bs = 15
    mock_msft_quote.t.isoformat.return_value = "2023-10-26T10:00:00Z"

    mock_quotes = {
        "AAPL": mock_aapl_quote,
        "MSFT": mock_msft_quote,
    }
    mock_rest.return_value.get_latest_quotes.return_value = mock_quotes
    
    service = AlpacaService(use_rate_limiter=False)
    quotes = service.get_quotes(symbols)
    
    mock_rest.return_value.get_latest_quotes.assert_called_once_with(symbols)
    assert "error" not in quotes
    assert "AAPL" in quotes
    assert quotes["MSFT"]["bid_price"] == 330.45

@patch("alpaca_trade_api.REST")
def test_get_quotes_api_error(mock_rest, mock_valid_api_credentials):
    """Test API error during quote retrieval."""
    symbols = ["FAIL1"]
    mock_rest.return_value.get_latest_quotes.side_effect = Exception("API Error")

    service = AlpacaService(use_rate_limiter=False)
    quotes = service.get_quotes(symbols)

    assert "error" in quotes
    assert "Failed to fetch quotes" in quotes["error"]
    assert "API Error" in quotes["error"]

def test_get_quotes_empty_symbols_list(mock_valid_api_credentials):
    """Test get_quotes with an empty list of symbols."""
    service = AlpacaService(use_rate_limiter=False)
    quotes = service.get_quotes([])
    assert quotes == {}

def test_get_quotes_service_not_initialized(mock_no_api_keys):
    """Test get_quotes when AlpacaService failed to initialize."""
    service = AlpacaService(use_rate_limiter=False)
    quotes = service.get_quotes(["AAPL"])
    assert "error" in quotes
    assert "API keys not found" in quotes["error"]