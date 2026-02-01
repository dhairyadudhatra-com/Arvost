"""Stockfish chess engine client."""
import chess
import chess.engine
from typing import Optional, Dict, List, Any
from app.config import settings
from app.utils.logger import logger


class StockfishClient:
    """Client for interacting with Stockfish chess engine."""
    
    def __init__(self):
        """Initialize Stockfish engine."""
        self.engine = None
        self._initialized = False
        # Don't initialize on import - do it lazily
    
    def _initialize_engine(self):
        """Initialize Stockfish engine connection."""
        try:
            # Try to find Stockfish path
            stockfish_path = settings.stockfish_path
            
            # If not specified, try common locations
            if not stockfish_path:
                import shutil
                stockfish_path = shutil.which("stockfish")
            
            # Fallback to known location
            if not stockfish_path:
                import os
                if os.path.exists("/usr/games/stockfish"):
                    stockfish_path = "/usr/games/stockfish"
            
            if not stockfish_path:
                logger.warning("Stockfish path not found. Engine operations will fail.")
                return
            
            # Create engine (this may take a moment)
            self.engine = chess.engine.SimpleEngine.popen_uci(stockfish_path)
            logger.info(f"Stockfish engine initialized: {stockfish_path}")
                
        except (TimeoutError, Exception) as e:
            logger.error(f"Failed to initialize Stockfish engine: {e}")
            self.engine = None
    
    def _convert_score_to_centipawns(self, score: chess.engine.Score) -> float:
        """
        Convert chess.engine.Score to centipawns.
        
        Args:
            score: chess.engine.Score object (relative to white)
            
        Returns:
            Evaluation in centipawns (positive = white advantage, negative = black advantage)
        """
        if score.is_mate():
            # Mate score: convert to large centipawn value
            # Positive mate means white is winning, negative means black is winning
            mate_score = score.mate()
            if mate_score is not None:
                # Use a large but finite value for mate
                # Mate in N moves: use 10000 - N*100 to preserve mate distance info
                return 10000 - abs(mate_score) * 100 if mate_score > 0 else -(10000 - abs(mate_score) * 100)
            return 10000
        else:
            # For non-mate scores, use white() to get the score relative to white
            white_score = score.white()
            if white_score is None:
                return 0.0
            # white_score is a PovScore, get the actual centipawn value
            cp_score = white_score.score()
            return cp_score if cp_score is not None else 0.0
    
    def _ensure_engine(self):
        """Ensure engine is initialized (lazy initialization)."""
        if not self._initialized:
            self._initialize_engine()
            self._initialized = True
    
    def get_evaluation(self, board: chess.Board, depth: Optional[int] = None, shallow: bool = False) -> Optional[float]:
        """
        Get position evaluation from Stockfish.
        
        Args:
            board: chess.Board object
            depth: Analysis depth (defaults to stockfish_depth setting, or stockfish_shallow_depth if shallow=True)
            shallow: If True, use shallow depth for faster analysis
            
        Returns:
            Evaluation in centipawns (positive = white advantage, negative = black advantage)
            Returns None if engine is not available or analysis fails
        """
        self._ensure_engine()
        if not self.engine:
            logger.error("Stockfish engine not available")
            return None
        
        try:
            if depth is None:
                depth = settings.stockfish_shallow_depth if shallow else settings.stockfish_depth
            info = self.engine.analyse(board, chess.engine.Limit(depth=depth))
            score = info["score"]
            
            # Convert score to centipawns (score is relative to white)
            return self._convert_score_to_centipawns(score)
        except Exception as e:
            logger.error(f"Failed to get evaluation: {e}")
            return None
    
    def get_best_move(self, board: chess.Board, depth: Optional[int] = None, shallow: bool = False) -> Optional[chess.Move]:
        """
        Get best move from Stockfish.
        
        Args:
            board: chess.Board object
            depth: Analysis depth (defaults to stockfish_depth setting, or stockfish_shallow_depth if shallow=True)
            shallow: If True, use shallow depth for faster analysis
            
        Returns:
            Best move as chess.Move object, or None if engine is not available
        """
        self._ensure_engine()
        if not self.engine:
            logger.error("Stockfish engine not available")
            return None
        
        try:
            if depth is None:
                depth = settings.stockfish_shallow_depth if shallow else settings.stockfish_depth
            result = self.engine.play(board, chess.engine.Limit(depth=depth))
            return result.move
        except Exception as e:
            logger.error(f"Failed to get best move: {e}")
            return None
    
    def get_alternatives(self, board: chess.Board, depth: Optional[int] = None, num_alternatives: int = 3, shallow: bool = False) -> List[Dict[str, Any]]:
        """
        Get alternative moves with evaluations using multipv analysis.
        
        Args:
            board: chess.Board object
            depth: Analysis depth (defaults to stockfish_depth setting, or stockfish_shallow_depth if shallow=True)
            num_alternatives: Number of alternative moves to return (excluding best move)
            shallow: If True, use shallow depth for faster analysis
            
        Returns:
            List of dictionaries with 'move' (SAN) and 'evaluation' (in pawns) keys
        """
        self._ensure_engine()
        if not self.engine:
            logger.error("Stockfish engine not available")
            return []
        
        # Use the simple method which is more reliable
        return self._get_alternatives_simple(board, depth, num_alternatives, shallow)
    
    def _get_alternatives_simple(self, board: chess.Board, depth: Optional[int], num_alternatives: int, shallow: bool = False) -> List[Dict[str, Any]]:
        """
        Simple implementation to get alternative moves.
        Analyzes legal moves and returns top alternatives.
        
        Args:
            board: chess.Board object
            depth: Analysis depth
            num_alternatives: Number of alternatives to return
            shallow: If True, use shallow depth for faster analysis
            
        Returns:
            List of alternative moves with evaluations (in pawns, from white's perspective)
        """
        self._ensure_engine()
        if not self.engine:
            return []
        
        try:
            if depth is None:
                depth = settings.stockfish_shallow_depth if shallow else settings.stockfish_depth
            
            # Get best move first to exclude it from alternatives
            best_move = self.get_best_move(board, depth, shallow)
            
            # Analyze legal moves to find alternatives
            legal_moves = list(board.legal_moves)
            if len(legal_moves) <= 1:
                return []
            
            # Evaluate moves (limit to reasonable number for performance)
            move_evaluations = []
            moves_to_check = legal_moves[:min(15, len(legal_moves))]  # Check up to 15 moves
            
            for move in moves_to_check:
                if move == best_move:
                    continue
                
                # Make move and evaluate position after move
                # Evaluation is always from white's perspective
                board_copy = board.copy()
                board_copy.push(move)
                eval_centipawns = self.get_evaluation(board_copy, depth, shallow)
                
                if eval_centipawns is not None:
                    move_evaluations.append({
                        "move": move,
                        "evaluation": eval_centipawns,
                        "san": board.san(move)
                    })
            
            if not move_evaluations:
                return []
            
            # Sort by evaluation (best first)
            # Since evaluation is from white's perspective:
            # - For white to move: higher is better
            # - For black to move: lower (more negative) is better for black
            is_white = board.turn
            move_evaluations.sort(
                key=lambda x: x["evaluation"] if is_white else -x["evaluation"],
                reverse=True
            )
            
            # Return top alternatives (convert to pawns)
            alternatives = []
            for item in move_evaluations[:num_alternatives]:
                alternatives.append({
                    "move": item["san"],
                    "evaluation": item["evaluation"] / 100.0  # Convert to pawns
                })
            
            return alternatives
            
        except Exception as e:
            logger.error(f"Failed to get alternatives (simple method): {e}")
            return []
    
    def analyze_position(self, board: chess.Board, depth: Optional[int] = None, shallow: bool = False) -> Dict[str, Any]:
        """
        Comprehensive position analysis.
        
        Args:
            board: chess.Board object
            depth: Analysis depth (defaults to stockfish_depth setting, or stockfish_shallow_depth if shallow=True)
            shallow: If True, use shallow depth for faster analysis
            
        Returns:
            Dictionary with:
            - evaluation: float (in pawns, positive = white advantage)
            - best_move: str (SAN notation)
            - alternatives: List[Dict] with 'move' and 'evaluation' keys
            - pv: List[str] principal variation moves (SAN)
        """
        self._ensure_engine()
        if not self.engine:
            logger.error("Stockfish engine not available")
            return {
                "evaluation": None,
                "best_move": None,
                "alternatives": []
            }
        
        if depth is None:
            depth = settings.stockfish_shallow_depth if shallow else settings.stockfish_depth
        
        # Get evaluation in centipawns
        evaluation_centipawns = self.get_evaluation(board, depth, shallow)
        
        # Get best move
        best_move_obj = self.get_best_move(board, depth, shallow)
        best_move_san = None
        if best_move_obj:
            best_move_san = board.san(best_move_obj)
        
        # Get principal variation (best line)
        pv_san = self._get_principal_variation(board, depth, shallow)

        # Get alternatives
        alternatives = self._get_alternatives_simple(board, depth, num_alternatives=3, shallow=shallow)
        
        return {
            "evaluation": evaluation_centipawns / 100.0 if evaluation_centipawns is not None else None,  # Convert to pawns
            "best_move": best_move_san,
            "alternatives": alternatives,
            "pv": pv_san,
        }
    
    def get_move_quality_metrics(self, board: chess.Board, move: chess.Move, depth: Optional[int] = None) -> Dict[str, Any]:
        """
        Get move quality metrics including centipawn loss.
        
        Args:
            board: chess.Board object (position before move)
            move: chess.Move object to analyze
            depth: Analysis depth (defaults to stockfish_depth setting)
            
        Returns:
            Dictionary with:
            - evaluation_before: float (centipawns)
            - evaluation_after: float (centipawns)
            - best_move: str (SAN)
            - centipawn_loss: float (difference between best move and played move)
        """
        self._ensure_engine()
        if not self.engine:
            logger.error("Stockfish engine not available")
            return {}
        
        try:
            depth = depth or settings.stockfish_depth
            
            # Get evaluation before move
            eval_before = self.get_evaluation(board, depth)
            if eval_before is None:
                return {}
            
            # Get best move and its evaluation
            best_move_obj = self.get_best_move(board, depth)
            if not best_move_obj:
                return {}
            
            # Evaluate position after best move
            board_best = board.copy()
            board_best.push(best_move_obj)
            eval_after_best = self.get_evaluation(board_best, depth)
            
            # Evaluate position after played move
            board_played = board.copy()
            board_played.push(move)
            eval_after_played = self.get_evaluation(board_played, depth)
            
            if eval_after_best is None or eval_after_played is None:
                return {}
            
            # Calculate centipawn loss
            # Adjust for side to move
            if board.turn:  # White to move
                centipawn_loss = eval_after_best - eval_after_played
            else:  # Black to move
                centipawn_loss = eval_after_played - eval_after_best
            
            return {
                "evaluation_before": eval_before,
                "evaluation_after": eval_after_played,
                "best_move": board.san(best_move_obj),
                "centipawn_loss": centipawn_loss,
            }
        except Exception as e:
            logger.error(f"Failed to get move quality metrics: {e}")
            return {}

    def _get_principal_variation(self, board: chess.Board, depth: Optional[int], shallow: bool = False) -> List[str]:
        """
        Get principal variation (best line) as a list of SAN moves.
        """
        self._ensure_engine()
        if not self.engine:
            return []

        try:
            if depth is None:
                depth = settings.stockfish_shallow_depth if shallow else settings.stockfish_depth
            info = self.engine.analyse(board, chess.engine.Limit(depth=depth))
            pv_moves = info.get("pv", [])
            if not pv_moves:
                return []

            pv_san = []
            board_copy = board.copy()
            for mv in pv_moves:
                pv_san.append(board_copy.san(mv))
                board_copy.push(mv)
            return pv_san
        except Exception as e:
            logger.debug(f"Failed to get principal variation: {e}")
            return []
    
    def close(self):
        """Close the engine connection."""
        if self.engine:
            try:
                self.engine.quit()
                logger.info("Stockfish engine closed")
            except Exception as e:
                logger.error(f"Error closing Stockfish engine: {e}")
            finally:
                self.engine = None
    
    def __del__(self):
        """Cleanup on deletion."""
        self.close()


# Global Stockfish client instance
stockfish_client = StockfishClient()

