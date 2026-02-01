"""Tests for cache performance (cache hit <100ms, cache miss <2s)."""
import pytest
import time
import asyncio
import chess
from unittest.mock import Mock, MagicMock, patch
from app.cache.redis_client import RedisClient
from app.services.analyzer import GameAnalyzer
from app.utils.chess_utils import get_position_hash


@pytest.fixture
def mock_redis_client(mocker):
    """Mock Redis client that simulates cache behavior."""
    mock_client = MagicMock()
    cache_store = {}
    
    def mock_get(key):
        return cache_store.get(key)
    
    def mock_setex(key, ttl, value):
        cache_store[key] = value
        return True
    
    def mock_exists(key):
        return key in cache_store
    
    mock_client.get = Mock(side_effect=mock_get)
    mock_client.setex = Mock(side_effect=mock_setex)
    mock_client.exists = Mock(side_effect=mock_exists)
    mock_client.ping = Mock(return_value=True)
    
    return mock_client, cache_store


@pytest.fixture
def analyzer_with_mock_cache(mocker, mock_redis_client):
    """GameAnalyzer with mocked Redis cache."""
    mock_client, cache_store = mock_redis_client
    
    # Mock redis_client module
    with patch('app.services.analyzer.redis_client') as mock_redis:
        mock_redis._ensure_connection = Mock(return_value=True)
        mock_redis.get_explanation = Mock(side_effect=lambda ph: cache_store.get(f"explanation:{ph}"))
        mock_redis.get_evaluation = Mock(side_effect=lambda ph: cache_store.get(f"evaluation:{ph}"))
        mock_redis.get_patterns = Mock(side_effect=lambda ph: cache_store.get(f"patterns:{ph}"))
        mock_redis.set_explanation = Mock(side_effect=lambda ph, exp, ttl=None: cache_store.update({f"explanation:{ph}": exp}) or True)
        mock_redis.set_evaluation = Mock(side_effect=lambda ph, eval_val, ttl=None: cache_store.update({f"evaluation:{ph}": eval_val}) or True)
        mock_redis.set_patterns = Mock(side_effect=lambda ph, patterns, ttl=None: cache_store.update({f"patterns:{ph}": patterns}) or True)
        
        # Mock Stockfish to return quickly
        with patch('app.services.analyzer.stockfish_client') as mock_stockfish:
            mock_stockfish.get_evaluation = Mock(return_value=50.0)  # 0.5 pawns
            mock_stockfish.analyze_position = Mock(return_value={
                "best_move": "e2e4",
                "alternatives": []
            })
            
            analyzer = GameAnalyzer()
            yield analyzer, cache_store


@pytest.mark.asyncio
@pytest.mark.integration
class TestCachePerformance:
    """Test cache performance requirements."""
    
    async def test_cache_hit_performance(self, analyzer_with_mock_cache):
        """Test that cache hits return in <100ms."""
        analyzer, cache_store = analyzer_with_mock_cache
        
        # Setup: Pre-populate cache with analysis result
        fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        move = "e4"
        
        board = chess.Board(fen)
        position_hash = get_position_hash(board)
        
        # Pre-populate cache
        cache_store[f"explanation:{position_hash}"] = "This is a cached explanation"
        cache_store[f"evaluation:{position_hash}"] = 50.0
        
        board_after = board.copy()
        board_after.push_san(move)
        position_hash_after = get_position_hash(board_after)
        cache_store[f"evaluation:{position_hash_after}"] = 55.0
        
        # Measure cache hit performance
        start_time = time.time()
        result = await analyzer.analyze_single_move(fen, move)
        elapsed_time = (time.time() - start_time) * 1000  # Convert to milliseconds
        
        assert elapsed_time < 100, f"Cache hit took {elapsed_time:.2f}ms, expected <100ms"
        assert result is not None
        assert result.get("explanation") == "This is a cached explanation"
    
    async def test_cache_miss_performance(self, analyzer_with_mock_cache):
        """Test that cache misses return in <2s (with shallow depth)."""
        analyzer, cache_store = analyzer_with_mock_cache
        
        # Clear cache to ensure miss
        cache_store.clear()
        
        fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        move = "e4"
        
        # Measure cache miss performance with shallow depth
        start_time = time.time()
        result = await analyzer.analyze_single_move(fen, move, shallow=True)
        elapsed_time = (time.time() - start_time) * 1000  # Convert to milliseconds
        
        assert elapsed_time < 2000, f"Cache miss took {elapsed_time:.2f}ms, expected <2000ms"
        assert result is not None
        assert "explanation" in result
        assert "evaluation" in result
    
    async def test_cache_hit_vs_miss_performance_difference(self, analyzer_with_mock_cache):
        """Test that cache hits are significantly faster than cache misses."""
        analyzer, cache_store = analyzer_with_mock_cache
        
        fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        move = "e4"
        
        board = chess.Board(fen)
        position_hash = get_position_hash(board)
        
        # Test cache miss first
        cache_store.clear()
        start_time = time.time()
        await analyzer.analyze_single_move(fen, move, shallow=True)
        cache_miss_time = (time.time() - start_time) * 1000
        
        # Now test cache hit
        start_time = time.time()
        result = await analyzer.analyze_single_move(fen, move, shallow=True)
        cache_hit_time = (time.time() - start_time) * 1000
        
        # Cache hit should be at least 10x faster
        assert cache_hit_time < cache_miss_time / 10, \
            f"Cache hit ({cache_hit_time:.2f}ms) should be much faster than cache miss ({cache_miss_time:.2f}ms)"
        assert cache_hit_time < 100, f"Cache hit took {cache_hit_time:.2f}ms, expected <100ms"
    
    async def test_multiple_cache_hits_performance(self, analyzer_with_mock_cache):
        """Test that multiple cache hits maintain <100ms performance."""
        analyzer, cache_store = analyzer_with_mock_cache
        
        # Pre-populate cache with multiple positions
        positions = [
            ("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", "e4"),
            ("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1", "e5"),
            ("rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2", "Nf3"),
        ]
        
        # Pre-populate cache
        for fen, move in positions:
            board = chess.Board(fen)
            position_hash = get_position_hash(board)
            cache_store[f"explanation:{position_hash}"] = f"Explanation for {move}"
            cache_store[f"evaluation:{position_hash}"] = 50.0
            
            board_after = board.copy()
            board_after.push_san(move)
            position_hash_after = get_position_hash(board_after)
            cache_store[f"evaluation:{position_hash_after}"] = 55.0
        
        # Test multiple cache hits
        times = []
        for fen, move in positions:
            start_time = time.time()
            await analyzer.analyze_single_move(fen, move)
            elapsed_time = (time.time() - start_time) * 1000
            times.append(elapsed_time)
        
        # All cache hits should be <100ms
        max_time = max(times)
        avg_time = sum(times) / len(times)
        
        assert max_time < 100, f"Max cache hit time: {max_time:.2f}ms, expected <100ms"
        assert avg_time < 50, f"Avg cache hit time: {avg_time:.2f}ms, expected <50ms"
    
    async def test_cache_miss_with_default_depth(self, analyzer_with_mock_cache):
        """Test cache miss performance with default depth (<2s)."""
        analyzer, cache_store = analyzer_with_mock_cache
        
        # Clear cache
        cache_store.clear()
        
        fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        move = "e4"
        
        # Measure cache miss with default depth
        start_time = time.time()
        result = await analyzer.analyze_single_move(fen, move)
        elapsed_time = (time.time() - start_time) * 1000
        
        assert elapsed_time < 2000, f"Cache miss with default depth took {elapsed_time:.2f}ms, expected <2000ms"
        assert result is not None
    
    async def test_redis_cache_get_performance(self, mock_redis_client):
        """Test Redis get operation performance directly."""
        mock_client, cache_store = mock_redis_client
        
        # Pre-populate cache
        cache_store["test:key"] = "test_value"
        
        # Measure Redis get performance
        redis_client = RedisClient()
        redis_client.client = mock_client
        
        start_time = time.time()
        value = redis_client.get_explanation("key")
        elapsed_time = (time.time() - start_time) * 1000
        
        # Redis get should be very fast (<10ms typically)
        assert elapsed_time < 10, f"Redis get took {elapsed_time:.2f}ms, expected <10ms"
        assert value == "test_value"
    
    async def test_redis_cache_set_performance(self, mock_redis_client):
        """Test Redis set operation performance directly."""
        mock_client, cache_store = mock_redis_client
        
        redis_client = RedisClient()
        redis_client.client = mock_client
        
        start_time = time.time()
        redis_client.set_explanation("test_key", "test_explanation")
        elapsed_time = (time.time() - start_time) * 1000
        
        # Redis set should be very fast (<10ms typically)
        assert elapsed_time < 10, f"Redis set took {elapsed_time:.2f}ms, expected <10ms"
        assert cache_store.get("explanation:test_key") == "test_explanation"

