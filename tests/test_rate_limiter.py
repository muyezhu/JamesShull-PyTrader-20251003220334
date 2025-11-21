"""Tests for the rate limiter module."""

import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Thread

import pytest

from src.rate_limiter import RateLimiter


class TestRateLimiter:
    """Test suite for RateLimiter class."""

    def test_initialization(self):
        """Test rate limiter initialization with custom limits."""
        limiter = RateLimiter(requests_per_minute=100, requests_per_second=5)
        
        assert limiter.requests_per_minute == 100
        assert limiter.requests_per_second == 5
        assert len(limiter.minute_window) == 0
        assert len(limiter.second_window) == 0

    def test_single_request(self):
        """Test that a single request is allowed immediately."""
        limiter = RateLimiter(requests_per_minute=200, requests_per_second=10)
        
        assert limiter.acquire(block=False) is True
        usage = limiter.get_current_usage()
        assert usage["minute_usage"] == 1
        assert usage["second_usage"] == 1

    def test_second_limit_blocking(self):
        """Test that second limit blocks requests appropriately."""
        limiter = RateLimiter(requests_per_minute=200, requests_per_second=2)
        
        # Make 2 requests quickly (should hit second limit)
        assert limiter.acquire(block=False) is True
        assert limiter.acquire(block=False) is True
        
        # Third request should be blocked in non-blocking mode
        assert limiter.acquire(block=False) is False
        
        # After waiting 1 second, request should be allowed
        time.sleep(1.1)
        assert limiter.acquire(block=False) is True

    def test_minute_limit(self):
        """Test that minute limit is enforced."""
        # Use very small limits for faster testing
        limiter = RateLimiter(requests_per_minute=5, requests_per_second=10)
        
        # Make 5 requests
        for _ in range(5):
            assert limiter.acquire(block=False) is True
            time.sleep(0.1)  # Small delay to avoid second limit
        
        # 6th request should be blocked
        assert limiter.acquire(block=False) is False
        
        usage = limiter.get_current_usage()
        assert usage["minute_usage"] == 5
        assert usage["minute_remaining"] == 0

    def test_blocking_mode_with_timeout(self):
        """Test blocking mode with timeout."""
        limiter = RateLimiter(requests_per_minute=200, requests_per_second=1)
        
        # First request succeeds
        assert limiter.acquire(block=True, timeout=0.1) is True
        
        # Second request should timeout (1 second wait needed, but timeout is 0.1)
        assert limiter.acquire(block=True, timeout=0.1) is False

    def test_window_cleanup(self):
        """Test that old timestamps are cleaned from windows."""
        limiter = RateLimiter(requests_per_minute=200, requests_per_second=10)
        
        # Make a request
        assert limiter.acquire(block=False) is True
        
        # Check initial usage
        usage = limiter.get_current_usage()
        assert usage["second_usage"] == 1
        assert usage["minute_usage"] == 1
        
        # Wait for second window to clear
        time.sleep(1.1)
        usage = limiter.get_current_usage()
        assert usage["second_usage"] == 0
        assert usage["minute_usage"] == 1  # Should still be in minute window
        
        # Note: We won't test full minute cleanup as it would take too long

    def test_reset(self):
        """Test rate limiter reset functionality."""
        limiter = RateLimiter(requests_per_minute=200, requests_per_second=10)
        
        # Make some requests
        for _ in range(3):
            assert limiter.acquire(block=False) is True
        
        usage = limiter.get_current_usage()
        assert usage["minute_usage"] == 3
        assert usage["second_usage"] == 3
        
        # Reset the limiter
        limiter.reset()
        
        usage = limiter.get_current_usage()
        assert usage["minute_usage"] == 0
        assert usage["second_usage"] == 0

    def test_concurrent_requests(self):
        """Test thread safety with concurrent requests."""
        limiter = RateLimiter(requests_per_minute=200, requests_per_second=5)
        results = []
        
        def make_request():
            result = limiter.acquire(block=False)
            results.append(result)
        
        # Create multiple threads trying to acquire simultaneously
        threads = []
        for _ in range(10):
            thread = Thread(target=make_request)
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Should have 5 successes (second limit) and 5 failures
        assert sum(results) == 5
        assert results.count(False) == 5

    @pytest.mark.asyncio
    async def test_async_acquire(self):
        """Test async acquire method."""
        limiter = RateLimiter(requests_per_minute=200, requests_per_second=2)
        
        # First two requests should succeed
        assert await limiter.acquire_async(block=False) is True
        assert await limiter.acquire_async(block=False) is True
        
        # Third should fail in non-blocking mode
        assert await limiter.acquire_async(block=False) is False
        
        # Wait and try again
        await asyncio.sleep(1.1)
        assert await limiter.acquire_async(block=False) is True

    @pytest.mark.asyncio
    async def test_async_blocking_with_timeout(self):
        """Test async blocking mode with timeout."""
        limiter = RateLimiter(requests_per_minute=200, requests_per_second=1)
        
        # First request succeeds
        assert await limiter.acquire_async(block=True, timeout=0.1) is True
        
        # Second request should timeout
        start = time.time()
        result = await limiter.acquire_async(block=True, timeout=0.2)
        elapsed = time.time() - start
        
        assert result is False
        assert elapsed < 0.3  # Should timeout quickly

    def test_usage_statistics(self):
        """Test that usage statistics are accurate."""
        limiter = RateLimiter(requests_per_minute=100, requests_per_second=5)
        
        # Initial state
        usage = limiter.get_current_usage()
        assert usage["minute_usage"] == 0
        assert usage["minute_limit"] == 100
        assert usage["minute_remaining"] == 100
        assert usage["second_usage"] == 0
        assert usage["second_limit"] == 5
        assert usage["second_remaining"] == 5
        
        # Make 3 requests
        for _ in range(3):
            limiter.acquire(block=False)
        
        usage = limiter.get_current_usage()
        assert usage["minute_usage"] == 3
        assert usage["minute_remaining"] == 97
        assert usage["second_usage"] == 3
        assert usage["second_remaining"] == 2

    def test_alpaca_limits(self):
        """Test with actual Alpaca API limits."""
        limiter = RateLimiter(requests_per_minute=200, requests_per_second=10)
        
        # Should be able to make 10 requests in quick succession
        for i in range(10):
            assert limiter.acquire(block=False) is True, f"Request {i+1} failed"
        
        # 11th request should be blocked
        assert limiter.acquire(block=False) is False
        
        # After 1 second, should be able to make more requests
        time.sleep(1.1)
        assert limiter.acquire(block=False) is True
