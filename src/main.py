from __future__ import annotations

import json
import os

import alpaca_trade_api as tradeapi
import click
from colorama import Fore, Style
from colorama import init as colorama_init
from dotenv import load_dotenv
from rich import box
from rich.console import Console
from rich.table import Table
from textual.app import App, ComposeResult
from textual.containers import Container
from textual.reactive import reactive
from textual.widgets import Footer, Header, Label, Markdown, Static

# Initialize colorama
colorama_init(autoreset=True)

# Load environment variables from .env file
load_dotenv()

API_KEY = os.getenv("APCA_API_KEY_ID")
API_SECRET = os.getenv("APCA_API_SECRET_KEY")
BASE_URL = os.getenv(
    "APCA_API_BASE_URL"
)  # Optional, defaults to paper trading if not set


class AlpacaService:
    """Handles Alpaca API interactions."""

    def __init__(self):
        self.api = None  # Initialize api to None
        self.error_message = None  # Initialize error_message to None

        if not API_KEY or not API_SECRET:
            self.error_message = "API keys not found. Please set APCA_API_KEY_ID and APCA_API_SECRET_KEY in your .env file."
            print(Fore.RED + self.error_message)
            # self.api remains None, self.error_message is set.
            return

        # Determine the effective base URL for connection attempts and logging
        effective_base_url = BASE_URL if BASE_URL else "https://paper-api.alpaca.markets"

        try:
            self.api = tradeapi.REST(API_KEY, API_SECRET, base_url=effective_base_url)
            self.api.get_account()  # Test connection
            # If successful, self.error_message remains None (or explicitly set it if preferred)
            print(Fore.GREEN + f"Successfully connected to Alpaca API at {effective_base_url}.")
        except Exception as e:
            self.api = None # Ensure api is None on connection failure
            self.error_message = f"Failed to connect to Alpaca API at {effective_base_url}: {e}"
            print(Fore.RED + self.error_message)

    def get_account_info(self):
        # Prioritize checking if initialization itself failed
        if self.error_message and not self.api:
            return {"error": self.error_message}
        # If api is somehow not set, but no init error (should be rare with current logic)
        if not self.api:
            return {"error": "API not initialized (unknown reason)."}
        try:
            account = self.api.get_account()
            return {
                "Account Number": account.account_number,
                "Status": account.status,
                "Equity": f"${float(account.equity):,.2f}",
                "Buying Power": f"${float(account.buying_power):,.2f}",
                "Cash": f"${float(account.cash):,.2f}",
                "Portfolio Value": f"${float(account.portfolio_value):,.2f}",
                "Daytrade Count": account.daytrade_count,
                "Currency": account.currency,
            }
        except Exception as e:
            return {"error": f"Failed to fetch account info: {e}"}

    def get_quote_for_symbol(self, symbol: str):
        """Fetch the latest quote for the provided symbol."""

        if self.error_message and not self.api:
            return {"error": self.error_message}

        if not self.api:
            return {"error": "API not initialized (unknown reason)."}

        try:
            quote = self.api.get_latest_quote(symbol)
            return {
                "symbol": symbol.upper(),
                "bid_price": float(quote.bid_price) if quote.bid_price is not None else None,
                "ask_price": float(quote.ask_price) if quote.ask_price is not None else None,
                "bid_size": int(quote.bid_size) if quote.bid_size is not None else None,
                "ask_size": int(quote.ask_size) if quote.ask_size is not None else None,
                "timestamp": str(quote.timestamp) if quote.timestamp else "",
            }
        except Exception as exc:
            return {"error": f"Failed to fetch quote for {symbol}: {exc}"}

    def submit_market_order(self, symbol: str, side: str, quantity: int):
        """Submit a market order with the provided side and quantity."""

        if self.error_message and not self.api:
            return {"error": self.error_message}

        if not self.api:
            return {"error": "API not initialized (unknown reason)."}

        try:
            order = self.api.submit_order(
                symbol=symbol,
                qty=quantity,
                side=side,
                type="market",
                time_in_force="day",
            )
            return {
                "id": order.id,
                "symbol": symbol.upper(),
                "side": side,
                "quantity": quantity,
            }
        except Exception as exc:
            return {"error": f"Failed to submit {side} order for {symbol}: {exc}"}


class TradeApp(App):
    """A Textual app for Alpaca Trading."""

    account_info = reactive(None)

    BINDINGS = [
        ("q", "quit", "Quit"),
        ("d", "toggle_dark", "Toggle Dark Mode"),
        ("v", "view_account", "View Account"),
        ("p", "place_order_screen", "Place Order"),
    ]

    CSS_PATH = "main.tcss"

    def __init__(self):
        super().__init__()
        self.alpaca_service = AlpacaService()
        self.account_info_widget_id = "account_info_display"

    def compose(self) -> ComposeResult:
        """Create child widgets for the app."""
        yield Header()
        yield Container(
            Label("Welcome to Alpaca TUI Trader!", id="main_label"),
            Markdown("", id=self.account_info_widget_id),  # For displaying account info
            Static(
                "Press 'v' to view account, 'p' to place an order, 'q' to quit.",
                id="status_bar",
            ),
            id="main_container",
        )
        yield Footer()

    def on_mount(self) -> None:
        """Called when app starts."""
        if self.alpaca_service.error_message:
            self.query_one("#main_label", Label).update(
                Fore.RED + self.alpaca_service.error_message
            )
            self.query_one(f"#{self.account_info_widget_id}", Markdown).update(
                Fore.RED
                + "Failed to initialize Alpaca Service. Check console for details."
            )
        else:
            self.query_one("#main_label", Label).update("Alpaca TUI Trader")
            self.action_view_account()  # Optionally load account info on startup

    def action_toggle_dark(self) -> None:
        """An action to toggle dark mode."""
        self.dark = not self.dark
        self.query_one("#status_bar", Static).update(
            f"Dark mode {'on' if self.dark else 'off'}"
        )

    def action_view_account(self) -> None:
        """Fetches and displays account information."""
        self.query_one("#status_bar", Static).update("Fetching account information...")
        account_data = self.alpaca_service.get_account_info()

        display_widget = self.query_one(f"#{self.account_info_widget_id}", Markdown)

        if account_data and "error" not in account_data:
            self.account_info = account_data  # Update reactive variable
            md_output = "## Account Information\n\n"
            for key, value in self.account_info.items():
                md_output += f"- **{key}:** {value}\n"
            display_widget.update(md_output)
            self.query_one("#status_bar", Static).update("Account information updated.")
            self.query_one("#main_label", Label).update("Account View")
        elif account_data and "error" in account_data:
            display_widget.update(Fore.RED + f"Error: {account_data['error']}")
            self.query_one("#status_bar", Static).update("Error fetching account info.")
        else:
            display_widget.update(
                Fore.RED
                + "Error: Could not fetch account information. API might be down or keys invalid."
            )
            self.query_one("#status_bar", Static).update("Error fetching account info.")

    def action_place_order_screen(self) -> None:
        """Placeholder for switching to an order placement screen."""
        # This would typically push a new Screen in Textual
        self.query_one(f"#{self.account_info_widget_id}", Markdown).update(
            ""
        )  # Clear previous content
        self.query_one("#main_label", Label).update(
            Fore.YELLOW + "Order Placement [WIP]"
        )
        self.query_one("#status_bar", Static).update(
            "Switched to Order Placement View (Work In Progress)"
        )
        # Example: self.push_screen(OrderScreen())
        print(
            Fore.YELLOW + Style.BRIGHT + "Order placement screen not yet implemented."
        )


@click.group()
def cli():
    """Alpaca TUI Trader CLI"""
    pass


@cli.command()
def run_tui():  # Renamed from 'run' to avoid conflict with Makefile target if main.py is called directly
    """Run the TUI application."""
    app = TradeApp()
    app.run()
    print(Style.RESET_ALL)  # Reset colors when app exits


@cli.command()
@click.option("--symbol", default="AAPL", help="Stock symbol to check.")
def check_price(symbol: str):
    """Placeholder to check stock price (uses colorama)."""
    # This is a non-TUI command, just for demonstrating click and colorama
    # In a real app, price checking would be part of the TUI or Alpaca integration
    print(Fore.GREEN + f"Checking price for {symbol}...")
    print(
        Fore.BLUE
        + Style.BRIGHT
        + f"Price of {symbol}: $150.00 (dummy data)"
        + Style.RESET_ALL
    )


def _load_symbols(symbols: tuple[str, ...], watch_file: str) -> list[str]:
    """Derive the list of symbols to watch from CLI args or a JSON file."""

    if symbols:
        return [sym.upper() for sym in symbols]

    if os.path.exists(watch_file):
        try:
            with open(watch_file, "r", encoding="utf-8") as handle:
                data = json.load(handle)
        except json.JSONDecodeError as exc:
            raise click.ClickException(
                f"Unable to parse watch list file '{watch_file}': {exc}"
            ) from exc

        if not isinstance(data, list) or not all(isinstance(item, str) for item in data):
            raise click.ClickException(
                f"Watch list file '{watch_file}' must contain a JSON array of symbols."
            )

        if not data:
            raise click.ClickException(
                f"Watch list file '{watch_file}' does not contain any symbols."
            )

        return [item.upper() for item in data]

    raise click.ClickException(
        "No symbols provided. Use --symbol or ensure a watch.json file is present."
    )


def _render_watch_table(console: Console, quotes: list[dict[str, object]]) -> None:
    """Render the watch list quotes using Rich."""

    table = Table(title="Watch List Quotes", box=box.SIMPLE_HEAVY)
    table.add_column("Symbol", style="bold")
    table.add_column("Bid", justify="right")
    table.add_column("Ask", justify="right")
    table.add_column("Bid Size", justify="right")
    table.add_column("Ask Size", justify="right")
    table.add_column("Last Update")
    table.add_column("Actions", style="cyan")

    for quote in quotes:
        if "error" in quote:
            table.add_row(quote.get("symbol", ""), "-", "-", "-", "-", "-", quote["error"])
            continue

        bid_price = quote["bid_price"]
        ask_price = quote["ask_price"]
        bid_size = quote["bid_size"]
        ask_size = quote["ask_size"]
        timestamp = quote["timestamp"]
        symbol = quote["symbol"]
        action_text = f"Buy: buy {symbol} | Sell: sell {symbol}"

        table.add_row(
            symbol,
            f"${bid_price:,.2f}" if bid_price is not None else "-",
            f"${ask_price:,.2f}" if ask_price is not None else "-",
            f"{bid_size:,}" if bid_size is not None else "-",
            f"{ask_size:,}" if ask_size is not None else "-",
            timestamp,
            action_text,
        )

    console.print(table)


@cli.command()
@click.option(
    "--symbol",
    "symbols",
    multiple=True,
    help="One or more stock symbols to watch. Overrides the watch file if provided.",
)
@click.option(
    "--watch-file",
    default="watch.json",
    show_default=True,
    help="Path to a JSON file containing a list of stock symbols to watch.",
)
def watch(symbols: tuple[str, ...], watch_file: str):
    """Display quotes for the given symbols with options to buy or sell."""

    symbol_list = _load_symbols(symbols, watch_file)
    alpaca_service = AlpacaService()

    if alpaca_service.error_message:
        raise click.ClickException(alpaca_service.error_message)

    console = Console()

    while True:
        quotes = []
        for sym in symbol_list:
            quote = alpaca_service.get_quote_for_symbol(sym)
            quote.setdefault("symbol", sym)
            quotes.append(quote)

        console.clear()
        _render_watch_table(console, quotes)

        action = click.prompt(
            "Choose an action",
            type=click.Choice(["buy", "sell", "refresh", "quit"], case_sensitive=False),
            default="refresh",
        ).lower()

        if action == "quit":
            console.print("Exiting watch list.")
            break

        if action == "refresh":
            continue

        chosen_symbol = click.prompt(
            "Enter the symbol",
            type=click.Choice(symbol_list, case_sensitive=False),
        ).upper()
        quantity = click.prompt("Enter quantity", type=int, default=1)

        result = alpaca_service.submit_market_order(
            symbol=chosen_symbol,
            side=action,
            quantity=quantity,
        )

        if "error" in result:
            console.print(Fore.RED + result["error"])
        else:
            console.print(
                Fore.GREEN
                + f"Submitted {action} order for {result['quantity']} shares of {result['symbol']} (order id: {result['id']})."
            )

        click.pause(info="Press any key to refresh the quotes...")


if __name__ == "__main__":
    cli()
