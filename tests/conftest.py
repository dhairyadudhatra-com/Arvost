"""Pytest configuration and fixtures."""
import pytest
import chess
from unittest.mock import Mock, MagicMock
from app.core.stockfish_client import StockfishClient


@pytest.fixture
def sample_pgn():
    """Sample PGN string for testing."""
    return """[Event "Test Game"]
[Site "Test"]
[Date "2023.01.01"]
[Round "1"]
[White "Test Player 1"]
[Black "Test Player 2"]
[Result "1-0"]

1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 6. Re1 b5 7. Bb3 d6 8. c3 O-O 9. h3 Nb8 10. d4 Nbd7 11. c4 c6 12. cxb5 axb5 13. Nc3 Bb7 14. Bg5 b4 15. Nb1 h6 16. Bh4 c5 17. dxe5 Nxe4 18. Bxe7 Qxe7 19. exd6 Qf6 20. Nbd2 Nxd6 21. Nc4 Nxc4 22. Bxc4 Nb6 23. Ne5 Rae8 24. Bxf7+ Rxf7 25. Nxf7 Rxe1+ 26. Qxe1 Qxf7 27. Qe3 Qf5 28. Qxa7 Nxa7 29. b3 Kh7 30. a4 Kg6 31. a5 Nf6 32. a6 Ne4 33. a7 Nc5 34. a8=Q 1-0"""


@pytest.fixture
def minimal_pgn():
    """Minimal PGN string for testing."""
    return """[White "Player1"]
[Black "Player2"]
[Result "*"]

1. e4 e5 2. Nf3 Nc6 3. Bb5"""


@pytest.fixture
def invalid_pgn():
    """Invalid PGN string for testing."""
    return "This is not a valid PGN string"


@pytest.fixture
def standard_fen():
    """Standard starting position FEN."""
    return "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


@pytest.fixture
def custom_fen():
    """Custom position FEN for testing."""
    return "rnbqkb1r/pppp1ppp/5n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4"


@pytest.fixture
def invalid_fen():
    """Invalid FEN string for testing."""
    return "invalid fen string"


@pytest.fixture
def chess_board():
    """Standard chess board for testing."""
    return chess.Board()


@pytest.fixture
def mock_stockfish_engine(mocker):
    """Mock Stockfish engine for testing."""
    mock_engine = MagicMock()
    mock_score = MagicMock()
    mock_score.is_mate.return_value = False
    mock_score.score.return_value = 50  # 0.5 pawns advantage
    mock_score.white.return_value = mock_score
    
    mock_info = {
        "score": mock_score
    }
    
    mock_engine.analyse.return_value = mock_info
    mock_result = MagicMock()
    mock_result.move = chess.Move.from_uci("e2e4")
    mock_engine.play.return_value = mock_result
    
    return mock_engine


@pytest.fixture
def mock_stockfish_client(mocker, mock_stockfish_engine):
    """Mock StockfishClient for testing."""
    mocker.patch('app.core.stockfish_client.chess.engine.SimpleEngine.popen_uci', return_value=mock_stockfish_engine)
    client = StockfishClient()
    client.engine = mock_stockfish_engine
    return client

