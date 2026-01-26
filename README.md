# Chess Game Review Backend

A FastAPI-based backend service for analyzing chess games using Stockfish engine and hybrid template+SLM explanation generation.

## Features

- Parse PGN/FEN chess game formats
- Analyze games using Stockfish engine
- Generate move-by-move explanations using templates and SLM
- Cache explanations and evaluations using Redis
- Persistent storage using PostgreSQL
- RESTful API endpoints

## Project Structure

```
backend/
├── src/app/
│   ├── main.py                 # FastAPI app entry point
│   ├── config.py               # Configuration management
│   ├── api/
│   │   ├── routes.py           # API endpoints
│   │   └── schemas.py          # Pydantic models
│   ├── core/
│   │   ├── game_parser.py      # PGN/FEN parsing
│   │   ├── stockfish_client.py # Stockfish integration
│   │   └── pattern_detector.py # Pattern recognition
│   ├── services/
│   │   ├── analyzer.py         # Main game analysis orchestrator
│   │   ├── explanation_generator.py # Explanation logic
│   │   ├── template_engine.py  # Template-based explanations
│   │   └── slm_client.py       # SLM API client
│   ├── models/
│   │   └── database.py         # SQLAlchemy models
│   ├── cache/
│   │   └── redis_client.py     # Redis caching layer
│   ├── db/
│   │   ├── base.py             # SQLAlchemy Base and session
│   │   └── migrations/         # Alembic migrations directory
│   └── utils/
│       ├── chess_utils.py      # Chess helper functions
│       └── logger.py           # Logging setup
├── alembic.ini                  # Alembic configuration
├── requirements.txt
└── README.md
```

## Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Set up environment variables:
```bash
cp .env.example .env
# Edit .env with your configuration
```

3. Set up database:
```bash
# Create database
createdb chess_review

# Run migrations
alembic upgrade head
```

4. Run the application:
```bash
uvicorn src.app.main:app --reload
```

## API Endpoints

- `POST /api/v1/analyze` - Analyze a complete game
- `GET /api/v1/analysis/{game_id}` - Retrieve stored analysis
- `POST /api/v1/analyze/move` - Analyze single move/position
- `GET /api/v1/health` - Health check

## Development

### Database Migrations

```bash
# Create a new migration
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head

# Rollback migration
alembic downgrade -1
```

