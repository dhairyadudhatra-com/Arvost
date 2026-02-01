"""Chess utility functions."""
import chess
import chess.pgn
import io
from typing import Optional, Tuple, List, Dict, Any
from app.utils.logger import logger


def parse_pgn(pgn_string: str) -> Optional[chess.pgn.Game]:
    """
    Parse a PGN string into a chess.pgn.Game object.
    
    Args:
        pgn_string: PGN format game string
        
    Returns:
        chess.pgn.Game object or None if parsing fails
    """
    if not pgn_string or not isinstance(pgn_string, str):
        logger.error("Invalid PGN input: must be a non-empty string")
        return None
    
    try:
        # Normalize the PGN string:
        # 1. Replace multiple spaces with single space
        # 2. Replace multiple newlines with single newline
        # 3. Remove trailing whitespace from lines
        # 4. Ensure proper spacing around move numbers and moves
        lines = pgn_string.split('\n')
        normalized_lines = []
        
        for line in lines:
            # Skip empty lines
            if not line.strip():
                continue
            # Normalize whitespace within the line
            normalized_line = ' '.join(line.split())
            normalized_lines.append(normalized_line)
        
        # Join lines back together
        normalized_pgn = '\n'.join(normalized_lines)
        
        # Try parsing with normalized PGN
        pgn_io = io.StringIO(normalized_pgn)
        game = chess.pgn.read_game(pgn_io)
        
        if game is None:
            # If parsing failed, try with original PGN (some formats might need original)
            logger.warning("Parsing with normalized PGN failed, trying original")
            pgn_io = io.StringIO(pgn_string)
            game = chess.pgn.read_game(pgn_io)
        
        return game
    except chess.pgn.Error as e:
        logger.error(f"PGN parsing error: {e}")
        return None
    except Exception as e:
        logger.error(f"Failed to parse PGN: {e}", exc_info=True)
        return None


def parse_fen(fen_string: str) -> Optional[chess.Board]:
    """
    Parse a FEN string into a chess.Board object.
    
    Args:
        fen_string: FEN format position string
        
    Returns:
        chess.Board object or None if parsing fails
    """
    try:
        board = chess.Board(fen_string)
        return board
    except Exception as e:
        logger.error(f"Failed to parse FEN: {e}")
        return None


def get_move_sequence(game: chess.pgn.Game) -> List[Tuple[int, chess.Move, str]]:
    """
    Extract move sequence from a game.
    
    Args:
        game: chess.pgn.Game object
        
    Returns:
        List of tuples: (move_number, move_object, san_notation)
    """
    moves = []
    board = game.board()
    move_number = 1
    
    for node in game.mainline():
        move = node.move
        san = board.san(move)
        moves.append((move_number, move, san))
        board.push(move)
        move_number += 1
        
    return moves


def get_position_hash(board: chess.Board) -> str:
    """
    Generate a hash for a chess position.
    
    Args:
        board: chess.Board object
        
    Returns:
        String hash of the position
    """
    return str(hash(board.fen()))


def classify_move_quality(evaluation_delta: float) -> str:
    """
    Classify move quality based on evaluation delta.
    
    Args:
        evaluation_delta: Change in evaluation (centipawns)
        
    Returns:
        Move quality: brilliant/good/average/inaccuracy/mistake/blunder
    """
    abs_delta = abs(evaluation_delta)
    
    if abs_delta < 20:
        return "average"
    elif abs_delta < 50:
        return "good"
    elif abs_delta < 100:
        return "inaccuracy"
    elif abs_delta < 200:
        return "mistake"
    elif abs_delta >= 200:
        return "blunder"
    else:
        # Positive delta might indicate a brilliant move
        if evaluation_delta > 100:
            return "brilliant"
        return "average"


PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 0,
}


def get_material_balance(board: chess.Board) -> Dict[str, Any]:
    """
    Get material balance summary for a position.
    """
    white = 0
    black = 0
    for square in chess.SQUARES:
        piece = board.piece_at(square)
        if not piece:
            continue
        value = PIECE_VALUES.get(piece.piece_type, 0)
        if piece.color == chess.WHITE:
            white += value
        else:
            black += value
    return {
        "white": white,
        "black": black,
        "diff": white - black,
    }


def get_material_change(board_before: chess.Board, move: chess.Move) -> Dict[str, Any]:
    """
    Get material change caused directly by a move.
    """
    captured_piece = board_before.piece_at(move.to_square)
    if not captured_piece and board_before.is_en_passant(move):
        capture_square = chess.square(chess.square_file(move.to_square), chess.square_rank(move.from_square))
        captured_piece = board_before.piece_at(capture_square)

    if not captured_piece:
        return {
            "captured_piece": None,
            "captured_value": 0,
            "captured_color": None,
        }

    return {
        "captured_piece": captured_piece.symbol(),
        "captured_value": PIECE_VALUES.get(captured_piece.piece_type, 0),
        "captured_color": "white" if captured_piece.color == chess.WHITE else "black",
    }

