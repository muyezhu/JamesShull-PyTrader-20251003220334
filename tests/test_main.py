import pytest
from unittest.mock import MagicMock, patch
from click.testing import CliRunner
from textual.widgets import Label, Markdown, Static

from src.main import cli, TradeApp, AlpacaService

@pytest.fixture
def runner():
    """Fixture for invoking command-line interfaces."""
    return CliRunner()

def test_cli_entrypoint(runner: CliRunner):
    """Test the main CLI entry point."""
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "Usage: cli [OPTIONS] COMMAND [ARGS]..." in result.output

@patch("src.main.AlpacaService")
def test_get_quotes_command(mock_alpaca_service_class, runner: CliRunner):
    """Test the 'get-quotes' click command."""
    mock_service = mock_alpaca_service_class.return_value
    mock_service.error_message = None
    mock_service.get_quotes.return_value = {
        "TEST": {
            "ask_price": 150.00,
            "bid_price": 149.90,
            "ask_size": 10,
            "bid_size": 12,
            "timestamp": "2023-01-01T12:00:00Z",
        }
    }

    result = runner.invoke(cli, ["get-quotes", "-S", "TEST"])
    assert result.exit_code == 0
    assert "Fetching quotes for: TEST" in result.output
    assert "TEST" in result.output
    assert "150.00" in result.output

# Textual App Tests
@pytest.mark.asyncio
async def test_trade_app_initial_state():
    """Test the initial state of the TradeApp."""
    mock_alpaca_service = MagicMock(spec=AlpacaService)
    mock_alpaca_service.error_message = None
    mock_alpaca_service.get_account_info.return_value = {
        "Account Number": "TEST123ACC", "Status": "ACTIVE", "Equity": "$1,000.00"
    }

    with patch("src.main.AlpacaService", return_value=mock_alpaca_service):
        app = TradeApp()
        async with app.run_test() as pilot:
            assert app.title == "TradeApp"
            main_label = pilot.app.query_one("#main_label", Label)
            # It now defaults to account view on startup
            assert "Account View" in str(main_label.render())
            status_bar = pilot.app.query_one("#status_bar", Static)
            assert "Account information updated." in str(status_bar.render())
            mock_alpaca_service.get_account_info.assert_called()

@pytest.mark.asyncio
async def test_trade_app_toggle_dark_mode():
    """Test toggling dark mode."""
    with patch("src.main.AlpacaService") as mock_service_class:
        mock_service_class.return_value.error_message = None
        app = TradeApp()
        async with app.run_test() as pilot:
            # First toggle should turn dark mode on
            await pilot.press("d")
            assert pilot.app.dark is True
            status_bar = pilot.app.query_one("#status_bar", Static)
            assert "Dark mode on" in str(status_bar.render())
            # Second toggle should turn it off
            await pilot.press("d")
            assert pilot.app.dark is False
            assert "Dark mode off" in str(status_bar.render())

@pytest.mark.asyncio
async def test_trade_app_view_account_action():
    """Test the view account action."""
    mock_alpaca_service = MagicMock(spec=AlpacaService)
    mock_alpaca_service.error_message = None
    mock_account_details = {
        "Account Number": "ACC123", "Status": "ACTIVE", "Equity": "$500.00",
    }
    mock_alpaca_service.get_account_info.return_value = mock_account_details

    with patch("src.main.AlpacaService", return_value=mock_alpaca_service):
        app = TradeApp()
        async with app.run_test() as pilot:
            mock_alpaca_service.get_account_info.reset_mock()
            await pilot.press("v")
            mock_alpaca_service.get_account_info.assert_called_once()
            
            # Check that the reactive variable was updated, which is the key state change.
            # Directly testing the Markdown content is brittle with Textual updates.
            assert pilot.app.account_info == mock_account_details

@pytest.mark.asyncio
async def test_trade_app_view_account_action_api_error():
    """Test the view account action when AlpacaService returns an error."""
    mock_alpaca_service = MagicMock(spec=AlpacaService)
    mock_alpaca_service.error_message = None
    error_response = {"error": "Failed to connect to API (mocked error)"}
    mock_alpaca_service.get_account_info.return_value = error_response

    with patch("src.main.AlpacaService", return_value=mock_alpaca_service):
        app = TradeApp()
        async with app.run_test() as pilot:
            mock_alpaca_service.get_account_info.reset_mock()
            await pilot.press("v")
            mock_alpaca_service.get_account_info.assert_called_once()

            status_bar = pilot.app.query_one("#status_bar", Static)
            assert "Error fetching account info" in str(status_bar.render())
