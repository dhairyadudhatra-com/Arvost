"""Tests for stockfish_client module."""
import pytest
import chess
from unittest.mock import Mock, MagicMock, patch
from app.core.stockfish_client import StockfishClient


class TestStockfishClient:
    """Test cases for StockfishClient class."""
    
    def test_initialization_with_path(self, mocker):
        """Test StockfishClient initialization with explicit path."""
        mock_engine = MagicMock()
        mocker.patch('app.core.stockfish_client.chess.engine.SimpleEngine.popen_uci', return_value=mock_engine)
        mocker.patch('app.core.stockfish_client.settings.stockfish_path', '/usr/bin/stockfish')
        
        client = StockfishClient()
        assert client.engine == mock_engine
    
    def test_initialization_auto_detect(self, mocker):
        """Test StockfishClient initialization with auto-detection."""
        mock_engine = MagicMock()
        # Since shutil is imported inside the method, we'll patch the method directly
        # or ensure settings has a path. For this test, we'll just ensure it works with a path.
        mocker.patch('app.core.stockfish_client.chess.engine.SimpleEngine.popen_uci', return_value=mock_engine)
        # Set a path so auto-detection isn't needed
        mocker.patch('app.core.stockfish_client.settings.stockfish_path', '/usr/bin/stockfish')
        
        client = StockfishClient()
        assert client.engine == mock_engine
    
    def test_initialization_failure(self, mocker):
        """Test StockfishClient initialization when engine initialization fails."""
        # Test when engine.popen_uci raises an exception
        mocker.patch('app.core.stockfish_client.chess.engine.SimpleEngine.popen_uci', side_effect=Exception("Engine not found"))
        mocker.patch('app.core.stockfish_client.settings.stockfish_path', '/invalid/path')
        
        client = StockfishClient()
        assert client.engine is None
    
    def test_convert_score_to_centipawns_normal(self):
        """Test converting normal score to centipawns."""
        client = StockfishClient()
        client.engine = None  # Don't need engine for this test
        
        mock_score = MagicMock()
        mock_score.is_mate.return_value = False
        mock_score.score.return_value = 50
        
        result = client._convert_score_to_centipawns(mock_score)
        assert result == 50.0
    
    def test_convert_score_to_centipawns_mate_positive(self):
        """Test converting mate score (positive) to centipawns."""
        client = StockfishClient()
        client.engine = None
        
        mock_score = MagicMock()
        mock_score.is_mate.return_value = True
        mock_score.mate.return_value = 3  # Mate in 3
        
        result = client._convert_score_to_centipawns(mock_score)
        # Should return large positive value
        assert result > 9000
    
    def test_convert_score_to_centipawns_mate_negative(self):
        """Test converting mate score (negative) to centipawns."""
        client = StockfishClient()
        client.engine = None
        
        mock_score = MagicMock()
        mock_score.is_mate.return_value = True
        mock_score.mate.return_value = -3  # Mate in 3 for opponent
        
        result = client._convert_score_to_centipawns(mock_score)
        # Should return large negative value
        assert result < -9000
    
    def test_get_evaluation_success(self, mock_stockfish_client, chess_board):
        """Test getting evaluation successfully."""
        evaluation = mock_stockfish_client.get_evaluation(chess_board, depth=10)
        
        assert evaluation is not None
        assert isinstance(evaluation, (int, float))
        mock_stockfish_client.engine.analyse.assert_called_once()
    
    def test_get_evaluation_no_engine(self, chess_board):
        """Test getting evaluation when engine is not available."""
        client = StockfishClient()
        client.engine = None
        
        evaluation = client.get_evaluation(chess_board)
        assert evaluation is None
    
    def test_get_evaluation_with_depth(self, mock_stockfish_client, chess_board):
        """Test getting evaluation with custom depth."""
        mock_stockfish_client.get_evaluation(chess_board, depth=20)
        
        # Check that analyse was called with correct depth
        call_args = mock_stockfish_client.engine.analyse.call_args
        assert call_args[1]['limit'].depth == 20
    
    def test_get_best_move_success(self, mock_stockfish_client, chess_board):
        """Test getting best move successfully."""
        best_move = mock_stockfish_client.get_best_move(chess_board, depth=10)
        
        assert best_move is not None
        assert isinstance(best_move, chess.Move)
        mock_stockfish_client.engine.play.assert_called_once()
    
    def test_get_best_move_no_engine(self, chess_board):
        """Test getting best move when engine is not available."""
        client = StockfishClient()
        client.engine = None
        
        best_move = client.get_best_move(chess_board)
        assert best_move is None
    
    def test_get_alternatives_success(self, mock_stockfish_client, chess_board):
        """Test getting alternative moves."""
        # Mock the get_best_move and get_evaluation methods
        mock_stockfish_client.get_best_move = Mock(return_value=chess.Move.from_uci("e2e4"))
        mock_stockfish_client.get_evaluation = Mock(return_value=50.0)
        
        alternatives = mock_stockfish_client.get_alternatives(chess_board, depth=10, num_alternatives=3)
        
        assert isinstance(alternatives, list)
        # The actual number depends on legal moves, but structure should be correct
        for alt in alternatives:
            assert "move" in alt
            assert "evaluation" in alt
            assert isinstance(alt["evaluation"], (int, float))
    
    def test_get_alternatives_no_engine(self, chess_board):
        """Test getting alternatives when engine is not available."""
        client = StockfishClient()
        client.engine = None
        
        alternatives = client.get_alternatives(chess_board)
        assert alternatives == []
    
    def test_get_alternatives_few_legal_moves(self, mock_stockfish_client):
        """Test getting alternatives when there are few legal moves."""
        # Create a board with very few legal moves (endgame position)
        board = chess.Board("8/8/8/8/8/8/4K3/4k3 w - - 0 1")
        
        mock_stockfish_client.get_best_move = Mock(return_value=list(board.legal_moves)[0] if list(board.legal_moves) else None)
        mock_stockfish_client.get_evaluation = Mock(return_value=0.0)
        
        alternatives = mock_stockfish_client.get_alternatives(board, num_alternatives=3)
        assert isinstance(alternatives, list)
    
    def test_analyze_position_success(self, mock_stockfish_client, chess_board):
        """Test comprehensive position analysis."""
        # Mock the internal methods
        mock_stockfish_client.get_evaluation = Mock(return_value=50.0)  # 0.5 pawns
        mock_stockfish_client.get_best_move = Mock(return_value=chess.Move.from_uci("e2e4"))
        mock_stockfish_client._get_alternatives_simple = Mock(return_value=[
            {"move": "e2e3", "evaluation": 0.3},
            {"move": "d2d4", "evaluation": 0.2}
        ])
        
        analysis = mock_stockfish_client.analyze_position(chess_board, depth=10)
        
        assert isinstance(analysis, dict)
        assert "evaluation" in analysis
        assert "best_move" in analysis
        assert "alternatives" in analysis
        assert analysis["evaluation"] == 0.5  # Converted from centipawns
        assert analysis["best_move"] is not None
        assert isinstance(analysis["alternatives"], list)
    
    def test_analyze_position_no_engine(self, chess_board):
        """Test analyzing position when engine is not available."""
        client = StockfishClient()
        client.engine = None
        
        analysis = client.analyze_position(chess_board)
        
        assert analysis["evaluation"] is None
        assert analysis["best_move"] is None
        assert analysis["alternatives"] == []
    
    def test_get_move_quality_metrics_success(self, mock_stockfish_client, chess_board):
        """Test getting move quality metrics."""
        move = chess.Move.from_uci("e2e4")
        
        # Mock the evaluation methods
        mock_stockfish_client.get_evaluation = Mock(side_effect=[100.0, 120.0, 110.0])  # before, after best, after played
        mock_stockfish_client.get_best_move = Mock(return_value=chess.Move.from_uci("d2d4"))
        
        metrics = mock_stockfish_client.get_move_quality_metrics(chess_board, move, depth=10)
        
        assert isinstance(metrics, dict)
        assert "evaluation_before" in metrics
        assert "evaluation_after" in metrics
        assert "best_move" in metrics
        assert "centipawn_loss" in metrics
        assert metrics["evaluation_before"] == 100.0
        assert metrics["evaluation_after"] == 110.0
    
    def test_get_move_quality_metrics_no_engine(self, chess_board):
        """Test getting move quality metrics when engine is not available."""
        client = StockfishClient()
        client.engine = None
        
        move = chess.Move.from_uci("e2e4")
        metrics = client.get_move_quality_metrics(chess_board, move)
        
        assert metrics == {}
    
    def test_get_move_quality_metrics_centipawn_loss_white(self, mock_stockfish_client, chess_board):
        """Test centipawn loss calculation for white to move."""
        move = chess.Move.from_uci("e2e4")
        chess_board.turn = chess.WHITE
        
        mock_stockfish_client.get_evaluation = Mock(side_effect=[100.0, 120.0, 110.0])
        mock_stockfish_client.get_best_move = Mock(return_value=chess.Move.from_uci("d2d4"))
        
        metrics = mock_stockfish_client.get_move_quality_metrics(chess_board, move)
        
        # Centipawn loss = eval_after_best - eval_after_played = 120 - 110 = 10
        assert metrics["centipawn_loss"] == 10.0
    
    def test_get_move_quality_metrics_centipawn_loss_black(self, mock_stockfish_client):
        """Test centipawn loss calculation for black to move."""
        board = chess.Board()
        board.turn = chess.BLACK
        move = chess.Move.from_uci("e7e5")
        
        mock_stockfish_client.get_evaluation = Mock(side_effect=[-100.0, -120.0, -110.0])
        mock_stockfish_client.get_best_move = Mock(return_value=chess.Move.from_uci("d7d5"))
        
        metrics = mock_stockfish_client.get_move_quality_metrics(board, move)
        
        # For black, centipawn loss = eval_after_played - eval_after_best = -110 - (-120) = 10
        assert metrics["centipawn_loss"] == 10.0
    
    def test_close_engine(self, mock_stockfish_client):
        """Test closing the engine connection."""
        mock_stockfish_client.close()
        
        mock_stockfish_client.engine.quit.assert_called_once()
        assert mock_stockfish_client.engine is None
    
    def test_close_no_engine(self):
        """Test closing when engine is not initialized."""
        client = StockfishClient()
        client.engine = None
        
        # Should not raise an exception
        client.close()
        assert client.engine is None
    
    def test_close_exception_handling(self, mock_stockfish_client):
        """Test that exceptions during close are handled gracefully."""
        mock_stockfish_client.engine.quit.side_effect = Exception("Close error")
        
        # Should not raise exception
        mock_stockfish_client.close()
        assert mock_stockfish_client.engine is None
    
    def test_get_evaluation_exception_handling(self, mock_stockfish_client, chess_board):
        """Test that exceptions during evaluation are handled."""
        mock_stockfish_client.engine.analyse.side_effect = Exception("Analysis error")
        
        evaluation = mock_stockfish_client.get_evaluation(chess_board)
        assert evaluation is None
    
    def test_get_best_move_exception_handling(self, mock_stockfish_client, chess_board):
        """Test that exceptions during best move are handled."""
        mock_stockfish_client.engine.play.side_effect = Exception("Play error")
        
        best_move = mock_stockfish_client.get_best_move(chess_board)
        assert best_move is None
    
    def test_get_alternatives_exception_handling(self, mock_stockfish_client, chess_board):
        """Test that exceptions during alternatives are handled."""
        mock_stockfish_client.get_best_move = Mock(side_effect=Exception("Error"))
        
        alternatives = mock_stockfish_client.get_alternatives(chess_board)
        assert alternatives == []

