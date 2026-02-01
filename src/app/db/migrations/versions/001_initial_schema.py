"""initial_schema

Revision ID: 001_initial_schema
Revises: 
Create Date: 2024-01-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '001_initial_schema'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create games table
    op.create_table(
        'games',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('pgn', sa.Text(), nullable=False),
        sa.Column('fen', sa.Text(), nullable=True),
        sa.Column('white_player', sa.String(length=255), nullable=True),
        sa.Column('black_player', sa.String(length=255), nullable=True),
        sa.Column('result', sa.String(length=50), nullable=True),
        sa.Column('date', sa.Date(), nullable=True),
        sa.Column('analysis_status', sa.String(length=50), server_default='pending'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    
    # Create indexes for games table
    op.create_index('idx_analysis_status', 'games', ['analysis_status'])
    op.create_index('idx_created_at', 'games', ['created_at'])
    
    # Create move_analyses table
    op.create_table(
        'move_analyses',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('game_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('move_number', sa.Integer(), nullable=False),
        sa.Column('move', sa.String(length=20), nullable=False),
        sa.Column('fen_before', sa.Text(), nullable=False),
        sa.Column('fen_after', sa.Text(), nullable=False),
        sa.Column('evaluation', sa.Float(), nullable=False),
        sa.Column('evaluation_delta', sa.Float(), nullable=False),
        sa.Column('move_quality', sa.String(length=50), nullable=False),
        sa.Column('best_move', sa.String(length=20), nullable=True),
        sa.Column('alternatives', postgresql.JSONB(), nullable=True),
        sa.Column('patterns', postgresql.JSONB(), nullable=True),
        sa.Column('explanation', sa.Text(), nullable=False),
        sa.Column('explanation_source', sa.String(length=50), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['game_id'], ['games.id'], ),
    )
    
    # Create indexes for move_analyses table
    op.create_index('idx_game_id', 'move_analyses', ['game_id'])
    op.create_index('idx_move_number', 'move_analyses', ['move_number'])


def downgrade() -> None:
    # Drop indexes
    op.drop_index('idx_move_number', table_name='move_analyses')
    op.drop_index('idx_game_id', table_name='move_analyses')
    op.drop_index('idx_created_at', table_name='games')
    op.drop_index('idx_analysis_status', table_name='games')
    
    # Drop tables
    op.drop_table('move_analyses')
    op.drop_table('games')

