"""Rate limiter for Alpaca API requests.

This module implements a token bucket algorithm to ensure API requests
stay within Alpaca's rate limits:
- 200 requests per minute (sustained rate)
- 10 requests per second (burst rate)
"""

import asyncio
import time
from collections import deque
from threading import Lock
from typing import Optional


class RateLimiter:
    """Token bucket rate limiter for API requests.
    
    Implements a dual-limit system:
    - Minute limit: 200 requests per minute (sustained)
    - Second limit: 10 requests per second (burst)
    """
    
    def __init__(
        self,
        requests_per_minute: int = 200,
        requests_per_second: int = 10,
        enable_logging: bool = False
    ):
        """Initialize the rate limiter.
        
        Args:
            requests_per_minute: Maximum requests allowed per minute
            requests_per_second: Maximum burst requests allowed per second
            enable_logging: Whether to print debug logs
        """
        self.requests_per_minute = requests_per_minute
        self.requests_per_second = requests_per_second
        self.enable_logging = enable_logging
        
        # Track request timestamps for sliding window
        self.minute_window = deque()  # Timestamps within last minute
        self.second_window = deque()  # Timestamps within last second
        
        # Thread safety
        self.lock = Lock()
    
    def _clean_windows(self, current_time: float) -> None:
        """Remove expired timestamps from sliding windows.
        
        Args:
            current_time: Current timestamp
        """
        # Clean minute window (remove timestamps older than 60 seconds)
        while self.minute_window and current_time - self.minute_window[0] > 60:
            self.minute_window.popleft()
        
        # Clean second window (remove timestamps older than 1 second)
        while self.second_window and current_time - self.second_window[0] > 1:
            self.second_window.popleft()
    
    def _calculate_wait_time(self, current_time: float) -> float:
        """Calculate how long to wait before next request is allowed.
        
        Args:
            current_time: Current timestamp
            
        Returns:
            Wait time in seconds (0 if request can proceed immediately)
        """
        wait_times = []
        
        # Check minute limit
        if len(self.minute_window) >= self.requests_per_minute:
            # Need to wait until oldest request expires from minute window
            oldest_minute = self.minute_window[0]
            wait_for_minute = 60 - (current_time - oldest_minute)
            if wait_for_minute > 0:
                wait_times.append(wait_for_minute)
        
        # Check second limit
        if len(self.second_window) >= self.requests_per_second:
            # Need to wait until oldest request expires from second window
            oldest_second = self.second_window[0]
            wait_for_second = 1 - (current_time - oldest_second)
            if wait_for_second > 0:
                wait_times.append(wait_for_second)
        
        return max(wait_times) if wait_times else 0
    
    def acquire(self, block: bool = True, timeout: Optional[float] = None) -> bool:
        """Acquire permission to make a request.
        
        Args:
            block: If True, block until request is allowed
            timeout: Maximum time to wait (only used if block=True)
            
        Returns:
            True if request is allowed, False if timed out or non-blocking and limit reached
        """
        start_time = time.time()
        
        while True:
            with self.lock:
                current_time = time.time()
                self._clean_windows(current_time)
                
                wait_time = self._calculate_wait_time(current_time)
                
                if wait_time == 0:
                    # Request allowed - add to windows
                    self.minute_window.append(current_time)
                    self.second_window.append(current_time)
                    
                    if self.enable_logging:
                        print(f"[RateLimiter] Request allowed. "
                              f"Minute window: {len(self.minute_window)}/{self.requests_per_minute}, "
                              f"Second window: {len(self.second_window)}/{self.requests_per_second}")
                    return True
                
                if not block:
                    if self.enable_logging:
                        print(f"[RateLimiter] Request blocked (non-blocking mode). Wait time: {wait_time:.2f}s")
                    return False
                
                # Check timeout
                if timeout is not None:
                    elapsed = time.time() - start_time
                    if elapsed + wait_time > timeout:
                        if self.enable_logging:
                            print(f"[RateLimiter] Request timed out. Wait time: {wait_time:.2f}s")
                        return False
            
            # Sleep outside the lock
            if self.enable_logging:
                print(f"[RateLimiter] Waiting {wait_time:.3f}s before next request...")
            
            # Sleep for minimum of wait time or a small interval
            sleep_time = min(wait_time, 0.1)
            time.sleep(sleep_time)
    
    async def acquire_async(self, block: bool = True, timeout: Optional[float] = None) -> bool:
        """Async version of acquire for use with asyncio.
        
        Args:
            block: If True, block until request is allowed
            timeout: Maximum time to wait (only used if block=True)
            
        Returns:
            True if request is allowed, False if timed out or non-blocking and limit reached
        """
        start_time = time.time()
        
        while True:
            with self.lock:
                current_time = time.time()
                self._clean_windows(current_time)
                
                wait_time = self._calculate_wait_time(current_time)
                
                if wait_time == 0:
                    # Request allowed - add to windows
                    self.minute_window.append(current_time)
                    self.second_window.append(current_time)
                    
                    if self.enable_logging:
                        print(f"[RateLimiter] Async request allowed. "
                              f"Minute window: {len(self.minute_window)}/{self.requests_per_minute}, "
                              f"Second window: {len(self.second_window)}/{self.requests_per_second}")
                    return True
                
                if not block:
                    if self.enable_logging:
                        print(f"[RateLimiter] Async request blocked (non-blocking mode). Wait time: {wait_time:.2f}s")
                    return False
                
                # Check timeout
                if timeout is not None:
                    elapsed = time.time() - start_time
                    if elapsed + wait_time > timeout:
                        if self.enable_logging:
                            print(f"[RateLimiter] Async request timed out. Wait time: {wait_time:.2f}s")
                        return False
            
            # Sleep outside the lock
            if self.enable_logging:
                print(f"[RateLimiter] Async waiting {wait_time:.3f}s before next request...")
            
            # Sleep for minimum of wait time or a small interval
            sleep_time = min(wait_time, 0.1)
            await asyncio.sleep(sleep_time)
    
    def get_current_usage(self) -> dict:
        """Get current rate limit usage statistics.
        
        Returns:
            Dictionary with current usage information
        """
        with self.lock:
            current_time = time.time()
            self._clean_windows(current_time)
            
            return {
                "minute_usage": len(self.minute_window),
                "minute_limit": self.requests_per_minute,
                "minute_remaining": self.requests_per_minute - len(self.minute_window),
                "second_usage": len(self.second_window),
                "second_limit": self.requests_per_second,
                "second_remaining": self.requests_per_second - len(self.second_window),
            }
    
    def reset(self) -> None:
        """Reset all rate limit tracking."""
        with self.lock:
            self.minute_window.clear()
            self.second_window.clear()
            if self.enable_logging:
                print("[RateLimiter] Rate limits reset")
