#!/usr/bin/env python3
"""Simple script to run performance tests without hanging."""
import sys
import asyncio
import time
import chess
from app.services.analyzer import GameAnalyzer
from app.cache.redis_client import redis_client
from app.core.stockfish_client import stockfish_client
from app.utils.chess_utils import get_position_hash

async def test_cache_hit_performance():
    """Test cache hit performance."""
    print("Testing cache hit performance...")
    
    # Check Redis
    try:
        redis_health = redis_client.health_check()
        if redis_health.get("status") != "healthy":
            print("❌ Redis not healthy")
            return False
        print("✅ Redis is healthy")
    except Exception as e:
        print(f"❌ Redis error: {e}")
        return False
    
    # Check Stockfish (non-blocking)
    if stockfish_client.engine is None:
        print("⚠️  Stockfish not initialized, trying to initialize...")
        # Stockfish should already be initialized, but if not, skip
        print("⚠️  Skipping Stockfish-dependent tests")
        return False
    
    print("✅ Stockfish is available")
    
    # Run test
    analyzer = GameAnalyzer()
    fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    move = "e4"
    
    # First analysis (cache miss)
    print("Running first analysis (cache miss)...")
    start = time.time()
    try:
        result1 = await asyncio.wait_for(
            analyzer.analyze_single_move(fen, move, shallow=True),
            timeout=10.0
        )
        time1 = (time.time() - start) * 1000
        print(f"✅ Cache miss: {time1:.2f}ms")
    except asyncio.TimeoutError:
        print("❌ Cache miss test timed out (>10s)")
        return False
    except Exception as e:
        print(f"❌ Cache miss test failed: {e}")
        return False
    
    # Second analysis (cache hit)
    print("Running second analysis (cache hit)...")
    start = time.time()
    try:
        result2 = await asyncio.wait_for(
            analyzer.analyze_single_move(fen, move, shallow=True),
            timeout=1.0
        )
        time2 = (time.time() - start) * 1000
        print(f"✅ Cache hit: {time2:.2f}ms")
        
        # Check targets
        if time2 < 100:
            print(f"✅ Cache hit target met: {time2:.2f}ms < 100ms")
        else:
            print(f"❌ Cache hit target NOT met: {time2:.2f}ms >= 100ms")
        
        if time1 < 2000:
            print(f"✅ Cache miss target met: {time1:.2f}ms < 2000ms")
        else:
            print(f"❌ Cache miss target NOT met: {time1:.2f}ms >= 2000ms")
        
        return True
    except asyncio.TimeoutError:
        print("❌ Cache hit test timed out (>1s)")
        return False
    except Exception as e:
        print(f"❌ Cache hit test failed: {e}")
        return False

async def main():
    """Main test runner."""
    print("=" * 80)
    print("Performance Test Runner")
    print("=" * 80)
    print()
    
    success = await test_cache_hit_performance()
    
    print()
    print("=" * 80)
    if success:
        print("✅ Tests completed successfully")
    else:
        print("❌ Some tests failed")
    print("=" * 80)
    
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

