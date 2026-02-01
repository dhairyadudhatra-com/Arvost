"""API route handlers."""
from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import text
from typing import Optional
from app.api.schemas import (
    SingleMoveAnalysisRequest,
    SingleMoveAnalysisResponse,
    HealthResponse,
    SaveAnalysisRequest,
    SaveAnalysisResponse,
)
from app.db.base import get_db
from app.services.analyzer import GameAnalyzer
from app.cache.redis_client import redis_client
from app.models.database import Game, MoveAnalysis
from app.utils.logger import logger
import asyncio
import uuid

router = APIRouter()
analyzer = GameAnalyzer()


@router.post("/analyze/move", response_model=SingleMoveAnalysisResponse)
async def analyze_single_move(
    request: SingleMoveAnalysisRequest,
    depth: Optional[int] = Query(None, description="Stockfish analysis depth (default: 8, shallow: 5)"),
    shallow: bool = Query(False, description="Use shallow depth for faster analysis"),
):
    """
    Analyze a single move/position (optimized for real-time analysis).
    
    - **fen**: FEN format position string
    - **move**: Move in SAN notation
    - **depth**: Optional Stockfish analysis depth
    - **shallow**: Use shallow depth mode for faster analysis (< 1 second)
    
    Returns analysis within 5 seconds. Uses aggressive caching for instant responses on cache hits.
    """
    try:
        # Set timeout for the analysis (5 seconds max)
        result = await asyncio.wait_for(
            analyzer.analyze_single_move(request.fen, request.move, depth, shallow),
            timeout=5.0
        )
        return SingleMoveAnalysisResponse(**result)
    except asyncio.TimeoutError:
        logger.warning(f"Analysis timeout for move {request.move} from position {request.fen[:20]}...")
        raise HTTPException(status_code=504, detail="Analysis timeout - request took longer than 5 seconds")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error analyzing move: {e}")
        raise HTTPException(status_code=500, detail="Failed to analyze move")


@router.post("/analysis/save", response_model=SaveAnalysisResponse)
async def save_analysis(
    request: SaveAnalysisRequest,
    db: Optional[Session] = Depends(get_db),
):
    """
    Save analysis session to database (optional persistence).
    
    This endpoint allows saving analysis results for later retrieval.
    Database is optional - if not available, returns success but doesn't persist.
    """
    if db is None:
        logger.info("Database not available, skipping persistence")
        return SaveAnalysisResponse(
            game_id=None,
            saved=False,
            message="Database not available - analysis not persisted"
        )
    
    try:
        # Create game record
        game = Game(
            id=uuid.uuid4(),
            pgn=request.pgn or "",
            fen=None,  # Could extract from first move if needed
            white_player=request.metadata.get("white_player") if request.metadata else None,
            black_player=request.metadata.get("black_player") if request.metadata else None,
            result=request.metadata.get("result") if request.metadata else None,
            date=request.metadata.get("date") if request.metadata else None,
            analysis_status="completed",
        )
        
        db.add(game)
        db.flush()  # Get game ID
        
        # Create move analysis records
        for idx, move_analysis in enumerate(request.moves, start=1):
            move_analysis_record = MoveAnalysis(
                game_id=game.id,
                move_number=idx,
                move=move_analysis.move,
                fen_before=None,  # Could be included in request if needed
                fen_after=None,
                evaluation=move_analysis.evaluation,
                evaluation_delta=move_analysis.evaluation_delta,
                move_quality=move_analysis.move_quality,
                best_move=move_analysis.best_move,
                alternatives=move_analysis.alternatives,
                patterns=move_analysis.patterns,
                explanation=move_analysis.explanation,
                explanation_source="template",  # All explanations are template-based now
            )
            db.add(move_analysis_record)
        
        db.commit()
        
        logger.info(f"Saved analysis session: {game.id} with {len(request.moves)} moves")
        return SaveAnalysisResponse(
            game_id=str(game.id),
            saved=True,
            message=f"Analysis saved successfully with {len(request.moves)} moves"
        )
    except Exception as e:
        logger.error(f"Error saving analysis: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to save analysis: {str(e)}")


@router.get("/health", response_model=HealthResponse)
async def health(db: Optional[Session] = Depends(get_db)):
    """
    Health check endpoint.
    
    Checks the health of the API and Redis cache.
    Database is optional for real-time analysis (only needed for persistence).
    """
    # Check Redis connection (required for caching)
    redis_health = redis_client.health_check()
    redis_healthy = redis_health.get("status") == "healthy"
    
    # Database is optional - only check if available
    db_healthy = True
    if db is not None:
        try:
            db.execute(text("SELECT 1"))
            db_healthy = True
        except Exception as e:
            logger.warning(f"Database health check failed (optional): {e}")
            db_healthy = False
    
    # Overall health status - Redis is critical, DB is optional
    if redis_healthy:
        return HealthResponse(status="healthy")
    else:
        logger.warning(f"Health check failed - Redis: {redis_healthy}")
        return HealthResponse(status="unhealthy")

