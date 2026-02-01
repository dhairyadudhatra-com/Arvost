"""Game parser for PGN and FEN formats."""
import chess
import chess.pgn
from typing import Optional, Dict, List, Tuple, Any
from datetime import date
from app.utils.logger import logger
from app.utils.chess_utils import parse_pgn, parse_fen, get_move_sequence


class GameParser:
    """Parser for chess games in PGN and FEN formats."""
    
    @staticmethod
    def parse_pgn_game(pgn_string: str) -> Optional[Dict]:
        """
        Parse a PGN string into structured game data.
        
        This method parses a PGN format game string and extracts:
        - Game metadata (players, date, result, event info)
        - Move sequence with move numbers
        - Starting position (FEN if specified)
        
        Args:
            pgn_string: PGN format game string
            
        Returns:
            Dictionary with game data containing:
                - pgn: Original PGN string
                - fen: Starting FEN (if specified in headers)
                - metadata: Dictionary with white_player, black_player, result, date
                - moves: List of tuples (move_number, move_object, san_notation)
                - game_object: chess.pgn.Game object for further processing
            Returns None if parsing fails
        """
        if not pgn_string or not isinstance(pgn_string, str):
            logger.error("Invalid PGN input: must be a non-empty string")
            return None
        
        try:
            # Parse PGN using python-chess
            game = parse_pgn(pgn_string)
            if not game:
                logger.error("Failed to parse PGN: game object is None")
                return None
            
            # Extract metadata from headers
            headers = game.headers
            white_elo = GameParser._parse_elo(headers.get("WhiteElo"))
            black_elo = GameParser._parse_elo(headers.get("BlackElo"))
            avg_elo = GameParser._average_elo(white_elo, black_elo)

            metadata = {
                "white_player": headers.get("White", "Unknown"),
                "black_player": headers.get("Black", "Unknown"),
                "result": headers.get("Result", "*"),
                "date": GameParser._parse_date(headers.get("Date", "")),
                "white_elo": white_elo,
                "black_elo": black_elo,
                "avg_elo": avg_elo,
            }
            
            # Extract additional metadata if available
            optional_fields = ["Event", "Site", "Round", "ECO", "Opening"]
            for field in optional_fields:
                if field in headers:
                    metadata[field.lower()] = headers[field]
            
            # Extract move sequence
            moves = get_move_sequence(game)
            
            # Validate that we have moves
            if not moves:
                logger.warning("PGN game contains no moves")
            
            # Get starting FEN (if specified in headers, otherwise use standard starting position)
            starting_fen = headers.get("FEN", None)
            if not starting_fen:
                # Check if game starts from standard position
                board = game.board()
                if board.fen() != chess.Board().fen():
                    starting_fen = board.fen()
            
            return {
                "pgn": pgn_string,
                "fen": starting_fen,
                "metadata": metadata,
                "moves": moves,
                "game_object": game,
            }
        except chess.pgn.Error as e:
            logger.error(f"PGN parsing error: {e}")
            return None
        except Exception as e:
            logger.error(f"Failed to parse PGN game: {e}", exc_info=True)
            return None
    
    @staticmethod
    def parse_fen_position(fen_string: str) -> Optional[Dict]:
        """
        Parse a FEN string into board state.
        
        FEN (Forsyth-Edwards Notation) represents a chess position.
        Format: "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        
        Args:
            fen_string: FEN format position string
            
        Returns:
            Dictionary with board data containing:
                - fen: Original FEN string
                - board: chess.Board object representing the position
            Returns None if parsing fails
        """
        if not fen_string or not isinstance(fen_string, str):
            logger.error("Invalid FEN input: must be a non-empty string")
            return None
        
        try:
            # Parse FEN using python-chess
            board = parse_fen(fen_string)
            if not board:
                logger.error("Failed to parse FEN: board object is None")
                return None
            
            # Validate the board is in a legal state
            if not board.is_valid():
                logger.warning(f"FEN represents an invalid position: {fen_string}")
            
            return {
                "fen": fen_string,
                "board": board,
            }
        except ValueError as e:
            logger.error(f"FEN format error: {e}")
            return None
        except Exception as e:
            logger.error(f"Failed to parse FEN position: {e}", exc_info=True)
            return None
    
    @staticmethod
    def _parse_date(date_string: str) -> Optional[date]:
        """
        Parse date string from PGN headers.
        
        Supports multiple date formats:
        - YYYY.MM.DD (standard PGN format)
        - YYYY-MM-DD (ISO format)
        - YYYY.MM.?? (partial dates)
        - YYYY.??.?? (year only)
        
        Args:
            date_string: Date string from PGN headers
            
        Returns:
            date object or None if parsing fails or date is unknown
        """
        if not date_string or date_string.strip() == "" or date_string == "??":
            return None
        
        try:
            # Handle formats: YYYY.MM.DD, YYYY-MM-DD, YYYY.MM.??
            # Replace dots with dashes for consistent parsing
            normalized = date_string.replace(".", "-").strip()
            parts = normalized.split("-")
            
            if len(parts) >= 1 and parts[0].isdigit():
                year = int(parts[0])
                
                # Validate year range (reasonable chess game dates)
                if year < 1000 or year > 2100:
                    logger.warning(f"Unusual year in date: {year}")
                    return None
                
                # Handle partial dates
                month = 1
                if len(parts) > 1:
                    if parts[1].isdigit():
                        month = int(parts[1])
                        if month < 1 or month > 12:
                            logger.warning(f"Invalid month in date: {month}")
                            return None
                
                day = 1
                if len(parts) > 2:
                    if parts[2].isdigit():
                        day = int(parts[2])
                        # Validate day (basic check, will be validated by date constructor)
                        if day < 1 or day > 31:
                            logger.warning(f"Invalid day in date: {day}")
                            return None
                
                return date(year, month, day)
            else:
                logger.warning(f"Invalid date format: {date_string}")
                return None
        except ValueError as e:
            logger.warning(f"Failed to parse date '{date_string}': {e}")
            return None
        except Exception as e:
            logger.warning(f"Unexpected error parsing date '{date_string}': {e}")
            return None
    
    @staticmethod
    def validate_pgn(pgn_string: str) -> bool:
        """
        Validate PGN string format.
        
        Checks if the PGN string can be successfully parsed into a game object.
        This is a lightweight validation - it doesn't check move legality.
        
        Args:
            pgn_string: PGN format game string
            
        Returns:
            True if PGN is valid and can be parsed, False otherwise
        """
        if not pgn_string or not isinstance(pgn_string, str):
            return False
        
        try:
            game = parse_pgn(pgn_string)
            return game is not None
        except Exception:
            return False
    
    @staticmethod
    def validate_fen(fen_string: str) -> bool:
        """
        Validate FEN string format.
        
        Checks if the FEN string can be successfully parsed into a board object.
        Also validates that the position is legal (no invalid states).
        
        Args:
            fen_string: FEN format position string
            
        Returns:
            True if FEN is valid and represents a legal position, False otherwise
        """
        if not fen_string or not isinstance(fen_string, str):
            return False
        
        try:
            board = parse_fen(fen_string)
            if not board:
                return False
            
            # Check if position is valid (no impossible states)
            return board.is_valid()
        except Exception:
            return False
    
    @staticmethod
    def extract_move_metadata(game: chess.pgn.Game) -> Dict[str, Any]:
        """
        Extract additional metadata from game headers.
        
        Args:
            game: chess.pgn.Game object
            
        Returns:
            Dictionary with additional metadata fields
        """
        headers = game.headers
        metadata = {}
        
        # Standard PGN header fields
        standard_fields = [
            "Event", "Site", "Date", "Round", "White", "Black", "Result",
            "WhiteTitle", "BlackTitle", "WhiteElo", "BlackElo", "WhiteUSCF",
            "BlackUSCF", "WhiteNA", "BlackNA", "WhiteType", "BlackType",
            "EventDate", "EventSponsor", "Section", "Stage", "Board",
            "Opening", "Variation", "SubVariation", "ECO", "NIC", "Time",
            "UTCTime", "UTCDate", "TimeControl", "SetUp", "FEN", "Termination",
            "Annotator", "Mode", "PlyCount"
        ]
        
        for field in standard_fields:
            if field in headers:
                metadata[field.lower()] = headers[field]
        
        return metadata

    @staticmethod
    def _parse_elo(elo_value: Optional[str]) -> Optional[int]:
        """
        Parse Elo rating from PGN header value.

        Args:
            elo_value: Raw Elo string (e.g., "1820", "?")

        Returns:
            Integer rating or None if unknown/invalid
        """
        if not elo_value:
            return None
        if isinstance(elo_value, str):
            cleaned = elo_value.strip()
            if cleaned in {"?", "0", "NA", "N/A"}:
                return None
            try:
                return int(float(cleaned))
            except ValueError:
                return None
        try:
            return int(elo_value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _average_elo(white_elo: Optional[int], black_elo: Optional[int]) -> Optional[int]:
        """Compute average Elo if both ratings are present."""
        if white_elo is None or black_elo is None:
            return None
        return int(round((white_elo + black_elo) / 2))

