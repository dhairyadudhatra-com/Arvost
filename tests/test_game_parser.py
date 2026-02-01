"""Tests for game_parser module."""
import pytest
import chess
from datetime import date
from app.core.game_parser import GameParser


class TestGameParser:
    """Test cases for GameParser class."""
    
    def test_parse_pgn_game_valid(self, sample_pgn):
        """Test parsing a valid PGN game."""
        result = GameParser.parse_pgn_game(sample_pgn)
        
        assert result is not None
        assert "pgn" in result
        assert "fen" in result
        assert "metadata" in result
        assert "moves" in result
        assert "game_object" in result
        
        # Check metadata
        assert result["metadata"]["white_player"] == "Test Player 1"
        assert result["metadata"]["black_player"] == "Test Player 2"
        assert result["metadata"]["result"] == "1-0"
        assert isinstance(result["metadata"]["date"], date)
        
        # Check moves
        assert len(result["moves"]) > 0
        assert isinstance(result["moves"][0], tuple)
        assert len(result["moves"][0]) == 3  # (move_number, move_object, san_notation)
        
        # Check game object
        assert isinstance(result["game_object"], chess.pgn.Game)
    
    def test_parse_pgn_game_minimal(self, minimal_pgn):
        """Test parsing a minimal PGN game."""
        result = GameParser.parse_pgn_game(minimal_pgn)
        
        assert result is not None
        assert len(result["moves"]) == 3
        assert result["metadata"]["white_player"] == "Player1"
        assert result["metadata"]["black_player"] == "Player2"
    
    def test_parse_pgn_game_invalid(self, invalid_pgn):
        """Test parsing an invalid PGN game."""
        result = GameParser.parse_pgn_game(invalid_pgn)
        assert result is None
    
    def test_parse_pgn_game_empty_string(self):
        """Test parsing an empty string."""
        result = GameParser.parse_pgn_game("")
        assert result is None
    
    def test_parse_pgn_game_none(self):
        """Test parsing None."""
        result = GameParser.parse_pgn_game(None)
        assert result is None
    
    def test_parse_pgn_game_with_fen_header(self):
        """Test parsing PGN with FEN header."""
        pgn_with_fen = """[FEN "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"]
[White "Player1"]
[Black "Player2"]

1. e4 e5"""
        
        result = GameParser.parse_pgn_game(pgn_with_fen)
        assert result is not None
        assert result["fen"] is not None
        assert "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR" in result["fen"]
    
    def test_parse_pgn_game_extracts_optional_fields(self):
        """Test that optional metadata fields are extracted."""
        pgn_with_optional = """[Event "Test Event"]
[Site "Test Site"]
[Round "1"]
[ECO "C60"]
[Opening "Ruy Lopez"]
[White "Player1"]
[Black "Player2"]

1. e4 e5"""
        
        result = GameParser.parse_pgn_game(pgn_with_optional)
        assert result is not None
        assert result["metadata"]["event"] == "Test Event"
        assert result["metadata"]["site"] == "Test Site"
        assert result["metadata"]["round"] == "1"
        assert result["metadata"]["eco"] == "C60"
        assert result["metadata"]["opening"] == "Ruy Lopez"
    
    def test_parse_fen_position_valid(self, standard_fen):
        """Test parsing a valid FEN position."""
        result = GameParser.parse_fen_position(standard_fen)
        
        assert result is not None
        assert "fen" in result
        assert "board" in result
        assert isinstance(result["board"], chess.Board)
        assert result["fen"] == standard_fen
    
    def test_parse_fen_position_custom(self, custom_fen):
        """Test parsing a custom FEN position."""
        result = GameParser.parse_fen_position(custom_fen)
        
        assert result is not None
        assert isinstance(result["board"], chess.Board)
        assert result["board"].fen() == custom_fen
    
    def test_parse_fen_position_invalid(self, invalid_fen):
        """Test parsing an invalid FEN position."""
        result = GameParser.parse_fen_position(invalid_fen)
        assert result is None
    
    def test_parse_fen_position_empty_string(self):
        """Test parsing an empty FEN string."""
        result = GameParser.parse_fen_position("")
        assert result is None
    
    def test_parse_fen_position_none(self):
        """Test parsing None as FEN."""
        result = GameParser.parse_fen_position(None)
        assert result is None
    
    def test_parse_date_standard_format(self):
        """Test parsing date in standard PGN format."""
        date_str = "2023.01.15"
        result = GameParser._parse_date(date_str)
        
        assert result is not None
        assert isinstance(result, date)
        assert result.year == 2023
        assert result.month == 1
        assert result.day == 15
    
    def test_parse_date_iso_format(self):
        """Test parsing date in ISO format."""
        date_str = "2023-01-15"
        result = GameParser._parse_date(date_str)
        
        assert result is not None
        assert result.year == 2023
        assert result.month == 1
        assert result.day == 15
    
    def test_parse_date_partial_month(self):
        """Test parsing date with partial month."""
        date_str = "2023.01.??"
        result = GameParser._parse_date(date_str)
        
        assert result is not None
        assert result.year == 2023
        assert result.month == 1
        assert result.day == 1  # Defaults to 1
    
    def test_parse_date_year_only(self):
        """Test parsing date with only year."""
        date_str = "2023"
        result = GameParser._parse_date(date_str)
        
        assert result is not None
        assert result.year == 2023
        assert result.month == 1  # Defaults to 1
        assert result.day == 1  # Defaults to 1
    
    def test_parse_date_empty_string(self):
        """Test parsing empty date string."""
        result = GameParser._parse_date("")
        assert result is None
    
    def test_parse_date_unknown(self):
        """Test parsing unknown date."""
        result = GameParser._parse_date("??")
        assert result is None
    
    def test_parse_date_invalid_year(self):
        """Test parsing date with invalid year."""
        result = GameParser._parse_date("999")
        assert result is None
    
    def test_parse_date_invalid_month(self):
        """Test parsing date with invalid month."""
        result = GameParser._parse_date("2023.13.01")
        assert result is None
    
    def test_parse_date_invalid_day(self):
        """Test parsing date with invalid day."""
        result = GameParser._parse_date("2023.01.32")
        assert result is None
    
    def test_validate_pgn_valid(self, sample_pgn):
        """Test validating a valid PGN."""
        assert GameParser.validate_pgn(sample_pgn) is True
    
    def test_validate_pgn_invalid(self, invalid_pgn):
        """Test validating an invalid PGN."""
        assert GameParser.validate_pgn(invalid_pgn) is False
    
    def test_validate_pgn_empty(self):
        """Test validating an empty PGN."""
        assert GameParser.validate_pgn("") is False
    
    def test_validate_pgn_none(self):
        """Test validating None as PGN."""
        assert GameParser.validate_pgn(None) is False
    
    def test_validate_fen_valid(self, standard_fen):
        """Test validating a valid FEN."""
        assert GameParser.validate_fen(standard_fen) is True
    
    def test_validate_fen_invalid(self, invalid_fen):
        """Test validating an invalid FEN."""
        assert GameParser.validate_fen(invalid_fen) is False
    
    def test_validate_fen_empty(self):
        """Test validating an empty FEN."""
        assert GameParser.validate_fen("") is False
    
    def test_validate_fen_none(self):
        """Test validating None as FEN."""
        assert GameParser.validate_fen(None) is False
    
    def test_extract_move_metadata(self, sample_pgn):
        """Test extracting move metadata from game."""
        result = GameParser.parse_pgn_game(sample_pgn)
        assert result is not None
        
        metadata = GameParser.extract_move_metadata(result["game_object"])
        
        assert isinstance(metadata, dict)
        assert "white" in metadata
        assert "black" in metadata
        assert "result" in metadata
        assert "date" in metadata
    
    def test_parse_pgn_game_no_moves(self):
        """Test parsing PGN with no moves."""
        pgn_no_moves = """[White "Player1"]
[Black "Player2"]
[Result "*"]

*"""
        
        result = GameParser.parse_pgn_game(pgn_no_moves)
        # Should still parse successfully but with no moves
        assert result is not None
        assert len(result["moves"]) == 0

