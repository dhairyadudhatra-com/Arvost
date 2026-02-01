"""SQLAlchemy database models."""
from sqlalchemy import Column, String, Integer, Float, Text, Date, DateTime, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.sql import func
import uuid
from app.db.base import Base


class Game(Base):
    """Game model for storing chess games."""
    __tablename__ = "games"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    pgn = Column(Text, nullable=False)
    fen = Column(Text, nullable=True)  # Starting position FEN
    white_player = Column(String(255), nullable=True)
    black_player = Column(String(255), nullable=True)
    result = Column(String(50), nullable=True)
    date = Column(Date, nullable=True)
    analysis_status = Column(String(50), default="pending")  # pending/completed/failed
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Indexes
    __table_args__ = (
        Index('idx_analysis_status', 'analysis_status'),
        Index('idx_created_at', 'created_at'),
    )


class MoveAnalysis(Base):
    """Move analysis model for storing move-by-move analysis."""
    __tablename__ = "move_analyses"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    game_id = Column(UUID(as_uuid=True), ForeignKey("games.id"), nullable=False)
    move_number = Column(Integer, nullable=False)
    move = Column(String(20), nullable=False)  # Move in SAN notation
    fen_before = Column(Text, nullable=False)  # Position before move
    fen_after = Column(Text, nullable=False)  # Position after move
    evaluation = Column(Float, nullable=False)  # Engine evaluation
    evaluation_delta = Column(Float, nullable=False)  # Change in evaluation
    move_quality = Column(String(50), nullable=False)  # brilliant/good/average/inaccuracy/mistake/blunder
    best_move = Column(String(20), nullable=True)  # Best move according to engine
    alternatives = Column(JSONB, nullable=True)  # Alternative moves with evaluations
    patterns = Column(JSONB, nullable=True)  # Detected patterns (tactical/positional)
    explanation = Column(Text, nullable=False)  # Generated explanation
    explanation_source = Column(String(50), nullable=False)  # template/slm
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Indexes
    __table_args__ = (
        Index('idx_game_id', 'game_id'),
        Index('idx_move_number', 'move_number'),
    )

