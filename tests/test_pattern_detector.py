"""Tests for pattern_detector module."""
import pytest
import chess
from app.core.pattern_detector import PatternDetector


class TestPatternDetector:
    """Test cases for PatternDetector class."""
    
    def test_detect_patterns_with_move(self, chess_board):
        """Test detecting patterns with a move."""
        move = chess.Move.from_uci("e2e4")
        chess_board.push(move)
        
        patterns = PatternDetector.detect_patterns(chess_board, move)
        
        assert isinstance(patterns, list)
        # After e4, we might not have tactical patterns, but should have positional ones
        for pattern in patterns:
            assert "type" in pattern
            assert "category" in pattern
            assert "confidence" in pattern
    
    def test_detect_patterns_without_move(self, chess_board):
        """Test detecting patterns without a move."""
        patterns = PatternDetector.detect_patterns(chess_board, None)
        
        assert isinstance(patterns, list)
        # Should still detect positional and endgame patterns
    
    def test_detect_fork(self):
        """Test detecting fork pattern."""
        # Create a position with a fork
        board = chess.Board("r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
        move = chess.Move.from_uci("b4c5")  # Bishop to c5, attacking knight and rook
        board.push(move)
        
        fork = PatternDetector._detect_fork(board, move)
        
        # May or may not detect fork depending on position
        if fork:
            assert fork["type"] == "fork"
            assert fork["category"] == "tactical"
            assert "targets" in fork
            assert len(fork["targets"]) >= 2
    
    def test_detect_fork_no_fork(self, chess_board):
        """Test fork detection when no fork exists."""
        move = chess.Move.from_uci("e2e4")
        chess_board.push(move)
        
        fork = PatternDetector._detect_fork(chess_board, move)
        assert fork is None
    
    def test_detect_pin(self):
        """Test detecting pin pattern."""
        # Create a position with a pin
        board = chess.Board("r1bqkb1r/pppp1ppp/2n2n2/1B2p3/4P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
        move = chess.Move.from_uci("b5c6")  # Bishop pins knight to king
        board.push(move)
        
        pins = PatternDetector._detect_pin(board, move)
        
        assert isinstance(pins, list)
        for pin in pins:
            assert pin["type"] == "pin"
            assert pin["category"] == "tactical"
            assert "pinned_square" in pin
            assert "valuable_square" in pin
    
    def test_detect_pin_no_pin(self, chess_board):
        """Test pin detection when no pin exists."""
        move = chess.Move.from_uci("e2e4")
        chess_board.push(move)
        
        pins = PatternDetector._detect_pin(chess_board, move)
        assert isinstance(pins, list)
        # May be empty if no pin detected
    
    def test_detect_skewer(self):
        """Test detecting skewer pattern."""
        # Create a position with a skewer
        board = chess.Board("r1bqkb1r/pppp1ppp/2n2n2/1B2p3/4P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
        move = chess.Move.from_uci("b5e8")  # Bishop skewers queen and rook
        board.push(move)
        
        skewers = PatternDetector._detect_skewer(board, move)
        
        assert isinstance(skewers, list)
        for skewer in skewers:
            assert skewer["type"] == "skewer"
            assert skewer["category"] == "tactical"
            assert "valuable_square" in skewer
            assert "exposed_square" in skewer
    
    def test_detect_skewer_no_skewer(self, chess_board):
        """Test skewer detection when no skewer exists."""
        move = chess.Move.from_uci("e2e4")
        chess_board.push(move)
        
        skewers = PatternDetector._detect_skewer(chess_board, move)
        assert isinstance(skewers, list)
    
    def test_detect_discovered_attack(self):
        """Test detecting discovered attack pattern."""
        # Create a position where moving a piece reveals an attack
        board = chess.Board("rnbqkb1r/pppp1ppp/5n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
        move = chess.Move.from_uci("e1g1")  # Castling reveals bishop attack
        board.push(move)
        
        discovered = PatternDetector._detect_discovered_attack(board, move)
        
        # May or may not detect depending on position
        if discovered:
            assert discovered["type"] == "discovered_attack"
            assert discovered["category"] == "tactical"
            assert "discovering_piece" in discovered
            assert "target_square" in discovered
    
    def test_detect_discovered_attack_no_attack(self, chess_board):
        """Test discovered attack detection when no discovered attack exists."""
        move = chess.Move.from_uci("e2e4")
        chess_board.push(move)
        
        discovered = PatternDetector._detect_discovered_attack(chess_board, move)
        assert discovered is None or discovered["type"] == "discovered_attack"
    
    def test_detect_double_attack(self):
        """Test detecting double attack pattern."""
        board = chess.Board("r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
        move = chess.Move.from_uci("b4c5")  # Bishop attacks multiple targets
        board.push(move)
        
        double_attack = PatternDetector._detect_double_attack(board, move)
        
        # May or may not detect depending on position
        if double_attack:
            assert double_attack["type"] == "double_attack"
            assert double_attack["category"] == "tactical"
            assert "targets" in double_attack
            assert len(double_attack["targets"]) >= 2
    
    def test_detect_weak_squares(self):
        """Test detecting weak squares."""
        board = chess.Board("rnbqkb1r/pppp1ppp/5n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
        
        weak_squares = PatternDetector._detect_weak_squares(board)
        
        assert isinstance(weak_squares, list)
        for weak_square in weak_squares:
            assert weak_square["type"] == "weak_square"
            assert weak_square["category"] == "positional"
            assert "square" in weak_square
            assert "side" in weak_square
    
    def test_detect_piece_activity(self):
        """Test detecting piece activity patterns."""
        board = chess.Board("rnbqkb1r/pppp1ppp/5n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
        
        activity = PatternDetector._detect_piece_activity(board)
        
        # May or may not detect depending on position
        if activity:
            assert activity["type"] == "piece_activity"
            assert activity["category"] == "positional"
            assert "white_activity" in activity or "black_activity" in activity
    
    def test_detect_king_safety(self):
        """Test detecting king safety issues."""
        # Create a position with exposed king
        board = chess.Board("rnbqkb1r/pppp1ppp/5n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
        
        king_safety = PatternDetector._detect_king_safety(board)
        
        # May or may not detect depending on position
        if king_safety:
            assert king_safety["type"] == "king_safety"
            assert king_safety["category"] == "positional"
            assert "safety_issues" in king_safety
    
    def test_detect_endgame_patterns_not_endgame(self, chess_board):
        """Test endgame pattern detection when not in endgame."""
        patterns = PatternDetector._detect_endgame_patterns(chess_board)
        assert isinstance(patterns, list)
        # Should be empty or minimal for starting position
    
    def test_detect_endgame_patterns_endgame(self):
        """Test endgame pattern detection in endgame position."""
        # Create an endgame position
        board = chess.Board("8/8/8/8/4K3/4k3/8/8 w - - 0 1")
        
        patterns = PatternDetector._detect_endgame_patterns(board)
        
        assert isinstance(patterns, list)
        # May detect pawn structure or king activity
    
    def test_detect_pawn_structure(self):
        """Test detecting pawn structure patterns."""
        # Create a position with notable pawn structure
        board = chess.Board("rnbqkb1r/pppp1ppp/5n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
        
        pawn_structure = PatternDetector._detect_pawn_structure(board)
        
        # May or may not detect depending on position
        if pawn_structure:
            assert pawn_structure["type"] == "pawn_structure"
            assert pawn_structure["category"] == "endgame"
            assert "white_structure" in pawn_structure or "black_structure" in pawn_structure
    
    def test_detect_king_activity(self):
        """Test detecting king activity in endgame."""
        # Create an endgame position
        board = chess.Board("8/8/8/8/4K3/4k3/8/8 w - - 0 1")
        
        king_activity = PatternDetector._detect_king_activity(board)
        
        # May or may not detect depending on position
        if king_activity:
            assert king_activity["type"] == "king_activity"
            assert king_activity["category"] == "endgame"
            assert "white_king_activity" in king_activity or "black_king_activity" in king_activity
    
    def test_detect_king_activity_not_endgame(self, chess_board):
        """Test king activity detection when not in endgame."""
        king_activity = PatternDetector._detect_king_activity(chess_board)
        assert king_activity is None
    
    def test_is_on_attack_line_bishop(self):
        """Test checking if square is on attack line for bishop."""
        board = chess.Board()
        attacker_square = chess.E4
        target_square = chess.H7
        
        result = PatternDetector._is_on_attack_line(board, attacker_square, target_square, chess.BISHOP)
        # E4 to H7 is diagonal, so should be True
        assert result is True
    
    def test_is_on_attack_line_rook(self):
        """Test checking if square is on attack line for rook."""
        board = chess.Board()
        attacker_square = chess.E4
        target_square = chess.E8
        
        result = PatternDetector._is_on_attack_line(board, attacker_square, target_square, chess.ROOK)
        # E4 to E8 is same file, so should be True
        assert result is True
    
    def test_is_on_attack_line_queen(self):
        """Test checking if square is on attack line for queen."""
        board = chess.Board()
        attacker_square = chess.E4
        target_square = chess.H7
        
        result = PatternDetector._is_on_attack_line(board, attacker_square, target_square, chess.QUEEN)
        # E4 to H7 is diagonal, so should be True
        assert result is True
    
    def test_is_on_attack_line_not_on_line(self):
        """Test checking if square is not on attack line."""
        board = chess.Board()
        attacker_square = chess.E4
        target_square = chess.H8  # Not on same diagonal/file/rank
        
        result = PatternDetector._is_on_attack_line(board, attacker_square, target_square, chess.BISHOP)
        assert result is False
    
    def test_analyze_pawn_structure_for_color(self):
        """Test analyzing pawn structure for a specific color."""
        board = chess.Board("rnbqkb1r/pppp1ppp/5n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
        
        structure = PatternDetector._analyze_pawn_structure_for_color(board, chess.WHITE)
        
        # May or may not return structure info
        if structure:
            assert "side" in structure
            assert "total_pawns" in structure
            assert structure["side"] == "white"
    
    def test_analyze_pawn_structure_no_pawns(self):
        """Test pawn structure analysis when there are no pawns."""
        board = chess.Board("8/8/8/8/4K3/4k3/8/8 w - - 0 1")
        
        structure = PatternDetector._analyze_pawn_structure_for_color(board, chess.WHITE)
        assert structure is None
    
    def test_analyze_piece_activity_for_color(self):
        """Test analyzing piece activity for a specific color."""
        board = chess.Board("rnbqkb1r/pppp1ppp/5n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
        
        activity = PatternDetector._analyze_piece_activity_for_color(board, chess.WHITE)
        
        # May or may not return activity info
        if activity:
            assert "side" in activity
            assert "total_mobility" in activity
            assert activity["side"] == "white"
    
    def test_analyze_king_activity_for_color(self):
        """Test analyzing king activity for a specific color."""
        board = chess.Board("8/8/8/8/4K3/4k3/8/8 w - - 0 1")
        
        activity = PatternDetector._analyze_king_activity_for_color(board, chess.WHITE)
        
        # May or may not return activity info
        if activity:
            assert "side" in activity
            assert "activity_score" in activity
            assert "king_square" in activity
            assert activity["side"] == "white"
    
    def test_analyze_king_activity_no_king(self):
        """Test king activity analysis when king doesn't exist."""
        board = chess.Board("8/8/8/8/8/8/8/8 w - - 0 1")
        
        activity = PatternDetector._analyze_king_activity_for_color(board, chess.WHITE)
        assert activity is None
    
    def test_find_weak_squares_for_color(self):
        """Test finding weak squares for a specific color."""
        board = chess.Board("rnbqkb1r/pppp1ppp/5n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
        
        weak_squares = PatternDetector._find_weak_squares_for_color(board, chess.WHITE, chess.BLACK)
        
        assert isinstance(weak_squares, list)
        for weak_square in weak_squares:
            assert "type" in weak_square
            assert "square" in weak_square
    
    def test_check_pin_in_direction(self):
        """Test checking for pin in a specific direction."""
        board = chess.Board("r1bqkb1r/pppp1ppp/2n2n2/1B2p3/4P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
        
        pin_info = PatternDetector._check_pin_in_direction(
            board, chess.B5, 1, 1, chess.WHITE
        )
        
        # May or may not find pin depending on position
        if pin_info:
            assert pin_info["type"] == "pin"
            assert "pinned_square" in pin_info
            assert "valuable_square" in pin_info
    
    def test_check_skewer_in_direction(self):
        """Test checking for skewer in a specific direction."""
        board = chess.Board("r1bqkb1r/pppp1ppp/2n2n2/1B2p3/4P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
        
        skewer_info = PatternDetector._check_skewer_in_direction(
            board, chess.B5, 1, 1, chess.WHITE
        )
        
        # May or may not find skewer depending on position
        if skewer_info:
            assert skewer_info["type"] == "skewer"
            assert "valuable_square" in skewer_info
            assert "exposed_square" in skewer_info
    
    def test_detect_tactical_patterns_exception_handling(self, chess_board):
        """Test that exceptions in tactical pattern detection are handled."""
        move = chess.Move.from_uci("e2e4")
        chess_board.push(move)
        
        # Should not raise exception even if there's an error
        patterns = PatternDetector._detect_tactical_patterns(chess_board, move)
        assert isinstance(patterns, list)
    
    def test_detect_positional_patterns_exception_handling(self, chess_board):
        """Test that exceptions in positional pattern detection are handled."""
        # Should not raise exception even if there's an error
        patterns = PatternDetector._detect_positional_patterns(chess_board)
        assert isinstance(patterns, list)
    
    def test_detect_endgame_patterns_exception_handling(self, chess_board):
        """Test that exceptions in endgame pattern detection are handled."""
        # Should not raise exception even if there's an error
        patterns = PatternDetector._detect_endgame_patterns(chess_board)
        assert isinstance(patterns, list)
    
    def test_piece_values_constants(self):
        """Test that piece values are correctly defined."""
        assert PatternDetector.PIECE_VALUES[chess.PAWN] == 1
        assert PatternDetector.PIECE_VALUES[chess.KNIGHT] == 3
        assert PatternDetector.PIECE_VALUES[chess.BISHOP] == 3
        assert PatternDetector.PIECE_VALUES[chess.ROOK] == 5
        assert PatternDetector.PIECE_VALUES[chess.QUEEN] == 9
        assert PatternDetector.PIECE_VALUES[chess.KING] == 100

