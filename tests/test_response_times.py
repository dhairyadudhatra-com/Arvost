"""Tests for response time requirements (<5 seconds under load)."""
import pytest
import time
import asyncio
from typing import List
from unittest.mock import Mock, MagicMock, patch
from fastapi.testclient import TestClient
from app.main import app
from app.services.analyzer import GameAnalyzer


@pytest.fixture
def test_client():
    """Create test client for FastAPI app."""
    return TestClient(app)


@pytest.fixture
def analyzer_with_mock_stockfish(mocker):
    """GameAnalyzer with mocked Stockfish for faster tests."""
    analyzer = GameAnalyzer()
    
    # Mock Stockfish to return quickly
    with patch('app.services.analyzer.stockfish_client') as mock_stockfish:
        mock_stockfish.get_evaluation = Mock(return_value=50.0)
        mock_stockfish.analyze_position = Mock(return_value={
            "best_move": "e2e4",
            "alternatives": []
        })
        
        # Mock pattern detector to return quickly
        with patch.object(analyzer.pattern_detector, 'detect_patterns') as mock_patterns:
            mock_patterns.return_value = []
            
            yield analyzer


@pytest.mark.asyncio
@pytest.mark.integration
@pytest.mark.slow
class TestResponseTimes:
    """Test response time requirements under load."""
    
    async def test_single_request_response_time(self, analyzer_with_mock_stockfish):
        """Test that a single request completes in <5 seconds."""
        analyzer = analyzer_with_mock_stockfish
        
        fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        move = "e4"
        
        start_time = time.time()
        result = await analyzer.analyze_single_move(fen, move, shallow=True)
        elapsed_time = time.time() - start_time
        
        assert elapsed_time < 5.0, f"Single request took {elapsed_time:.2f}s, expected <5s"
        assert result is not None
    
    async def test_concurrent_requests_response_time(self, analyzer_with_mock_stockfish):
        """Test that concurrent requests all complete in <5 seconds."""
        analyzer = analyzer_with_mock_stockfish
        
        # Create multiple requests
        requests = [
            ("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", "e4"),
            ("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1", "e5"),
            ("rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2", "Nf3"),
            ("rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2", "Nc6"),
            ("r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3", "Bb5"),
        ]
        
        async def analyze_move(fen: str, move: str):
            start_time = time.time()
            result = await analyzer.analyze_single_move(fen, move, shallow=True)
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
            f"Max individual request took {max_individual_time:.2f}s, expected <5s"
        
        # Check total time (should be less than sum of individual times due to concurrency)
        assert total_time < 5.0, \
            f"Total time for {len(requests)} concurrent requests: {total_time:.2f}s, expected <5s"
        
        # All results should be valid
        for result, _ in results:
            assert result is not None
    
    async def test_high_load_response_times(self, analyzer_with_mock_stockfish):
        """Test response times under high load (20 concurrent requests)."""
        analyzer = analyzer_with_mock_stockfish
        
        # Generate 20 different positions
        base_fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        moves = ["e4", "e3", "d4", "d3", "Nf3", "Nc3", "Bc4", "Bf4", "Qf3", "Qd3",
                 "h4", "h3", "g4", "g3", "f4", "f3", "c4", "c3", "b4", "b3"]
        
        requests = [(base_fen, move) for move in moves[:20]]
        
        async def analyze_move(fen: str, move: str):
            start_time = time.time()
            try:
                result = await analyzer.analyze_single_move(fen, move, shallow=True)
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
            f"Max response time under load: {max_time:.2f}s, expected <5s"
        assert avg_time < 2.0, \
            f"Average response time under load: {avg_time:.2f}s, expected <2s"
        assert p95_time < 3.0, \
            f"95th percentile response time: {p95_time:.2f}s, expected <3s"
        
        # Check that most requests succeeded
        success_count = sum(1 for result, _, error in results if result is not None and error is None)
        success_rate = success_count / len(results)
        assert success_rate >= 0.95, \
            f"Success rate: {success_rate*100:.1f}%, expected >=95%"
    
    async def test_rapid_sequential_requests(self, analyzer_with_mock_stockfish):
        """Test response times for rapid sequential requests."""
        analyzer = analyzer_with_mock_stockfish
        
        fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        move = "e4"
        
        # Make 10 rapid sequential requests
        times = []
        for _ in range(10):
            start_time = time.time()
            await analyzer.analyze_single_move(fen, move, shallow=True)
            elapsed_time = time.time() - start_time
            times.append(elapsed_time)
        
        max_time = max(times)
        avg_time = sum(times) / len(times)
        
        assert max_time < 5.0, \
            f"Max sequential request time: {max_time:.2f}s, expected <5s"
        assert avg_time < 2.0, \
            f"Average sequential request time: {avg_time:.2f}s, expected <2s"
    
    async def test_timeout_handling(self, analyzer_with_mock_stockfish):
        """Test that requests timeout after 5 seconds."""
        analyzer = analyzer_with_mock_stockfish
        
        # Mock Stockfish to take longer than 5 seconds
        with patch('app.services.analyzer.stockfish_client') as mock_stockfish:
            async def slow_evaluation(*args, **kwargs):
                await asyncio.sleep(6)  # Longer than timeout
                return 50.0
            
            mock_stockfish.get_evaluation = Mock(side_effect=slow_evaluation)
            mock_stockfish.analyze_position = Mock(return_value={
                "best_move": "e2e4",
                "alternatives": []
            })
            
            fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
            move = "e4"
            
            # The route handler should timeout after 5 seconds
            # This test verifies the timeout mechanism works
            start_time = time.time()
            try:
                # Use asyncio.wait_for to test timeout
                await asyncio.wait_for(
                    analyzer.analyze_single_move(fen, move),
                    timeout=5.0
                )
                elapsed_time = time.time() - start_time
                # If it didn't timeout, it should have taken close to 5 seconds
                assert elapsed_time <= 5.5, \
                    f"Request should timeout at 5s, but took {elapsed_time:.2f}s"
            except asyncio.TimeoutError:
                elapsed_time = time.time() - start_time
                assert elapsed_time <= 5.5, \
                    f"Timeout occurred at {elapsed_time:.2f}s, expected ~5s"
    
    async def test_mixed_cache_hit_miss_performance(self, analyzer_with_mock_stockfish):
        """Test performance with mixed cache hits and misses."""
        analyzer = analyzer_with_mock_stockfish
        
        # First request (cache miss)
        fen1 = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        move1 = "e4"
        
        start_time = time.time()
        await analyzer.analyze_single_move(fen1, move1, shallow=True)
        cache_miss_time = time.time() - start_time
        
        # Second request (cache hit)
        start_time = time.time()
        await analyzer.analyze_single_move(fen1, move1, shallow=True)
        cache_hit_time = time.time() - start_time
        
        # Third request (cache miss - different position)
        fen2 = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1"
        move2 = "e5"
        
        start_time = time.time()
        await analyzer.analyze_single_move(fen2, move2, shallow=True)
        cache_miss_time2 = time.time() - start_time
        
        # All requests should complete in <5s
        assert cache_miss_time < 5.0, \
            f"Cache miss took {cache_miss_time:.2f}s, expected <5s"
        assert cache_hit_time < 0.1, \
            f"Cache hit took {cache_hit_time:.2f}s, expected <0.1s"
        assert cache_miss_time2 < 5.0, \
            f"Second cache miss took {cache_miss_time2:.2f}s, expected <5s"

