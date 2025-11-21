#!/usr/bin/env python3
"""
Example script showing how to use the rate-limited Alpaca API service.

This demonstrates:
1. Basic usage with rate limiting
2. Enabling debug logging to see rate limit behavior
3. Checking rate limit status
"""

import os
import time
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import the AlpacaService (which includes rate limiting)
from src.main import AlpacaService


def example_basic_usage():
    """Example of basic usage with rate limiting."""
    print("\n" + "="*60)
    print("Example 1: Basic Usage with Rate Limiting")
    print("="*60)
    
    # Create service with rate limiting (silent by default)
    service = AlpacaService(enable_rate_limit_logging=False)
    
    if service.error_message:
        print(f"Error: {service.error_message}")
        print("Please ensure you have valid API keys in your .env file")
        return
    
    print("\n✓ Connected to Alpaca API with rate limiting enabled")
    print("  - Max 200 requests per minute")
    print("  - Max 10 requests per second")
    
    # Make some API calls
    print("\nFetching account info...")
    account_info = service.get_account_info()
    if "error" not in account_info:
        print(f"  Account Status: {account_info.get('Status', 'N/A')}")
        print(f"  Equity: {account_info.get('Equity', 'N/A')}")
    else:
        print(f"  Error: {account_info['error']}")
    
    # Check rate limit status
    status = service.get_rate_limit_status()
    print(f"\nRate limit status after 1 request:")
    print(f"  Minute: {status['minute_usage']}/{status['minute_limit']} used")
    print(f"  Second: {status['second_usage']}/{status['second_limit']} used")


def example_with_debug_logging():
    """Example showing rate limit debug logging."""
    print("\n" + "="*60)
    print("Example 2: With Debug Logging")
    print("="*60)
    
    # Create service with debug logging enabled
    print("\nCreating service with rate limit debug logging...")
    service = AlpacaService(enable_rate_limit_logging=True)
    
    if service.error_message:
        print(f"Error: {service.error_message}")
        return
    
    print("\n Making multiple rapid requests (watch the rate limiter in action)...")
    
    # Make rapid requests to trigger rate limiting
    for i in range(3):
        print(f"\n--- Request {i+1} ---")
        account_info = service.get_account_info()
        if "error" not in account_info:
            print(f"  Success: Account status is {account_info.get('Status', 'N/A')}")
        else:
            print(f"  Error: {account_info['error']}")


def example_bulk_quotes():
    """Example of fetching quotes with rate limiting."""
    print("\n" + "="*60)
    print("Example 3: Bulk Quote Fetching")
    print("="*60)
    
    service = AlpacaService(enable_rate_limit_logging=False)
    
    if service.error_message:
        print(f"Error: {service.error_message}")
        return
    
    symbols = ["AAPL", "GOOGL", "MSFT", "AMZN", "TSLA"]
    
    print(f"\nFetching quotes for {len(symbols)} symbols...")
    print(f"Symbols: {', '.join(symbols)}")
    
    quotes = service.get_quotes(symbols)
    
    if "error" not in quotes:
        print("\nQuotes received:")
        for symbol, data in quotes.items():
            bid = data.get('bid_price', 'N/A')
            ask = data.get('ask_price', 'N/A')
            print(f"  {symbol}: Bid=${bid}, Ask=${ask}")
    else:
        print(f"Error: {quotes['error']}")
    
    # Check final rate limit status
    status = service.get_rate_limit_status()
    print(f"\nFinal rate limit status:")
    print(f"  Minute: {status['minute_usage']}/{status['minute_limit']} used ({status['minute_remaining']} remaining)")
    print(f"  Second: {status['second_usage']}/{status['second_limit']} used ({status['second_remaining']} remaining)")


def example_hitting_rate_limits():
    """Example demonstrating what happens when hitting rate limits."""
    print("\n" + "="*60)
    print("Example 4: Demonstrating Rate Limit Protection")
    print("="*60)
    
    # Use debug logging to see the rate limiter in action
    service = AlpacaService(enable_rate_limit_logging=True)
    
    if service.error_message:
        print(f"Error: {service.error_message}")
        return
    
    print("\nAttempting to make 12 rapid requests (exceeds 10/sec limit)...")
    print("The rate limiter will automatically throttle requests.\n")
    
    start_time = time.time()
    
    for i in range(12):
        print(f"\nRequest {i+1}:")
        account_info = service.get_account_info()
        if "error" not in account_info:
            print(f"  ✓ Success")
        else:
            print(f"  ✗ Error: {account_info['error']}")
    
    elapsed = time.time() - start_time
    print(f"\nCompleted 12 requests in {elapsed:.2f} seconds")
    print(f"Average rate: {12/elapsed:.2f} requests/second")
    print("\nNote: The rate limiter ensured we stayed within the 10 req/sec limit")
    print("by automatically adding delays when necessary.")


if __name__ == "__main__":
    print("\n" + "#"*60)
    print("# ALPACA API RATE LIMITING EXAMPLES")
    print("#"*60)
    
    # Check if API keys are configured
    if not os.getenv("APCA_API_KEY_ID") or not os.getenv("APCA_API_SECRET_KEY"):
        print("\n⚠️  WARNING: No API keys found in environment!")
        print("\nTo use these examples with real API calls, create a .env file with:")
        print("  APCA_API_KEY_ID=your_key_here")
        print("  APCA_API_SECRET_KEY=your_secret_here")
        print("  APCA_API_BASE_URL=https://paper-api.alpaca.markets  # for paper trading")
        print("\nThe examples will still run but API calls will fail.")
    
    # Run examples
    example_basic_usage()
    example_with_debug_logging()
    example_bulk_quotes()
    example_hitting_rate_limits()
    
    print("\n" + "#"*60)
    print("# EXAMPLES COMPLETE")
    print("#"*60)
    print("\n✓ Rate limiting is automatically applied to all API calls")
    print("✓ No manual intervention needed - just use the service normally")
    print("✓ The rate limiter handles throttling transparently")
    print()
