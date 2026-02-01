"""Pattern detector for tactical and positional chess patterns."""
import chess
from typing import List, Dict, Any, Optional
from app.utils.logger import logger


class PatternDetector:
    """Detects tactical and positional patterns in chess positions."""
    
    # Piece values for pattern detection
    PIECE_VALUES = {
        chess.PAWN: 1,
        chess.KNIGHT: 3,
        chess.BISHOP: 3,
        chess.ROOK: 5,
        chess.QUEEN: 9,
        chess.KING: 100
    }
    
    @staticmethod
    def detect_patterns(board: chess.Board, move: Optional[chess.Move] = None) -> List[Dict[str, Any]]:
        """
        Detect all patterns in a position.
        
        Args:
            board: chess.Board object
            move: Optional move that was just played
            
        Returns:
            List of detected patterns with metadata
        """
        patterns = []
        
        # Tactical patterns
        patterns.extend(PatternDetector._detect_tactical_patterns(board, move))
        
        # Positional patterns
        patterns.extend(PatternDetector._detect_positional_patterns(board))
        
        # Endgame patterns
        patterns.extend(PatternDetector._detect_endgame_patterns(board))
        
        return patterns
    
    @staticmethod
    def _detect_tactical_patterns(board: chess.Board, move: Optional[chess.Move]) -> List[Dict[str, Any]]:
        """Detect tactical patterns like forks, pins, skewers, discovered attacks."""
        patterns = []
        
        if not move:
            return patterns
        
        try:
            # Check for fork
            fork = PatternDetector._detect_fork(board, move)
            if fork:
                patterns.append(fork)
            
            # Check for pin
            pins = PatternDetector._detect_pin(board, move)
            if pins:
                patterns.extend(pins)
            
            # Check for skewer
            skewers = PatternDetector._detect_skewer(board, move)
            if skewers:
                patterns.extend(skewers)
            
            # Check for discovered attack
            discovered = PatternDetector._detect_discovered_attack(board, move)
            if discovered:
                patterns.append(discovered)
            
            # Check for double attack (broader than fork)
            double_attack = PatternDetector._detect_double_attack(board, move)
            if double_attack:
                patterns.append(double_attack)
            
        except Exception as e:
            logger.error(f"Error detecting tactical patterns: {e}")
        
        return patterns
    
    @staticmethod
    def _detect_fork(board: chess.Board, move: chess.Move) -> Optional[Dict[str, Any]]:
        """Detect fork pattern - one piece attacking two or more enemy pieces."""
        try:
            piece = board.piece_at(move.to_square)
            if not piece:
                return None
            
            # Get squares attacked by the moved piece
            attacked_squares = list(board.attacks(move.to_square))
            
            # Check if multiple valuable pieces are attacked
            valuable_targets = []
            for square in attacked_squares:
                target_piece = board.piece_at(square)
                if target_piece and target_piece.color != piece.color:
                    value = PatternDetector.PIECE_VALUES.get(target_piece.piece_type, 0)
                    # Include pieces worth at least a knight (3) or more
                    if value >= 3:
                        valuable_targets.append({
                            "square": chess.square_name(square),
                            "piece": target_piece.symbol(),
                            "value": value
                        })
            
            if len(valuable_targets) >= 2:
                # Calculate confidence based on number of targets and their values
                total_value = sum(t["value"] for t in valuable_targets)
                confidence = min(0.95, 0.7 + (len(valuable_targets) - 2) * 0.1)
                
                return {
                    "type": "fork",
                    "category": "tactical",
                    "confidence": confidence,
                    "targets": valuable_targets,
                    "attacking_square": chess.square_name(move.to_square),
                    "attacking_piece": piece.symbol()
                }
        except Exception as e:
            logger.debug(f"Error detecting fork: {e}")
        
        return None
    
    @staticmethod
    def _detect_pin(board: chess.Board, move: chess.Move) -> List[Dict[str, Any]]:
        """Detect pin pattern - piece is pinned to a more valuable piece behind it."""
        pins = []
        
        try:
            piece = board.piece_at(move.to_square)
            if not piece or piece.piece_type not in [chess.BISHOP, chess.ROOK, chess.QUEEN]:
                return pins
            
            # Get the line of attack from the moved piece
            from_square = move.from_square
            to_square = move.to_square
            
            # Check all directions from the attacking piece
            directions = []
            if piece.piece_type in [chess.BISHOP, chess.QUEEN]:
                # Diagonal directions
                directions.extend([
                    (1, 1), (1, -1), (-1, 1), (-1, -1)
                ])
            if piece.piece_type in [chess.ROOK, chess.QUEEN]:
                # Orthogonal directions
                directions.extend([
                    (0, 1), (0, -1), (1, 0), (-1, 0)
                ])
            
            for file_delta, rank_delta in directions:
                pin_info = PatternDetector._check_pin_in_direction(
                    board, to_square, file_delta, rank_delta, piece.color
                )
                if pin_info:
                    pins.append(pin_info)
        
        except Exception as e:
            logger.debug(f"Error detecting pin: {e}")
        
        return pins
    
    @staticmethod
    def _check_pin_in_direction(
        board: chess.Board,
        attacker_square: int,
        file_delta: int,
        rank_delta: int,
        attacker_color: bool
    ) -> Optional[Dict[str, Any]]:
        """Check for a pin in a specific direction."""
        file = chess.square_file(attacker_square)
        rank = chess.square_rank(attacker_square)
        
        pinned_piece_square = None
        valuable_piece_square = None
        
        # Walk along the direction
        for i in range(1, 8):
            new_file = file + file_delta * i
            new_rank = rank + rank_delta * i
            
            if not (0 <= new_file < 8 and 0 <= new_rank < 8):
                break
            
            square = chess.square(new_file, new_rank)
            piece = board.piece_at(square)
            
            if piece is None:
                continue
            
            if piece.color == attacker_color:
                # Same color piece - not a pin
                break
            
            # Enemy piece found
            if pinned_piece_square is None:
                # First enemy piece - could be pinned
                pinned_piece_square = square
                pinned_piece = piece
            else:
                # Second enemy piece - this is the valuable piece behind
                valuable_piece_square = square
                valuable_piece = piece
                break
        
        if pinned_piece_square is not None and valuable_piece_square is not None:
            pinned_value = PatternDetector.PIECE_VALUES.get(pinned_piece.piece_type, 0)
            valuable_value = PatternDetector.PIECE_VALUES.get(valuable_piece.piece_type, 0)
            
            # Pin is only significant if the pinned piece is less valuable
            if valuable_value > pinned_value:
                return {
                    "type": "pin",
                    "category": "tactical",
                    "confidence": 0.85,
                    "pinned_square": chess.square_name(pinned_piece_square),
                    "pinned_piece": pinned_piece.symbol(),
                    "valuable_square": chess.square_name(valuable_piece_square),
                    "valuable_piece": valuable_piece.symbol(),
                    "attacking_square": chess.square_name(attacker_square)
                }
        
        return None
    
    @staticmethod
    def _detect_skewer(board: chess.Board, move: chess.Move) -> List[Dict[str, Any]]:
        """Detect skewer pattern - attacking a valuable piece, forcing it to move and exposing a less valuable piece."""
        skewers = []
        
        try:
            piece = board.piece_at(move.to_square)
            if not piece or piece.piece_type not in [chess.BISHOP, chess.ROOK, chess.QUEEN]:
                return skewers
            
            # Get the line of attack from the moved piece
            to_square = move.to_square
            
            # Check all directions from the attacking piece
            directions = []
            if piece.piece_type in [chess.BISHOP, chess.QUEEN]:
                directions.extend([(1, 1), (1, -1), (-1, 1), (-1, -1)])
            if piece.piece_type in [chess.ROOK, chess.QUEEN]:
                directions.extend([(0, 1), (0, -1), (1, 0), (-1, 0)])
            
            for file_delta, rank_delta in directions:
                skewer_info = PatternDetector._check_skewer_in_direction(
                    board, to_square, file_delta, rank_delta, piece.color
                )
                if skewer_info:
                    skewers.append(skewer_info)
        
        except Exception as e:
            logger.debug(f"Error detecting skewer: {e}")
        
        return skewers
    
    @staticmethod
    def _check_skewer_in_direction(
        board: chess.Board,
        attacker_square: int,
        file_delta: int,
        rank_delta: int,
        attacker_color: bool
    ) -> Optional[Dict[str, Any]]:
        """Check for a skewer in a specific direction."""
        file = chess.square_file(attacker_square)
        rank = chess.square_rank(attacker_square)
        
        valuable_piece_square = None
        less_valuable_piece_square = None
        
        # Walk along the direction
        for i in range(1, 8):
            new_file = file + file_delta * i
            new_rank = rank + rank_delta * i
            
            if not (0 <= new_file < 8 and 0 <= new_rank < 8):
                break
            
            square = chess.square(new_file, new_rank)
            piece = board.piece_at(square)
            
            if piece is None:
                continue
            
            if piece.color == attacker_color:
                # Same color piece - not a skewer
                break
            
            # Enemy piece found
            piece_value = PatternDetector.PIECE_VALUES.get(piece.piece_type, 0)
            
            if valuable_piece_square is None:
                # First enemy piece - check if it's valuable
                if piece_value >= 5:  # Rook or Queen
                    valuable_piece_square = square
                    valuable_piece = piece
            elif less_valuable_piece_square is None:
                # Second enemy piece - check if it's less valuable
                if piece_value < PatternDetector.PIECE_VALUES.get(
                    board.piece_at(valuable_piece_square).piece_type, 0
                ):
                    less_valuable_piece_square = square
                    less_valuable_piece = piece
                    break
        
        if valuable_piece_square is not None and less_valuable_piece_square is not None:
            return {
                "type": "skewer",
                "category": "tactical",
                "confidence": 0.85,
                "valuable_square": chess.square_name(valuable_piece_square),
                "valuable_piece": valuable_piece.symbol(),
                "exposed_square": chess.square_name(less_valuable_piece_square),
                "exposed_piece": less_valuable_piece.symbol(),
                "attacking_square": chess.square_name(attacker_square)
            }
        
        return None
    
    @staticmethod
    def _detect_discovered_attack(board: chess.Board, move: chess.Move) -> Optional[Dict[str, Any]]:
        """Detect discovered attack pattern - moving a piece reveals an attack from another piece."""
        try:
            from_square = move.from_square
            to_square = move.to_square
            
            # Get piece that moved
            moved_piece = board.piece_at(to_square)
            if not moved_piece:
                return None
            
            # Create a board copy before the move to check what was blocked
            board_before = board.copy()
            board_before.pop()  # Undo the move
            
            # Check all pieces of the same color that could have been blocked
            discovered_attacks = []
            
            for square in chess.SQUARES:
                piece = board_before.piece_at(square)
                if not piece or piece.color != moved_piece.color or square == from_square:
                    continue
                
                # Check if this piece can attack through the from_square
                if piece.piece_type in [chess.BISHOP, chess.ROOK, chess.QUEEN]:
                    # Check if from_square is on the attack line
                    if PatternDetector._is_on_attack_line(board_before, square, from_square, piece.piece_type):
                        # Check what this piece can attack after the move
                        attacks_after = list(board.attacks(square))
                        attacks_before = list(board_before.attacks(square))
                        
                        # Find new attacks (attacks that weren't possible before)
                        new_attacks = [sq for sq in attacks_after if sq not in attacks_before]
                        
                        for target_square in new_attacks:
                            target_piece = board.piece_at(target_square)
                            if target_piece and target_piece.color != moved_piece.color:
                                target_value = PatternDetector.PIECE_VALUES.get(target_piece.piece_type, 0)
                                if target_value >= 3:  # At least knight value
                                    discovered_attacks.append({
                                        "discovering_square": chess.square_name(square),
                                        "discovering_piece": piece.symbol(),
                                        "target_square": chess.square_name(target_square),
                                        "target_piece": target_piece.symbol(),
                                        "target_value": target_value
                                    })
            
            if discovered_attacks:
                # Return the most valuable discovered attack
                best_attack = max(discovered_attacks, key=lambda x: x["target_value"])
                return {
                    "type": "discovered_attack",
                    "category": "tactical",
                    "confidence": 0.8,
                    "moved_piece": moved_piece.symbol(),
                    "moved_from": chess.square_name(from_square),
                    "moved_to": chess.square_name(to_square),
                    "discovering_piece": best_attack["discovering_piece"],
                    "discovering_square": best_attack["discovering_square"],
                    "target_square": best_attack["target_square"],
                    "target_piece": best_attack["target_piece"]
                }
        
        except Exception as e:
            logger.debug(f"Error detecting discovered attack: {e}")
        
        return None
    
    @staticmethod
    def _is_on_attack_line(board: chess.Board, attacker_square: int, target_square: int, piece_type: int) -> bool:
        """Check if target_square is on the attack line from attacker_square."""
        attacker_file = chess.square_file(attacker_square)
        attacker_rank = chess.square_rank(attacker_square)
        target_file = chess.square_file(target_square)
        target_rank = chess.square_rank(target_square)
        
        file_diff = target_file - attacker_file
        rank_diff = target_rank - attacker_rank
        
        # Check if squares are aligned
        if piece_type == chess.BISHOP:
            # Must be diagonal
            return abs(file_diff) == abs(rank_diff) and file_diff != 0
        elif piece_type == chess.ROOK:
            # Must be same file or rank
            return (file_diff == 0 and rank_diff != 0) or (rank_diff == 0 and file_diff != 0)
        elif piece_type == chess.QUEEN:
            # Can be diagonal or straight
            return (abs(file_diff) == abs(rank_diff) and file_diff != 0) or \
                   ((file_diff == 0 and rank_diff != 0) or (rank_diff == 0 and file_diff != 0))
        
        return False
    
    @staticmethod
    def _detect_double_attack(board: chess.Board, move: chess.Move) -> Optional[Dict[str, Any]]:
        """Detect double attack pattern - attacking two targets simultaneously (broader than fork)."""
        try:
            piece = board.piece_at(move.to_square)
            if not piece:
                return None
            
            # Get all squares attacked by the moved piece
            attacked_squares = list(board.attacks(move.to_square))
            
            # Find all enemy pieces and squares attacked
            targets = []
            for square in attacked_squares:
                target_piece = board.piece_at(square)
                if target_piece and target_piece.color != piece.color:
                    value = PatternDetector.PIECE_VALUES.get(target_piece.piece_type, 0)
                    targets.append({
                        "square": chess.square_name(square),
                        "piece": target_piece.symbol(),
                        "value": value
                    })
                elif not target_piece:
                    # Check if this square is important (e.g., near king, key square)
                    # This is a broader definition than fork
                    targets.append({
                        "square": chess.square_name(square),
                        "piece": None,
                        "value": 1  # Strategic square
                    })
            
            # Double attack requires at least 2 targets
            if len(targets) >= 2:
                # Check if it's more than just a fork (includes strategic squares)
                has_pieces = sum(1 for t in targets if t["piece"] is not None)
                if has_pieces >= 1:  # At least one piece attacked
                    return {
                        "type": "double_attack",
                        "category": "tactical",
                        "confidence": 0.75,
                        "targets": targets,
                        "attacking_square": chess.square_name(move.to_square),
                        "attacking_piece": piece.symbol()
                    }
        
        except Exception as e:
            logger.debug(f"Error detecting double attack: {e}")
        
        return None
    
    @staticmethod
    def _detect_positional_patterns(board: chess.Board) -> List[Dict[str, Any]]:
        """Detect positional patterns like weak squares, piece activity, king safety."""
        patterns = []
        
        try:
            # Check for weak squares (simplified)
            weak_squares = PatternDetector._detect_weak_squares(board)
            if weak_squares:
                patterns.extend(weak_squares)
            
            # Check for piece activity
            activity = PatternDetector._detect_piece_activity(board)
            if activity:
                patterns.append(activity)
            
            # Check for king safety
            king_safety = PatternDetector._detect_king_safety(board)
            if king_safety:
                patterns.append(king_safety)
            
        except Exception as e:
            logger.error(f"Error detecting positional patterns: {e}")
        
        return patterns
    
    @staticmethod
    def _detect_weak_squares(board: chess.Board) -> List[Dict[str, Any]]:
        """Detect weak squares - squares that cannot be defended by pawns and are vulnerable."""
        weak_squares = []
        
        try:
            # Check for weak squares for both sides
            for color in [chess.WHITE, chess.BLACK]:
                enemy_color = not color
                weak_squares_for_color = PatternDetector._find_weak_squares_for_color(board, color, enemy_color)
                weak_squares.extend(weak_squares_for_color)
        
        except Exception as e:
            logger.debug(f"Error detecting weak squares: {e}")
        
        return weak_squares
    
    @staticmethod
    def _find_weak_squares_for_color(
        board: chess.Board,
        color: bool,
        enemy_color: bool
    ) -> List[Dict[str, Any]]:
        """Find weak squares for a specific color."""
        weak_squares = []
        
        # Get all squares in the center and near enemy king
        important_squares = []
        
        # Center squares (d4, d5, e4, e5)
        center_squares = [chess.E4, chess.E5, chess.D4, chess.D5]
        important_squares.extend(center_squares)
        
        # Squares near enemy king
        enemy_king = board.king(enemy_color)
        if enemy_king is not None:
            king_file = chess.square_file(enemy_king)
            king_rank = chess.square_rank(enemy_king)
            
            # Add squares around enemy king
            for file_offset in [-1, 0, 1]:
                for rank_offset in [-1, 0, 1]:
                    if file_offset == 0 and rank_offset == 0:
                        continue
                    new_file = king_file + file_offset
                    new_rank = king_rank + rank_offset
                    if 0 <= new_file < 8 and 0 <= new_rank < 8:
                        square = chess.square(new_file, new_rank)
                        if square not in important_squares:
                            important_squares.append(square)
        
        # Check each important square
        for square in important_squares:
            if board.piece_at(square):
                continue  # Square is occupied
            
            # Check if square can be attacked by enemy pieces
            enemy_attackers = list(board.attackers(enemy_color, square))
            friendly_defenders = list(board.attackers(color, square))
            
            # Square is weak if:
            # 1. It can be attacked by enemy pieces
            # 2. It cannot be defended by pawns (only by pieces)
            # 3. Enemy has more attackers than defenders
            
            if enemy_attackers:
                # Check if defended by pawns
                pawn_defenders = [
                    sq for sq in friendly_defenders
                    if board.piece_at(sq) and board.piece_at(sq).piece_type == chess.PAWN
                ]
                
                # If no pawn defenders and enemy can attack
                if not pawn_defenders and len(enemy_attackers) > len(friendly_defenders):
                    weak_squares.append({
                        "type": "weak_square",
                        "category": "positional",
                        "confidence": 0.7,
                        "square": chess.square_name(square),
                        "side": "white" if color else "black",
                        "enemy_attackers": len(enemy_attackers),
                        "friendly_defenders": len(friendly_defenders)
                    })
        
        return weak_squares
    
    @staticmethod
    def _detect_piece_activity(board: chess.Board) -> Optional[Dict[str, Any]]:
        """Detect piece activity patterns - pieces with high mobility and centralization."""
        try:
            activity_patterns = []
            
            for color in [chess.WHITE, chess.BLACK]:
                activity_info = PatternDetector._analyze_piece_activity_for_color(board, color)
                if activity_info:
                    activity_patterns.append(activity_info)
            
            if activity_patterns:
                # Return combined activity analysis
                return {
                    "type": "piece_activity",
                    "category": "positional",
                    "confidence": 0.7,
                    "white_activity": next((a for a in activity_patterns if a["side"] == "white"), None),
                    "black_activity": next((a for a in activity_patterns if a["side"] == "black"), None)
                }
        
        except Exception as e:
            logger.debug(f"Error detecting piece activity: {e}")
        
        return None
    
    @staticmethod
    def _analyze_piece_activity_for_color(board: chess.Board, color: bool) -> Optional[Dict[str, Any]]:
        """Analyze piece activity for a specific color."""
        total_mobility = 0
        active_pieces = []
        centralized_pieces = []
        
        # Center squares (higher value for centralization)
        center_squares = [chess.E4, chess.E5, chess.D4, chess.D5, chess.E3, chess.E6, chess.D3, chess.D6]
        
        for square in chess.SQUARES:
            piece = board.piece_at(square)
            if not piece or piece.color != color:
                continue
            
            # For each piece, count its potential moves (attacked squares)
            piece_mobility = len(list(board.attacks(square)))
            
            # Check if piece is centralized
            is_centralized = square in center_squares or \
                            (chess.square_file(square) in [3, 4] and chess.square_rank(square) in [3, 4])
            
            if piece_mobility > 0:
                total_mobility += piece_mobility
                
                # Consider piece active if it has good mobility
                if piece_mobility >= 4:  # Threshold for active piece
                    active_pieces.append({
                        "square": chess.square_name(square),
                        "piece": piece.symbol(),
                        "mobility": piece_mobility
                    })
                
                if is_centralized:
                    centralized_pieces.append({
                        "square": chess.square_name(square),
                        "piece": piece.symbol()
                    })
        
        # Determine if side has good piece activity
        if len(active_pieces) >= 3 or total_mobility > 20:
            return {
                "side": "white" if color else "black",
                "total_mobility": total_mobility,
                "active_pieces_count": len(active_pieces),
                "centralized_pieces_count": len(centralized_pieces),
                "active_pieces": active_pieces[:5],  # Limit to top 5
                "centralized_pieces": centralized_pieces[:5]
            }
        
        return None
    
    @staticmethod
    def _detect_king_safety(board: chess.Board) -> Optional[Dict[str, Any]]:
        """Detect king safety issues - exposed kings, lack of pawn cover, open files."""
        try:
            safety_issues = []
            
            for color in [chess.WHITE, chess.BLACK]:
                enemy_color = not color
                king = board.king(color)
                
                if king is None:
                    continue
                
                king_file = chess.square_file(king)
                king_rank = chess.square_rank(king)
                
                # Check for direct attacks on king
                attackers = list(board.attackers(enemy_color, king))
                
                # Check pawn cover around king
                pawn_cover = 0
                for file_offset in [-1, 0, 1]:
                    for rank_offset in [-1, 0, 1]:
                        if file_offset == 0 and rank_offset == 0:
                            continue
                        new_file = king_file + file_offset
                        new_rank = king_rank + rank_offset
                        if 0 <= new_file < 8 and 0 <= new_rank < 8:
                            square = chess.square(new_file, new_rank)
                            piece = board.piece_at(square)
                            if piece and piece.color == color and piece.piece_type == chess.PAWN:
                                pawn_cover += 1
                
                # Check for open files near king
                open_files_near_king = 0
                for file_offset in [-1, 0, 1]:
                    check_file = king_file + file_offset
                    if 0 <= check_file < 8:
                        # Check if file is open (no pawns of this color)
                        has_pawn = False
                        for rank in range(8):
                            square = chess.square(check_file, rank)
                            piece = board.piece_at(square)
                            if piece and piece.color == color and piece.piece_type == chess.PAWN:
                                has_pawn = True
                                break
                        if not has_pawn:
                            open_files_near_king += 1
                
                # Determine if king safety is compromised
                safety_score = 0
                issues = []
                
                if len(attackers) > 0:
                    safety_score += len(attackers) * 2
                    issues.append(f"King under attack ({len(attackers)} attackers)")
                
                if pawn_cover < 2:
                    safety_score += (2 - pawn_cover)
                    issues.append(f"Lack of pawn cover ({pawn_cover} pawns)")
                
                if open_files_near_king >= 2:
                    safety_score += open_files_near_king
                    issues.append(f"Open files near king ({open_files_near_king} files)")
                
                # Check if king is in center (less safe)
                if king_rank in [3, 4] and king_file in [3, 4]:
                    safety_score += 1
                    issues.append("King in center")
                
                if safety_score >= 3:  # Threshold for king safety concern
                    safety_issues.append({
                        "side": "white" if color else "black",
                        "safety_score": safety_score,
                        "attackers": len(attackers),
                        "pawn_cover": pawn_cover,
                        "open_files_near_king": open_files_near_king,
                        "king_square": chess.square_name(king),
                        "issues": issues
                    })
            
            if safety_issues:
                return {
                    "type": "king_safety",
                    "category": "positional",
                    "confidence": 0.75,
                    "safety_issues": safety_issues
                }
        
        except Exception as e:
            logger.debug(f"Error detecting king safety: {e}")
        
        return None
    
    @staticmethod
    def _detect_endgame_patterns(board: chess.Board) -> List[Dict[str, Any]]:
        """Detect endgame patterns like pawn structure, king activity."""
        patterns = []
        
        try:
            # Count pieces to determine if it's an endgame
            piece_count = sum(1 for square in chess.SQUARES if board.piece_at(square))
            
            if piece_count <= 12:  # Rough endgame threshold
                # Check pawn structure
                pawn_structure = PatternDetector._detect_pawn_structure(board)
                if pawn_structure:
                    patterns.append(pawn_structure)
                
                # Check king activity
                king_activity = PatternDetector._detect_king_activity(board)
                if king_activity:
                    patterns.append(king_activity)
        
        except Exception as e:
            logger.error(f"Error detecting endgame patterns: {e}")
        
        return patterns
    
    @staticmethod
    def _detect_pawn_structure(board: chess.Board) -> Optional[Dict[str, Any]]:
        """Detect pawn structure patterns - passed pawns, isolated pawns, doubled pawns, pawn chains."""
        try:
            pawn_patterns = []
            
            for color in [chess.WHITE, chess.BLACK]:
                structure_info = PatternDetector._analyze_pawn_structure_for_color(board, color)
                if structure_info:
                    pawn_patterns.append(structure_info)
            
            if pawn_patterns:
                return {
                    "type": "pawn_structure",
                    "category": "endgame",
                    "confidence": 0.7,
                    "white_structure": next((s for s in pawn_patterns if s["side"] == "white"), None),
                    "black_structure": next((s for s in pawn_patterns if s["side"] == "black"), None)
                }
        
        except Exception as e:
            logger.debug(f"Error detecting pawn structure: {e}")
        
        return None
    
    @staticmethod
    def _analyze_pawn_structure_for_color(board: chess.Board, color: bool) -> Optional[Dict[str, Any]]:
        """Analyze pawn structure for a specific color."""
        pawns = []
        for square in chess.SQUARES:
            piece = board.piece_at(square)
            if piece and piece.color == color and piece.piece_type == chess.PAWN:
                pawns.append(square)
        
        if not pawns:
            return None
        
        isolated_pawns = []
        doubled_pawns = []
        passed_pawns = []
        backward_pawns = []
        
        for pawn_square in pawns:
            pawn_file = chess.square_file(pawn_square)
            pawn_rank = chess.square_rank(pawn_square)
            
            # Check for isolated pawn (no friendly pawns on adjacent files)
            has_adjacent_pawn = False
            for file_offset in [-1, 1]:
                check_file = pawn_file + file_offset
                if 0 <= check_file < 8:
                    for rank in range(8):
                        check_square = chess.square(check_file, rank)
                        check_piece = board.piece_at(check_square)
                        if check_piece and check_piece.color == color and check_piece.piece_type == chess.PAWN:
                            has_adjacent_pawn = True
                            break
                    if has_adjacent_pawn:
                        break
            
            if not has_adjacent_pawn:
                isolated_pawns.append(chess.square_name(pawn_square))
            
            # Check for doubled pawns (same file, different ranks)
            for other_pawn in pawns:
                if other_pawn != pawn_square:
                    other_file = chess.square_file(other_pawn)
                    if other_file == pawn_file:
                        doubled_pawns.append(chess.square_name(pawn_square))
                        break
            
            # Check for passed pawn (no enemy pawns ahead on same or adjacent files)
            is_passed = True
            enemy_color = not color
            direction = 1 if color == chess.WHITE else -1
            
            for file_offset in [-1, 0, 1]:
                check_file = pawn_file + file_offset
                if 0 <= check_file < 8:
                    for rank_offset in range(1, 8):
                        check_rank = pawn_rank + direction * rank_offset
                        if (color == chess.WHITE and check_rank >= 8) or \
                           (color == chess.BLACK and check_rank < 0):
                            break
                        if 0 <= check_rank < 8:
                            check_square = chess.square(check_file, check_rank)
                            check_piece = board.piece_at(check_square)
                            if check_piece and check_piece.color == enemy_color and \
                               check_piece.piece_type == chess.PAWN:
                                is_passed = False
                                break
                    if not is_passed:
                        break
            
            if is_passed:
                passed_pawns.append(chess.square_name(pawn_square))
            
            # Check for backward pawn (cannot advance safely, no support from behind)
            is_backward = False
            if color == chess.WHITE and pawn_rank < 6:
                # Check if pawn can advance
                advance_square = chess.square(pawn_file, pawn_rank + 1)
                if not board.piece_at(advance_square):
                    # Check if supported from behind
                    support_square = chess.square(pawn_file, pawn_rank - 1)
                    support_piece = board.piece_at(support_square)
                    if not (support_piece and support_piece.color == color and \
                           support_piece.piece_type == chess.PAWN):
                        # Check if advance square is attacked by enemy
                        if list(board.attackers(enemy_color, advance_square)):
                            is_backward = True
            elif color == chess.BLACK and pawn_rank > 1:
                advance_square = chess.square(pawn_file, pawn_rank - 1)
                if not board.piece_at(advance_square):
                    support_square = chess.square(pawn_file, pawn_rank + 1)
                    support_piece = board.piece_at(support_square)
                    if not (support_piece and support_piece.color == color and \
                           support_piece.piece_type == chess.PAWN):
                        if list(board.attackers(enemy_color, advance_square)):
                            is_backward = True
            
            if is_backward:
                backward_pawns.append(chess.square_name(pawn_square))
        
        # Return structure info if there are notable patterns
        if isolated_pawns or doubled_pawns or passed_pawns or backward_pawns:
            return {
                "side": "white" if color else "black",
                "total_pawns": len(pawns),
                "isolated_pawns": isolated_pawns,
                "doubled_pawns": list(set(doubled_pawns)),  # Remove duplicates
                "passed_pawns": passed_pawns,
                "backward_pawns": backward_pawns
            }
        
        return None
    
    @staticmethod
    def _detect_king_activity(board: chess.Board) -> Optional[Dict[str, Any]]:
        """Detect king activity in endgame - centralization, opposition, king penetration."""
        try:
            # Count pieces to ensure it's an endgame
            piece_count = sum(1 for square in chess.SQUARES if board.piece_at(square))
            if piece_count > 12:
                return None  # Not an endgame
            
            activity_patterns = []
            
            for color in [chess.WHITE, chess.BLACK]:
                activity_info = PatternDetector._analyze_king_activity_for_color(board, color)
                if activity_info:
                    activity_patterns.append(activity_info)
            
            if activity_patterns:
                return {
                    "type": "king_activity",
                    "category": "endgame",
                    "confidence": 0.7,
                    "white_king_activity": next((a for a in activity_patterns if a["side"] == "white"), None),
                    "black_king_activity": next((a for a in activity_patterns if a["side"] == "black"), None)
                }
        
        except Exception as e:
            logger.debug(f"Error detecting king activity: {e}")
        
        return None
    
    @staticmethod
    def _analyze_king_activity_for_color(board: chess.Board, color: bool) -> Optional[Dict[str, Any]]:
        """Analyze king activity for a specific color in endgame."""
        king = board.king(color)
        if king is None:
            return None
        
        king_file = chess.square_file(king)
        king_rank = chess.square_rank(king)
        
        # Check king centralization (more active in center)
        center_distance = abs(king_file - 3.5) + abs(king_rank - 3.5)
        is_centralized = center_distance < 2.5
        
        # Check king mobility (squares it can move to)
        king_moves = []
        for move in board.legal_moves:
            if move.from_square == king:
                king_moves.append(chess.square_name(move.to_square))
        
        mobility = len(king_moves)
        
        # Check if king is advanced (penetrating enemy territory)
        enemy_color = not color
        if color == chess.WHITE:
            advancement = king_rank  # Higher rank = more advanced
            enemy_territory_start = 4
        else:
            advancement = 7 - king_rank  # Lower rank = more advanced
            enemy_territory_start = 3
        
        is_advanced = advancement >= enemy_territory_start
        
        # Check opposition (kings facing each other with odd number of squares)
        enemy_king = board.king(enemy_color)
        has_opposition = False
        if enemy_king is not None:
            enemy_file = chess.square_file(enemy_king)
            enemy_rank = chess.square_rank(enemy_king)
            
            # Check if kings are on same file or rank with odd number of squares between
            if king_file == enemy_file:
                squares_between = abs(king_rank - enemy_rank) - 1
                if squares_between > 0 and squares_between % 2 == 1:
                    has_opposition = True
            elif king_rank == enemy_rank:
                squares_between = abs(king_file - enemy_file) - 1
                if squares_between > 0 and squares_between % 2 == 1:
                    has_opposition = True
        
        # Check if king is supporting pawns
        supporting_pawns = 0
        for square in chess.SQUARES:
            piece = board.piece_at(square)
            if piece and piece.color == color and piece.piece_type == chess.PAWN:
                pawn_file = chess.square_file(square)
                pawn_rank = chess.square_rank(square)
                
                # Check if king is near pawn (within 2 squares)
                if abs(king_file - pawn_file) <= 2 and abs(king_rank - pawn_rank) <= 2:
                    supporting_pawns += 1
        
        # Determine activity level
        activity_score = 0
        activity_features = []
        
        if is_centralized:
            activity_score += 2
            activity_features.append("centralized")
        
        if mobility >= 5:
            activity_score += 2
            activity_features.append(f"high_mobility_{mobility}")
        
        if is_advanced:
            activity_score += 3
            activity_features.append("advanced")
        
        if has_opposition:
            activity_score += 2
            activity_features.append("opposition")
        
        if supporting_pawns >= 2:
            activity_score += 1
            activity_features.append(f"supporting_{supporting_pawns}_pawns")
        
        if activity_score >= 3:  # Threshold for notable king activity
            return {
                "side": "white" if color else "black",
                "activity_score": activity_score,
                "king_square": chess.square_name(king),
                "mobility": mobility,
                "is_centralized": is_centralized,
                "is_advanced": is_advanced,
                "has_opposition": has_opposition,
                "supporting_pawns": supporting_pawns,
                "features": activity_features
            }
        
        return None

