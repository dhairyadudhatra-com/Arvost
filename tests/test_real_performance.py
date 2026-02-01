"""Real integration tests for cache and API performance with actual services."""
import pytest
import time
import asyncio
import chess
from app.services.analyzer import GameAnalyzer
from app.cache.redis_client import redis_client
from app.core.stockfish_client import stockfish_client
from app.utils.chess_utils import get_position_hash


@pytest.fixture(scope="module")
def check_services_available():
    """Check if required services (Redis and Stockfish) are available."""
    redis_available = False
    
    # Check Redis
    try:
        redis_health = redis_client.health_check()
        redis_available = redis_health.get("status") == "healthy"
    except Exception:
        redis_available = False
    
    if not redis_available:
        pytest.skip("Redis is not available - required for real integration tests")
    
    # Don't check Stockfish here - let tests handle it themselves
    # Stockfish initialization might be slow, so we'll let individual tests handle timeouts
    
    return {
        "redis": redis_available,
        "stockfish": True  # Assume available, tests will fail gracefully if not
    }


@pytest.fixture(scope="module")
def real_analyzer(check_services_available):
    """GameAnalyzer instance using real services."""
    return GameAnalyzer()


@pytest.fixture(autouse=True)
def clear_cache_before_test():
    """Clear Redis cache before each test to ensure clean state."""
    # Clear all cache entries for test positions
    try:
        redis_client.invalidate_by_pattern("explanation:*")
        redis_client.invalidate_by_pattern("evaluation:*")
        redis_client.invalidate_by_pattern("patterns:*")
    except Exception:
        pass  # Redis might not be available in some test environments
    yield
    # Cleanup after test
    try:
        redis_client.invalidate_by_pattern("explanation:*")
        redis_client.invalidate_by_pattern("evaluation:*")
        redis_client.invalidate_by_pattern("patterns:*")
    except Exception:
        pass


@pytest.mark.asyncio
@pytest.mark.integration
class TestRealCachePerformance:
    """Test real cache performance with actual Redis."""
    
    async def test_real_cache_hit_performance(self, real_analyzer):
        """Test that real cache hits return in <100ms."""
        # First, populate cache with a real analysis
        fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        move = "e4"
        
        # Perform first analysis (cache miss - will populate cache)
        await real_analyzer.analyze_single_move(fen, move, shallow=True)
        
        # Now test cache hit performance
        start_time = time.time()
        result = await real_analyzer.analyze_single_move(fen, move, shallow=True)
        elapsed_time = (time.time() - start_time) * 1000  # Convert to milliseconds
        
        assert elapsed_time < 100, \
            f"Real cache hit took {elapsed_time:.2f}ms, expected <100ms"
        assert result is not None
        assert "explanation" in result
        assert "evaluation" in result
    
    async def test_real_cache_miss_performance_shallow(self, real_analyzer):
        """Test that real cache misses return in <2s with shallow depth."""
        # Clear cache first
        fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        move = "e4"
        
        board = chess.Board(fen)
        position_hash = get_position_hash(board)
        redis_client.invalidate_position(position_hash)
        
        # Measure cache miss performance with shallow depth
        start_time = time.time()
        result = await real_analyzer.analyze_single_move(fen, move, shallow=True)
        elapsed_time = (time.time() - start_time) * 1000  # Convert to milliseconds
        
        assert elapsed_time < 2000, \
            f"Real cache miss (shallow) took {elapsed_time:.2f}ms, expected <2000ms"
        assert result is not None
        assert "explanation" in result
        assert "evaluation" in result
    
    async def test_real_cache_miss_performance_default(self, real_analyzer):
        """Test that real cache misses return in <5s with default depth."""
        # Use a different position to ensure cache miss
        fen = "rnbqkb1r/pppp1ppp/5n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4"
        move = "O-O"
        
        board = chess.Board(fen)
        position_hash = get_position_hash(board)
        redis_client.invalidate_position(position_hash)
        
        # Measure cache miss performance with default depth
        start_time = time.time()
        result = await real_analyzer.analyze_single_move(fen, move)
        elapsed_time = (time.time() - start_time) * 1000  # Convert to milliseconds
        
        assert elapsed_time < 5000, \
            f"Real cache miss (default depth) took {elapsed_time:.2f}ms, expected <5000ms"
        assert result is not None
    
    async def test_real_cache_hit_vs_miss_difference(self, real_analyzer):
        """Test that real cache hits are significantly faster than cache misses."""
        fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        move = "e4"
        
        # Clear cache and test cache miss
        board = chess.Board(fen)
        position_hash = get_position_hash(board)
        redis_client.invalidate_position(position_hash)
        
        start_time = time.time()
        await real_analyzer.analyze_single_move(fen, move, shallow=True)
        cache_miss_time = (time.time() - start_time) * 1000
        
        # Now test cache hit
        start_time = time.time()
        await real_analyzer.analyze_single_move(fen, move, shallow=True)
        cache_hit_time = (time.time() - start_time) * 1000
        
        # Cache hit should be at least 5x faster
        assert cache_hit_time < cache_miss_time / 5, \
            f"Cache hit ({cache_hit_time:.2f}ms) should be much faster than cache miss ({cache_miss_time:.2f}ms)"
        assert cache_hit_time < 100, \
            f"Cache hit took {cache_hit_time:.2f}ms, expected <100ms"
    
    async def test_real_multiple_cache_hits_performance(self, real_analyzer):
        """Test that multiple real cache hits maintain <100ms performance."""
        positions = [
            ("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", "e4"),
            ("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1", "e5"),
            ("rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2", "Nf3"),
        ]
        
        # Pre-populate cache
        for fen, move in positions:
            await real_analyzer.analyze_single_move(fen, move, shallow=True)
        
        # Test multiple cache hits
        times = []
        for fen, move in positions:
            start_time = time.time()
            await real_analyzer.analyze_single_move(fen, move, shallow=True)
            elapsed_time = (time.time() - start_time) * 1000
            times.append(elapsed_time)
        
        max_time = max(times)
        avg_time = sum(times) / len(times)
        
        assert max_time < 100, \
            f"Max cache hit time: {max_time:.2f}ms, expected <100ms"
        assert avg_time < 50, \
            f"Avg cache hit time: {avg_time:.2f}ms, expected <50ms"


@pytest.mark.asyncio
@pytest.mark.integration
@pytest.mark.slow
class TestRealResponseTimes:
    """Test real API response times under load with actual services."""
    
    async def test_real_single_request_response_time(self, real_analyzer):
        """Test that a single real request completes in <5 seconds."""
        fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        move = "e4"
        
        start_time = time.time()
        result = await real_analyzer.analyze_single_move(fen, move, shallow=True)
        elapsed_time = time.time() - start_time
        
        assert elapsed_time < 5.0, \
            f"Single real request took {elapsed_time:.2f}s, expected <5s"
        assert result is not None
    
    async def test_real_concurrent_requests_response_time(self, real_analyzer):
        """Test that concurrent real requests all complete in <5 seconds."""
        requests = [
            ("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", "e4"),
            ("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1", "e5"),
            ("rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2", "Nf3"),
        ]
        
        async def analyze_move(fen: str, move: str):
            start_time = time.time()
            result = await real_analyzer.analyze_single_move(fen, move, shallow=True)
            elapsed_time = time.time() - start_time
            return result, elapsed_time
        
        # Run all requests concurrently
        start_time = time.time()
        tasks = [analyze_move(fen, move) for fen, move in requests]
        results = await asyncio.gather(*tasks)
        total_time = time.time() - start_time
        
        # Check individual response times
        max_individual_time = max(elapsed for _, elapsed in results)
        assert max_individual_time < 5.0, \
            f"Max individual real request took {max_individual_time:.2f}s, expected <5s"
        
        # Total time should be less than sum due to concurrency
        assert total_time < 5.0, \
            f"Total time for {len(requests)} concurrent real requests: {total_time:.2f}s, expected <5s"
        
        # All results should be valid
        for result, _ in results:
            assert result is not None
    
    async def test_real_high_load_response_times(self, real_analyzer):
        """Test real response times under high load (10 concurrent requests)."""
        base_fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        moves = ["e4", "e3", "d4", "d3", "Nf3", "Nc3", "Bc4", "Bf4", "Qf3", "Qd3"]
        
        requests = [(base_fen, move) for move in moves[:10]]
        
        async def analyze_move(fen: str, move: str):
            start_time = time.time()
            try:
                result = await real_analyzer.analyze_single_move(fen, move, shallow=True)
                elapsed_time = time.time() - start_time
                return result, elapsed_time, None
            except Exception as e:
                elapsed_time = time.time() - start_time
                return None, elapsed_time, str(e)
        
        # Run all requests concurrently
        start_time = time.time()
        tasks = [analyze_move(fen, move) for fen, move in requests]
        results = await asyncio.gather(*tasks)
        total_time = time.time() - start_time
        
        # Check response times
        response_times = [elapsed for _, elapsed, _ in results]
        max_time = max(response_times)
        avg_time = sum(response_times) / len(response_times)
        p95_time = sorted(response_times)[int(len(response_times) * 0.95)]
        
        assert max_time < 5.0, \
            f"Max real response time under load: {max_time:.2f}s, expected <5s"
        assert avg_time < 3.0, \
            f"Average real response time under load: {avg_time:.2f}s, expected <3s"
        assert p95_time < 4.0, \
            f"95th percentile real response time: {p95_time:.2f}s, expected <4s"
        
        # Check that most requests succeeded
        success_count = sum(1 for result, _, error in results if result is not None and error is None)
        success_rate = success_count / len(results)
        assert success_rate >= 0.9, \
            f"Success rate: {success_rate*100:.1f}%, expected >=90%"

