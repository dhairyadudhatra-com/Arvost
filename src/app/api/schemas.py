"""Pydantic schemas for API request/response models."""
from __future__ import annotations

from pydantic import BaseModel, Field, model_validator, ConfigDict
from typing import Optional, List, Dict, Any, Literal, Union
from datetime import date as date_type


# Move quality type
MoveQuality = Literal["brilliant", "good", "average", "inaccuracy", "mistake", "blunder"]


class AnalyzeRequest(BaseModel):
    """
    Request schema for game analysis endpoint.
    
    Accepts either a PGN string (for full game analysis) or FEN string
    (for single position analysis).
    """
    pgn: Optional[str] = Field(
        None,
        description="PGN format game string. Required for full game analysis.",
        examples=["[Event \"Test Game\"]\n[Site \"?\"]\n[Date \"2024.01.01\"]\n1. e4 e5 2. Nf3 Nc6 3. Bb5"]
    )
    fen: Optional[str] = Field(
        None,
        description="FEN format position string. Use /analyze/move endpoint for single position analysis.",
        examples=["rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"]
    )
    
    @model_validator(mode="after")
    def validate_at_least_one_provided(self):
        """Ensure at least one of pgn or fen is provided."""
        if self.pgn is None and self.fen is None:
            raise ValueError("Either 'pgn' or 'fen' must be provided")
        return self
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "pgn": "[Event \"Test Game\"]\n[Site \"?\"]\n[Date \"2024.01.01\"]\n1. e4 e5 2. Nf3 Nc6 3. Bb5"
            }
        }
    }


class PatternInfo(BaseModel):
    """
    Schema for pattern information detected in a position.
    
    Patterns can be tactical (fork, pin, skewer, discovered attack),
    positional (weak square, piece activity, king safety), or
    endgame (pawn structure, king activity).
    """
    pattern_type: str = Field(..., description="Type of pattern (e.g., 'fork', 'pin', 'weak_square')")
    category: str = Field(..., description="Pattern category: 'tactical', 'positional', or 'endgame'")
    description: Optional[str] = Field(None, description="Human-readable description of the pattern")
    pieces: Optional[List[str]] = Field(None, description="Pieces involved in the pattern")
    squares: Optional[List[str]] = Field(None, description="Squares involved in the pattern")
    severity: Optional[str] = Field(None, description="Pattern severity or importance")
    metadata: Optional[Any] = Field(None, description="Additional pattern metadata")


class AlternativeMove(BaseModel):
    """Schema for alternative move suggestions."""
    move: str = Field(..., description="Move in SAN notation")
    evaluation: float = Field(..., description="Evaluation after this move (in pawns)")
    centipawn_loss: Optional[float] = Field(None, description="Centipawn loss compared to best move")


class MoveAnalysisResponse(BaseModel):
    """
    Response schema for a single move analysis.
    
    Contains evaluation, move quality, detected patterns, and explanation
    for a single move in a game.
    """
    model_config = ConfigDict(
        arbitrary_types_allowed=True,
        json_schema_extra={
            "example": {
                "move_number": 1,
                "move": "e4",
                "evaluation": 0.3,
                "evaluation_delta": 0.3,
                "move_quality": "good",
                "patterns": [
                    {
                        "pattern_type": "pawn_structure",
                        "category": "positional",
                        "description": "Central pawn advance"
                    }
                ],
                "explanation": "White opens with e4, a strong central pawn move that controls key squares...",
                "best_move": "e4",
                "alternatives": [
                    {"move": "d4", "evaluation": 0.2}
                ]
            }
        }
    )
    
    move_number: int = Field(..., description="Move number in the game", ge=1)
    move: str = Field(..., description="Move in SAN notation")
    evaluation: float = Field(..., description="Position evaluation after the move (in pawns, positive favors white)")
    evaluation_delta: float = Field(..., description="Change in evaluation caused by this move (in pawns)")
    move_quality: MoveQuality = Field(..., description="Classification of move quality")
    patterns: List[Any] = Field(
        default_factory=list,
        description="List of detected patterns (tactical, positional, endgame)"
    )
    explanation: str = Field(..., description="Generated explanation for the move")
    best_move: Optional[str] = Field(None, description="Best move according to engine (SAN notation)")
    alternatives: List[Any] = Field(
        default_factory=list,
        description="Alternative moves with evaluations"
    )


class GameMetadata(BaseModel):
    """
    Game metadata extracted from PGN headers.
    
    Contains information about players, game result, and date.
    """
    model_config = ConfigDict(
        arbitrary_types_allowed=True,
        json_schema_extra={
            "example": {
                "white_player": "Magnus Carlsen",
                "black_player": "Hikaru Nakamura",
                "result": "1-0",
                "date": "2024-01-15"
            }
        }
    )
    
    white_player: Optional[str] = Field(None, description="Name of white player")
    black_player: Optional[str] = Field(None, description="Name of black player")
    result: Optional[str] = Field(
        None,
        description="Game result: '1-0' (white wins), '0-1' (black wins), '1/2-1/2' (draw), or '*' (ongoing)"
    )
    date: Optional[date_type] = Field(default=None, description="Date the game was played")


class GameAnalysisResponse(BaseModel):
    """
    Response schema for complete game analysis.
    
    Contains game metadata and move-by-move analysis with explanations.
    """
    game_id: str = Field(..., description="Unique identifier for the game (UUID)")
    metadata: GameMetadata = Field(..., description="Game metadata")
    moves: List[MoveAnalysisResponse] = Field(..., description="List of move analyses")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "game_id": "123e4567-e89b-12d3-a456-426614174000",
                "metadata": {
                    "white_player": "Player1",
                    "black_player": "Player2",
                    "result": "1-0",
                    "date": "2024-01-15"
                },
                "moves": []
            }
        }
    }


class SingleMoveAnalysisRequest(BaseModel):
    """
    Request schema for single move analysis endpoint.
    
    Analyzes a single move in a given position.
    """
    fen: str = Field(
        ...,
        description="FEN format position string",
        examples=["rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"]
    )
    move: str = Field(
        ...,
        description="Move in SAN notation to analyze",
        examples=["e4", "Nf3", "O-O"]
    )
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
                "move": "e4"
            }
        }
    }


class SingleMoveAnalysisResponse(BaseModel):
    """
    Response schema for single move analysis endpoint.
    
    Contains analysis for a single move including evaluation, patterns, and explanation.
    """
    model_config = ConfigDict(
        arbitrary_types_allowed=True,
        json_schema_extra={
            "example": {
                "move": "e4",
                "evaluation": 0.3,
                "evaluation_delta": 0.3,
                "move_quality": "good",
                "patterns": [],
                "explanation": "White opens with e4, a strong central pawn move...",
                "best_move": "e4",
                "alternatives": []
            }
        }
    )
    
    move: str = Field(..., description="Move in SAN notation that was analyzed")
    evaluation: float = Field(..., description="Position evaluation after the move (in pawns)")
    evaluation_delta: float = Field(..., description="Change in evaluation caused by this move (in pawns)")
    move_quality: MoveQuality = Field(..., description="Classification of move quality")
    patterns: List[Any] = Field(
        default_factory=list,
        description="List of detected patterns"
    )
    explanation: str = Field(..., description="Generated explanation for the move")
    best_move: Optional[str] = Field(None, description="Best move according to engine (SAN notation)")
    alternatives: List[Any] = Field(
        default_factory=list,
        description="Alternative moves with evaluations"
    )


class HealthResponse(BaseModel):
    """Response schema for health check endpoint."""
    status: Literal["healthy", "unhealthy"] = Field(..., description="Service health status")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "status": "healthy"
            }
        }
    }


class ErrorResponse(BaseModel):
    """Response schema for error responses."""
    detail: str = Field(..., description="Error message describing what went wrong")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "detail": "Invalid PGN format"
            }
        }
    }


class SaveAnalysisRequest(BaseModel):
    """Request schema for saving analysis session."""
    pgn: Optional[str] = Field(None, description="PGN format game string")
    moves: List[SingleMoveAnalysisResponse] = Field(..., description="List of analyzed moves")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Optional game metadata")


class SaveAnalysisResponse(BaseModel):
    """Response schema for save analysis endpoint."""
    game_id: Optional[str] = Field(None, description="Saved game ID (if persistence enabled)")
    saved: bool = Field(..., description="Whether the analysis was saved")
    message: str = Field(..., description="Status message")

