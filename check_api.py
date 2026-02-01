#!/usr/bin/env python3
"""
Quick script to check API behavior.

Usage:
    python check_api.py

Make sure the backend is running first:
    docker compose up -d
    # or
    python run.py
"""
import requests
import json
import sys
from typing import Optional

BASE_URL = "http://localhost:8000/api/v1"


def print_header(text: str):
    """Print a formatted header."""
    print(f"\n{'='*70}")
    print(f"  {text}")
    print(f"{'='*70}")


def print_response(response: requests.Response, show_body: bool = True):
    """Print formatted response information."""
    print(f"\nStatus Code: {response.status_code}")
    print(f"Headers: {dict(response.headers)}")
    if show_body:
        try:
            body = response.json()
            print(f"Response Body:\n{json.dumps(body, indent=2)}")
        except:
            print(f"Response Body (text): {response.text[:500]}")


def test_health():
    """Test health endpoint."""
    print_header("1. Testing Health Endpoint")
    print("GET /api/v1/health")
    
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        print_response(response)
        return response.status_code == 200
    except requests.exceptions.ConnectionError:
        print("\n❌ ERROR: Cannot connect to backend!")
        print("   Make sure the backend is running:")
        print("   - docker compose up -d")
        print("   - or: python run.py")
        return False
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        return False


def test_analyze_game():
    """Test game analysis endpoint."""
    print_header("2. Testing Game Analysis (POST /api/v1/analyze)")
    
    pgn = """[Event "Test Game"]
[Site "Local"]
[Date "2024.01.01"]
[Round "1"]
[White "Test White"]
[Black "Test Black"]
[Result "*"]

1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7"""
    
    print("Request Body:")
    print(f"  PGN: {pgn[:80]}...")
    
    try:
        response = requests.post(
            f"{BASE_URL}/analyze",
            json={"pgn": pgn},
            timeout=120  # Analysis can take time
        )
        print_response(response)
        
        if response.status_code == 200:
            result = response.json()
            game_id = result.get('game_id')
            print(f"\n✅ Analysis successful!")
            print(f"   Game ID: {game_id}")
            print(f"   Moves analyzed: {len(result.get('moves', []))}")
            return game_id
        else:
            print(f"\n❌ Analysis failed with status {response.status_code}")
            return None
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        return None


def test_get_analysis(game_id: Optional[str]):
    """Test retrieving stored analysis."""
    print_header("3. Testing Get Analysis (GET /api/v1/analysis/{game_id})")
    
    if not game_id:
        print("⚠️  Skipping - no game_id from previous test")
        return
    
    print(f"GET /api/v1/analysis/{game_id}")
    
    try:
        response = requests.get(f"{BASE_URL}/analysis/{game_id}", timeout=10)
        print_response(response)
        
        if response.status_code == 200:
            print("\n✅ Retrieved analysis successfully!")
        elif response.status_code == 404:
            print("\n⚠️  Game not found (might not be persisted yet)")
        else:
            print(f"\n❌ Failed with status {response.status_code}")
    except Exception as e:
        print(f"\n❌ ERROR: {e}")


def test_analyze_single_move():
    """Test single move analysis."""
    print_header("4. Testing Single Move Analysis (POST /api/v1/analyze/move)")
    
    fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    move = "e4"
    
    print("Request Body:")
    print(f"  FEN: {fen}")
    print(f"  Move: {move}")
    
    try:
        response = requests.post(
            f"{BASE_URL}/analyze/move",
            json={"fen": fen, "move": move},
            timeout=60
        )
        print_response(response)
        
        if response.status_code == 200:
            print("\n✅ Single move analysis successful!")
        else:
            print(f"\n❌ Failed with status {response.status_code}")
    except Exception as e:
        print(f"\n❌ ERROR: {e}")


def test_error_cases():
    """Test error handling."""
    print_header("5. Testing Error Handling")
    
    # Test 1: Empty request
    print("\n5a. Testing empty request (should return 422)")
    try:
        response = requests.post(
            f"{BASE_URL}/analyze",
            json={},
            timeout=10
        )
        print(f"Status: {response.status_code}")
        if response.status_code == 422:
            print("✅ Correctly returned validation error")
        else:
            print(f"⚠️  Unexpected status: {response.status_code}")
        print_response(response, show_body=False)
    except Exception as e:
        print(f"❌ ERROR: {e}")
    
    # Test 2: Invalid game ID
    print("\n5b. Testing invalid game ID (should return 404)")
    try:
        response = requests.get(
            f"{BASE_URL}/analysis/invalid-uuid",
            timeout=10
        )
        print(f"Status: {response.status_code}")
        if response.status_code in [400, 404]:
            print("✅ Correctly handled invalid game ID")
        else:
            print(f"⚠️  Unexpected status: {response.status_code}")
        print_response(response, show_body=False)
    except Exception as e:
        print(f"❌ ERROR: {e}")
    
    # Test 3: Invalid PGN
    print("\n5c. Testing invalid PGN (should return 400)")
    try:
        response = requests.post(
            f"{BASE_URL}/analyze",
            json={"pgn": "this is not valid pgn"},
            timeout=10
        )
        print(f"Status: {response.status_code}")
        if response.status_code == 400:
            print("✅ Correctly handled invalid PGN")
        else:
            print(f"⚠️  Unexpected status: {response.status_code}")
        print_response(response, show_body=False)
    except Exception as e:
        print(f"❌ ERROR: {e}")


def main():
    """Run all API behavior checks."""
    print("\n" + "="*70)
    print("  Chess Game Review API - Behavior Check")
    print("="*70)
    
    # Test health first
    if not test_health():
        print("\n❌ Backend is not running. Please start it first.")
        sys.exit(1)
    
    # Test game analysis
    game_id = test_analyze_game()
    
    # Test retrieving analysis
    test_get_analysis(game_id)
    
    # Test single move analysis
    test_analyze_single_move()
    
    # Test error cases
    test_error_cases()
    
    # Summary
    print_header("Summary")
    print("✅ All API behavior checks completed!")
    print("\nYou can also:")
    print("  - View interactive docs: http://localhost:8000/docs")
    print("  - Check logs: docker compose logs -f backend")


if __name__ == "__main__":
    main()

