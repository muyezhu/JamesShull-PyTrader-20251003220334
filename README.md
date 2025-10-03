# PyTrader

Let’s try to trade programmatically.

## Watch List Quotes

Create a `watch.json` file with a JSON array of stock tickers, for example:

```json
[
  "AAPL",
  "MSFT",
  "TSLA"
]
```

Then run the watch command to see live quotes and place quick market orders:

```bash
python -m src.main watch
```

You can also override the file and supply symbols directly:

```bash
python -m src.main watch --symbol NVDA --symbol GOOG
```

The table lists bid/ask information and highlights the commands to buy or sell each symbol. After reviewing the quotes, choose an action from the prompt to submit a market order through the Alpaca API.
