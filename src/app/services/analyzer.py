"""Main game analysis orchestrator."""
import chess
import asyncio
from typing import List, Dict, Any, Optional
from app.core.game_parser import GameParser
from app.core.stockfish_client import stockfish_client
from app.core.pattern_detector import PatternDetector
from app.services.explanation_generator import ExplanationGenerator
from app.cache.redis_client import redis_client
from app.utils.chess_utils import get_position_hash, classify_move_quality, get_material_balance, get_material_change
from app.utils.logger import logger


class GameAnalyzer:
    """Main orchestrator for game analysis."""
    
    def __init__(self):
        """Initialize game analyzer."""
        self.parser = GameParser()
        self.pattern_detector = PatternDetector()
        self.explanation_generator = ExplanationGenerator()
    
    async def analyze_single_move(
        self, 
        fen: str, 
        move_san: str, 
        depth: Optional[int] = None,
        shallow: bool = False
    ) -> Dict[str, Any]:
        """
        Analyze a single move/position (optimized for real-time analysis).
        
        Args:
            fen: FEN format position string
            move_san: Move in SAN notation
            depth: Stockfish analysis depth (optional, uses config default or shallow if shallow=True)
            shallow: If True, use shallow depth for faster analysis
            
        Returns:
            Dictionary with move analysis results
        """
        # Parse position
        board = chess.Board(fen)
        
        # Parse move
        try:
            move_obj = board.parse_san(move_san)
        except Exception as e:
            raise ValueError(f"Invalid move: {e}")
        
        # Get position hash (before move)
        position_hash_before = get_position_hash(board)
        
        # Check cache first for full analysis result
        cached_explanation = redis_client.get_explanation(position_hash_before)
        if cached_explanation:
            # Try to get cached evaluation
            cached_eval_before = redis_client.get_evaluation(position_hash_before)
            if cached_eval_before is not None:
                # Make move to get after position
                board_after = board.copy()
                board_after.push(move_obj)
                position_hash_after = get_position_hash(board_after)
                cached_eval_after = redis_client.get_evaluation(position_hash_after)
                
                if cached_eval_after is not None:
                    eval_before = cached_eval_before / 100.0
                    eval_after = cached_eval_after / 100.0
                    evaluation_delta = eval_after - eval_before
                    move_quality = classify_move_quality(evaluation_delta * 100)
                    
                    # Get cached patterns if available
                    cached_patterns = redis_client.get_patterns(position_hash_before)
                    patterns = cached_patterns or []
                    
                    # Get best move from cache or quick analysis
                    analysis_result = stockfish_client.analyze_position(board_after, depth, shallow)
                    best_move = analysis_result.get("best_move")
                    alternatives = analysis_result.get("alternatives", [])
                    
                    logger.debug(f"Cache hit for move analysis: {position_hash_before}")
                    return {
                        "move": move_san,
                        "evaluation": eval_after,
                        "evaluation_delta": evaluation_delta,
                        "move_quality": move_quality,
                        "patterns": patterns,
                        "explanation": cached_explanation,
                        "best_move": best_move,
                        "alternatives": alternatives,
                    }
        
        # Cache miss - perform analysis
        # Get evaluation before move (check cache first)
        eval_before_centipawns = redis_client.get_evaluation(position_hash_before)
        if eval_before_centipawns is None:
            eval_before_centipawns = stockfish_client.get_evaluation(board, depth, shallow)
            if eval_before_centipawns is None:
                eval_before_centipawns = 0.0
            redis_client.set_evaluation(position_hash_before, eval_before_centipawns)
        
        eval_before = eval_before_centipawns / 100.0  # Convert to pawns
        
        # Make move
        material_change = get_material_change(board, move_obj)
        board.push(move_obj)
        position_hash_after = get_position_hash(board)
        
        # Run Stockfish analysis and pattern detection in parallel
        def get_stockfish_analysis():
            """Get Stockfish evaluation and best move."""
            eval_after_centipawns = redis_client.get_evaluation(position_hash_after)
            if eval_after_centipawns is None:
                eval_after_centipawns = stockfish_client.get_evaluation(board, depth, shallow)
                if eval_after_centipawns is None:
                    eval_after_centipawns = 0.0
                redis_client.set_evaluation(position_hash_after, eval_after_centipawns)
            
            analysis_result = stockfish_client.analyze_position(board, depth, shallow)
            return eval_after_centipawns, analysis_result
        
        def get_patterns():
            """Detect patterns."""
            return self.pattern_detector.detect_patterns(board, move_obj)
        
        # Run both in parallel
        (eval_after_centipawns, analysis_result), patterns = await asyncio.gather(
            asyncio.to_thread(get_stockfish_analysis),
            asyncio.to_thread(get_patterns)
        )
        
        eval_after = eval_after_centipawns / 100.0  # Convert to pawns
        
        # Calculate evaluation delta
        evaluation_delta = eval_after - eval_before
        
        # Classify move quality (convert to centipawns for classification)
        move_quality = classify_move_quality(evaluation_delta * 100)
        
        # Get best move and alternatives
        best_move = analysis_result.get("best_move")
        alternatives = analysis_result.get("alternatives", [])
        pv = analysis_result.get("pv", [])
        
        # Cache patterns
        redis_client.set_patterns(position_hash_before, patterns)
        
        # Generate explanation
        explanation, explanation_source = self.explanation_generator.generate_explanation(
            position_fen=fen,
            move=move_san,
            patterns=patterns,
            evaluation_delta=evaluation_delta,
            move_quality=move_quality,
            evaluation=eval_after,
            best_move=best_move,
            alternatives=alternatives,
            pv=pv,
            material_balance=get_material_balance(board),
            material_change=material_change,
        )
        
        # Cache explanation
        redis_client.set_explanation(position_hash_before, explanation)
        
        return {
            "move": move_san,
            "evaluation": eval_after,
            "evaluation_delta": evaluation_delta,
            "move_quality": move_quality,
            "patterns": patterns,
            "explanation": explanation,
            "best_move": best_move,
            "alternatives": alternatives,
        }
    

