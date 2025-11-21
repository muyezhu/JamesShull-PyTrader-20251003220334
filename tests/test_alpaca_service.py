import pytest
from unittest.mock import MagicMock, patch
from dotenv import load_dotenv, find_dotenv
import pandas as pd

# Load .env file before importing AlpacaService.
load_dotenv(find_dotenv(), override=True)

from src.main import AlpacaService
from alpaca_trade_api.entity import Account, Quote

@pytest.fixture
def mock_valid_api_credentials(monkeypatch):
    """Sets valid mock API credentials as environment variables."""
    # The SDK requires keys to be a certain length
    monkeypatch.setenv("APCA_API_KEY_ID", "PK_MOCK_API_KEY_ID_FOR_TESTS")
    monkeypatch.setenv("APCA_API_SECRET_KEY", "a_very_secret_mock_key_for_testing_alpaca_service")
    monkeypatch.setenv("APCA_API_BASE_URL", "https://paper-api.alpaca.markets")

@pytest.fixture
def mock_no_api_keys(monkeypatch):
    """Ensures no API keys are set in environment variables."""
    monkeypatch.delenv("APCA_API_KEY_ID", raising=False)
    monkeypatch.delenv("APCA_API_SECRET_KEY", raising=False)

def test_alpaca_service_init_no_keys(mock_no_api_keys):
    """Test AlpacaService initialization with missing API keys."""
    service = AlpacaService(enable_rate_limit_logging=False)
    assert service.api is None
    assert "API keys not found" in service.error_message

@patch("alpaca_trade_api.REST")
def test_init_connection_success(mock_rest, mock_valid_api_credentials):
    """Test successful connection during initialization."""
    mock_rest.return_value.get_account.return_value = MagicMock()
    service = AlpacaService(enable_rate_limit_logging=False)
    assert service.api is not None
    assert service.error_message is None
    mock_rest.return_value.get_account.assert_called_once()

@patch("alpaca_trade_api.REST")
def test_init_connection_failure(mock_rest, mock_valid_api_credentials):
    """Test failed connection during initialization."""
    mock_rest.return_value.get_account.side_effect = Exception("Connection failed")
    service = AlpacaService(enable_rate_limit_logging=False)
    assert service.api is None
    assert "Failed to connect to Alpaca API" in service.error_message
    assert "Connection failed" in service.error_message

@patch("alpaca_trade_api.REST")
def test_get_account_info_success(mock_rest, mock_valid_api_credentials):
    """Test successful retrieval of account information."""
    mock_account_entity = Account({
        "account_number": "123456789", "status": "ACTIVE", "equity": "100000.00",
        "buying_power": "200000.00", "cash": "50000.00", "portfolio_value": "100000.00",
        "daytrade_count": 0, "currency": "USD"
    })
    mock_api_instance = mock_rest.return_value
    mock_api_instance.get_account.return_value = mock_account_entity
    
    service = AlpacaService(enable_rate_limit_logging=False)
    mock_api_instance.get_account.reset_mock()  # Reset after init call
    
    account_info = service.get_account_info()

    mock_api_instance.get_account.assert_called_once()
    assert "error" not in account_info
    assert account_info["Account Number"] == "123456789"
    assert account_info["Equity"] == "$100,000.00"

@patch("alpaca_trade_api.REST")
def test_get_account_info_api_error(mock_rest, mock_valid_api_credentials):
    """Test handling of API error when retrieving account information."""
    mock_api_instance = mock_rest.return_value
    mock_api_instance.get_account.return_value = MagicMock()  # Let init succeed
    
    service = AlpacaService(enable_rate_limit_logging=False)
    
    mock_api_instance.get_account.side_effect = Exception("API Error")
    account_info = service.get_account_info()

    assert "error" in account_info
    assert "Failed to fetch account info" in account_info["error"]
    assert "API Error" in account_info["error"]

@patch("alpaca_trade_api.REST")
def test_get_quotes_success(mock_rest, mock_valid_api_credentials):
    """Test successful retrieval of quotes."""
    symbols = ["AAPL", "MSFT"]
    
    # Mock Quote objects as returned by the SDK
    mock_aapl_quote = MagicMock()
    mock_aapl_quote.ap = 150.12
    mock_aapl_quote.bp = 150.10
    mock_aapl_quote.as_ = 10
    mock_aapl_quote.bs = 12
    mock_aapl_quote.t = pd.Timestamp('2023-10-26 10:00:00+0000', tz='UTC')
    
    mock_msft_quote = MagicMock()
    mock_msft_quote.ap = 330.50
    mock_msft_quote.bp = 330.45
    mock_msft_quote.as_ = 8
    mock_msft_quote.bs = 15
    mock_msft_quote.t = pd.Timestamp('2023-10-26 10:00:00+0000', tz='UTC')
    mock_quotes = {"AAPL": mock_aapl_quote, "MSFT": mock_msft_quote}
    
    mock_api_instance = mock_rest.return_value
    mock_api_instance.get_latest_quotes.return_value = mock_quotes
    
    service = AlpacaService(enable_rate_limit_logging=False)
    quotes = service.get_quotes(symbols)
    
    mock_api_instance.get_latest_quotes.assert_called_once_with(symbols)
    assert "error" not in quotes
    assert "AAPL" in quotes
    assert quotes["AAPL"]["ask_price"] == 150.12
    assert quotes["MSFT"]["bid_price"] == 330.45

@patch("alpaca_trade_api.REST")
def test_get_quotes_api_error(mock_rest, mock_valid_api_credentials):
    """Test API error during quote retrieval."""
    symbols = ["FAIL1"]
    mock_api_instance = mock_rest.return_value
    mock_api_instance.get_latest_quotes.side_effect = Exception("API Error")

    service = AlpacaService(enable_rate_limit_logging=False)
    quotes = service.get_quotes(symbols)

    assert "error" in quotes
    assert "Failed to fetch quotes" in quotes["error"]
    assert "API Error" in quotes["error"]

@patch("alpaca_trade_api.REST")
def test_get_quotes_empty_symbols_list(mock_rest, mock_valid_api_credentials):
    """Test get_quotes with an empty list of symbols."""
    service = AlpacaService(enable_rate_limit_logging=False)
    quotes = service.get_quotes([])
    assert quotes == {}
    mock_rest.return_value.get_latest_quotes.assert_not_called()

def test_get_quotes_service_not_initialized(mock_no_api_keys):
    """Test get_quotes when AlpacaService failed to initialize."""
    service = AlpacaService(enable_rate_limit_logging=False)
    quotes = service.get_quotes(["AAPL"])
    assert "error" in quotes
    assert "API keys not found" in quotes["error"]
