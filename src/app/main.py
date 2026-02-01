"""FastAPI application entry point."""
import time
import uuid
from contextlib import asynccontextmanager
from typing import Callable
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from sqlalchemy import text
from app.config import settings
from app.api.routes import router
from app.db.base import SessionLocal
from app.cache.redis_client import redis_client
from app.utils.logger import logger


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for startup and shutdown events.
    
    Handles:
    - Database connection verification
    - Redis connection verification
    - Resource cleanup on shutdown
    """
    # Startup
    logger.info(f"Starting {settings.app_name} v{settings.app_version}")
    
    # Verify database connection
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
        logger.info("Database connection verified")
    except Exception as e:
        logger.error(f"Database connection failed: {e}")
        logger.warning("Application starting without database connection")
    
    # Verify Redis connection
    redis_health = redis_client.health_check()
    if redis_health.get("status") == "healthy":
        logger.info("Redis connection verified")
    else:
        logger.warning(f"Redis connection failed: {redis_health.get('error', 'Unknown error')}")
        logger.warning("Application starting without Redis cache")
    
    logger.info("Application startup complete")
    
    yield
    
    # Shutdown
    logger.info("Application shutting down")
    # Cleanup resources if needed
    if redis_client.client:
        try:
            redis_client.client.close()
            logger.info("Redis connection closed")
        except Exception as e:
            logger.error(f"Error closing Redis connection: {e}")
    logger.info("Application shutdown complete")


# Create FastAPI app with lifespan events
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    debug=settings.debug,
    lifespan=lifespan,
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
)


# Request ID middleware for tracing
@app.middleware("http")
async def add_request_id(request: Request, call_next: Callable):
    """Add unique request ID to each request for tracing."""
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    
    # Add request ID to response headers
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    
    return response


# Request logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next: Callable):
    """Log incoming requests and response times."""
    start_time = time.time()
    request_id = getattr(request.state, "request_id", "unknown")
    
    # Log request
    logger.info(
        f"Request: {request.method} {request.url.path} | "
        f"Request-ID: {request_id} | "
        f"Client: {request.client.host if request.client else 'unknown'}"
    )
    
    # Process request
    try:
        response = await call_next(request)
        process_time = time.time() - start_time
        
        # Log response
        logger.info(
            f"Response: {request.method} {request.url.path} | "
            f"Status: {response.status_code} | "
            f"Request-ID: {request_id} | "
            f"Time: {process_time:.3f}s"
        )
        
        # Add process time to response headers
        response.headers["X-Process-Time"] = str(process_time)
        
        return response
    except Exception as e:
        process_time = time.time() - start_time
        logger.error(
            f"Request failed: {request.method} {request.url.path} | "
            f"Request-ID: {request_id} | "
            f"Time: {process_time:.3f}s | "
            f"Error: {str(e)}"
        )
        raise


# CORS middleware with environment-based configuration
cors_origins = ["*"] if settings.debug else [
    "http://localhost:3000",
    "http://localhost:8000",
    # Add production origins here
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "X-Process-Time"],
)


# Security headers middleware
@app.middleware("http")
async def add_security_headers(request: Request, call_next: Callable):
    """Add security headers to responses."""
    response = await call_next(request)
    
    # Add security headers
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    
    if not settings.debug:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    
    return response


# Global exception handlers
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle request validation errors."""
    request_id = getattr(request.state, "request_id", "unknown")
    logger.warning(
        f"Validation error: {request.method} {request.url.path} | "
        f"Request-ID: {request_id} | "
        f"Errors: {exc.errors()}"
    )
    
    return JSONResponse(
        status_code=422,
        content={
            "error": "Validation error",
            "detail": exc.errors(),
            "request_id": request_id,
        },
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Handle HTTP exceptions."""
    request_id = getattr(request.state, "request_id", "unknown")
    
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.detail,
            "status_code": exc.status_code,
            "request_id": request_id,
        },
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle general exceptions."""
    request_id = getattr(request.state, "request_id", "unknown")
    logger.error(
        f"Unhandled exception: {request.method} {request.url.path} | "
        f"Request-ID: {request_id} | "
        f"Error: {str(exc)}",
        exc_info=True,
    )
    
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": "An unexpected error occurred" if not settings.debug else str(exc),
            "request_id": request_id,
        },
    )


# Include API routes
app.include_router(router, prefix="/api/v1", tags=["api"])


# Root endpoint
@app.get("/", tags=["general"])
async def root():
    """Root endpoint with API information."""
    return {
        "message": "Chess Game Review API",
        "version": settings.app_version,
        "docs": "/docs" if settings.debug else "disabled",
    }


# Health check endpoint (basic, detailed health check is in routes)
@app.get("/health", tags=["general"])
async def health_check():
    """Basic health check endpoint."""
    return {"status": "healthy", "version": settings.app_version}

