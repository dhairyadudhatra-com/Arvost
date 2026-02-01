"""Test real API endpoint performance with HTTP requests."""
import pytest
import time
import requests
import asyncio
from typing import List, Tuple


API_BASE_URL = "http://localhost:8000/api/v1"


@pytest.fixture(scope="module")
def api_base_url():
    """API base URL."""
    return API_BASE_URL


@pytest.fixture(autouse=True)
def check_api_available(api_base_url):
    """Skip tests if API is not available."""
    try:
        response = requests.get(f"{api_base_url}/health", timeout=2)
        if response.status_code != 200:
            pytest.skip("API is not available")
    except requests.exceptions.RequestException:
        pytest.skip("API is not available")


@pytest.mark.integration
@pytest.mark.slow
class TestAPIEndpointPerformance:
    """Test real API endpoint performance."""
    
    def test_single_move_analysis_response_time(self, api_base_url):
        """Test that single move analysis endpoint responds in <5s."""
        url = f"{api_base_url}/analyze/move"
        payload = {
            "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "move": "e4"
        }
        
        start_time = time.time()
        response = requests.post(url, json=payload, params={"shallow": True}, timeout=10)
        elapsed_time = time.time() - start_time
        
        assert response.status_code == 200, \
            f"API returned status {response.status_code}: {response.text}"
        assert elapsed_time < 5.0, \
            f"API response took {elapsed_time:.2f}s, expected <5s"
        
        data = response.json()
        assert "explanation" in data
        assert "evaluation" in data
    
    def test_single_move_analysis_cache_hit_performance(self, api_base_url):
        """Test that cached move analysis responds in <100ms."""
        url = f"{api_base_url}/analyze/move"
        payload = {
            "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "move": "e4"
        }
        
        # First request (populate cache)
        response1 = requests.post(url, json=payload, params={"shallow": True}, timeout=10)
        assert response1.status_code == 200
        
        # Second request (cache hit)
        start_time = time.time()
        response2 = requests.post(url, json=payload, params={"shallow": True}, timeout=10)
        elapsed_time = (time.time() - start_time) * 1000  # Convert to milliseconds
        
        assert response2.status_code == 200
        assert elapsed_time < 100, \
            f"API cache hit took {elapsed_time:.2f}ms, expected <100ms"
    
    def test_concurrent_api_requests(self, api_base_url):
        """Test that concurrent API requests all complete in <5s."""
        url = f"{api_base_url}/analyze/move"
        requests_data = [
            {
                "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
                "move": "e4"
            },
            {
                "fen": "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1",
                "move": "e5"
            },
            {
                "fen": "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2",
                "move": "Nf3"
            },
        ]
        
        def make_request(payload):
            start_time = time.time()
            response = requests.post(
                url, 
                json=payload, 
                params={"shallow": True}, 
                timeout=10
            )
            elapsed_time = time.time() - start_time
            return response, elapsed_time
        
        # Run requests concurrently
        start_time = time.time()
        with requests.Session() as session:
            # Use ThreadPoolExecutor for concurrent requests
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
                futures = [executor.submit(make_request, payload) for payload in requests_data]
                results = [future.result() for future in concurrent.futures.as_completed(futures)]
        total_time = time.time() - start_time
        
        # Check individual response times
        max_individual_time = max(elapsed for _, elapsed in results)
        assert max_individual_time < 5.0, \
            f"Max individual API request took {max_individual_time:.2f}s, expected <5s"
        
        # Check all responses are successful
        for response, _ in results:
            assert response.status_code == 200, \
                f"API request failed with status {response.status_code}"
    
    def test_api_timeout_handling(self, api_base_url):
        """Test that API properly handles timeout (5s max)."""
        url = f"{api_base_url}/analyze/move"
        payload = {
            "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "move": "e4"
        }
        
        start_time = time.time()
        response = requests.post(url, json=payload, timeout=6)  # Slightly longer than API timeout
        elapsed_time = time.time() - start_time
        
        # Should either succeed quickly or timeout
        if response.status_code == 504:
            # Timeout response
            assert elapsed_time <= 6.0, \
                f"Timeout occurred at {elapsed_time:.2f}s, expected ~5s"
        else:
            # Success response
            assert response.status_code == 200
            assert elapsed_time < 5.0, \
                f"Request completed in {elapsed_time:.2f}s, expected <5s"

