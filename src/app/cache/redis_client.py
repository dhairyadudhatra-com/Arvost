"""Redis cache client for caching explanations and evaluations."""
import redis
import json
from typing import Optional, Any, List, Dict
from app.config import settings
from app.utils.logger import logger


class RedisClient:
    """Redis client for caching chess analysis data with TTL management and invalidation strategies."""
    
    # Key prefixes for different cache types
    KEY_PREFIX_EXPLANATION = "explanation:"
    KEY_PREFIX_EVALUATION = "evaluation:"
    KEY_PREFIX_PATTERNS = "patterns:"
    KEY_PREFIX_ANALYSIS = "analysis:"
    
    def __init__(self):
        """Initialize Redis connection with retry logic."""
        self.client = None
        self._connect()
    
    def _connect(self) -> bool:
        """
        Establish Redis connection with error handling.
        
        Returns:
            True if connection successful, False otherwise
        """
        try:
            self.client = redis.Redis(
                host=settings.redis_host,
                port=settings.redis_port,
                db=settings.redis_db,
                password=settings.redis_password,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5,
                retry_on_timeout=True,
                health_check_interval=30,
            )
            # Test connection
            self.client.ping()
            logger.info("Redis connection established")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            self.client = None
            return False
    
    def _ensure_connection(self) -> bool:
        """
        Ensure Redis connection is active, reconnect if needed.
        
        Returns:
            True if connection is active, False otherwise
        """
        if self.client is None:
            return self._connect()
        
        try:
            self.client.ping()
            return True
        except (redis.ConnectionError, redis.TimeoutError) as e:
            logger.warning(f"Redis connection lost, attempting reconnect: {e}")
            return self._connect()
        except Exception as e:
            logger.error(f"Unexpected Redis error: {e}")
            return False
    
    def health_check(self) -> Dict[str, Any]:
        """
        Check Redis connection health and return status.
        
        Returns:
            Dictionary with health status information
        """
        if not self._ensure_connection():
            return {
                "status": "unhealthy",
                "connected": False,
                "error": "Cannot connect to Redis"
            }
        
        try:
            info = self.client.info()
            return {
                "status": "healthy",
                "connected": True,
                "redis_version": info.get("redis_version"),
                "used_memory_human": info.get("used_memory_human"),
                "connected_clients": info.get("connected_clients"),
            }
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return {
                "status": "unhealthy",
                "connected": False,
                "error": str(e)
            }
    
    def get_explanation(self, position_hash: str) -> Optional[str]:
        """
        Get cached explanation for a position.
        
        Args:
            position_hash: Hash of the chess position
            
        Returns:
            Cached explanation or None if not found
        """
        if not self._ensure_connection():
            return None
        
        try:
            key = f"{self.KEY_PREFIX_EXPLANATION}{position_hash}"
            value = self.client.get(key)
            if value:
                logger.debug(f"Cache hit for explanation: {position_hash}")
            return value
        except Exception as e:
            logger.error(f"Failed to get explanation from cache: {e}")
            return None
    
    def set_explanation(
        self, 
        position_hash: str, 
        explanation: str, 
        ttl: Optional[int] = None
    ) -> bool:
        """
        Cache explanation for a position.
        
        Args:
            position_hash: Hash of the chess position
            explanation: Explanation text to cache
            ttl: Time to live in seconds (defaults to cache_ttl_explanations)
            
        Returns:
            True if successful, False otherwise
        """
        if not self._ensure_connection():
            return False
        
        try:
            key = f"{self.KEY_PREFIX_EXPLANATION}{position_hash}"
            ttl = ttl or settings.cache_ttl_explanations
            self.client.setex(key, ttl, explanation)
            logger.debug(f"Cached explanation for position: {position_hash} (TTL: {ttl}s)")
            return True
        except Exception as e:
            logger.error(f"Failed to set explanation in cache: {e}")
            return False
    
    def get_evaluation(self, position_hash: str) -> Optional[float]:
        """
        Get cached evaluation for a position.
        
        Args:
            position_hash: Hash of the chess position
            
        Returns:
            Cached evaluation or None if not found
        """
        if not self._ensure_connection():
            return None
        
        try:
            key = f"{self.KEY_PREFIX_EVALUATION}{position_hash}"
            value = self.client.get(key)
            if value:
                logger.debug(f"Cache hit for evaluation: {position_hash}")
                return float(value)
            return None
        except (ValueError, TypeError) as e:
            logger.warning(f"Invalid evaluation format in cache: {e}")
            return None
        except Exception as e:
            logger.error(f"Failed to get evaluation from cache: {e}")
            return None
    
    def set_evaluation(
        self, 
        position_hash: str, 
        evaluation: float, 
        ttl: Optional[int] = None
    ) -> bool:
        """
        Cache evaluation for a position.
        
        Args:
            position_hash: Hash of the chess position
            evaluation: Evaluation value to cache
            ttl: Time to live in seconds (defaults to cache_ttl_evaluations)
            
        Returns:
            True if successful, False otherwise
        """
        if not self._ensure_connection():
            return False
        
        try:
            key = f"{self.KEY_PREFIX_EVALUATION}{position_hash}"
            ttl = ttl or settings.cache_ttl_evaluations
            self.client.setex(key, ttl, str(evaluation))
            logger.debug(f"Cached evaluation for position: {position_hash} (TTL: {ttl}s)")
            return True
        except Exception as e:
            logger.error(f"Failed to set evaluation in cache: {e}")
            return False
    
    def get_patterns(self, position_hash: str) -> Optional[List[Dict[str, Any]]]:
        """
        Get cached patterns for a position.
        
        Args:
            position_hash: Hash of the chess position
            
        Returns:
            Cached patterns list or None if not found
        """
        if not self._ensure_connection():
            return None
        
        try:
            key = f"{self.KEY_PREFIX_PATTERNS}{position_hash}"
            value = self.client.get(key)
            if value:
                return json.loads(value)
            return None
        except json.JSONDecodeError as e:
            logger.warning(f"Invalid JSON format in cached patterns: {e}")
            return None
        except Exception as e:
            logger.error(f"Failed to get patterns from cache: {e}")
            return None
    
    def set_patterns(
        self, 
        position_hash: str, 
        patterns: List[Dict[str, Any]], 
        ttl: Optional[int] = None
    ) -> bool:
        """
        Cache patterns for a position.
        
        Args:
            position_hash: Hash of the chess position
            patterns: List of pattern dictionaries to cache
            ttl: Time to live in seconds (defaults to cache_ttl_evaluations)
            
        Returns:
            True if successful, False otherwise
        """
        if not self._ensure_connection():
            return False
        
        try:
            key = f"{self.KEY_PREFIX_PATTERNS}{position_hash}"
            ttl = ttl or settings.cache_ttl_evaluations  # Use same TTL as evaluations
            value = json.dumps(patterns)
            self.client.setex(key, ttl, value)
            logger.debug(f"Cached patterns for position: {position_hash} (TTL: {ttl}s)")
            return True
        except Exception as e:
            logger.error(f"Failed to set patterns in cache: {e}")
            return False
    
    def get_ttl(self, position_hash: str, cache_type: str = "explanation") -> Optional[int]:
        """
        Get remaining TTL for a cached position.
        
        Args:
            position_hash: Hash of the chess position
            cache_type: Type of cache ('explanation', 'evaluation', 'patterns')
            
        Returns:
            Remaining TTL in seconds, -1 if key exists but has no TTL, None if key doesn't exist
        """
        if not self._ensure_connection():
            return None
        
        try:
            prefix_map = {
                "explanation": self.KEY_PREFIX_EXPLANATION,
                "evaluation": self.KEY_PREFIX_EVALUATION,
                "patterns": self.KEY_PREFIX_PATTERNS,
            }
            prefix = prefix_map.get(cache_type, self.KEY_PREFIX_EXPLANATION)
            key = f"{prefix}{position_hash}"
            ttl = self.client.ttl(key)
            return ttl
        except Exception as e:
            logger.error(f"Failed to get TTL: {e}")
            return None
    
    def extend_ttl(
        self, 
        position_hash: str, 
        additional_seconds: int, 
        cache_type: str = "explanation"
    ) -> bool:
        """
        Extend TTL for a cached position.
        
        Args:
            position_hash: Hash of the chess position
            additional_seconds: Seconds to add to current TTL
            cache_type: Type of cache ('explanation', 'evaluation', 'patterns')
            
        Returns:
            True if successful, False otherwise
        """
        if not self._ensure_connection():
            return False
        
        try:
            prefix_map = {
                "explanation": self.KEY_PREFIX_EXPLANATION,
                "evaluation": self.KEY_PREFIX_EVALUATION,
                "patterns": self.KEY_PREFIX_PATTERNS,
            }
            prefix = prefix_map.get(cache_type, self.KEY_PREFIX_EXPLANATION)
            key = f"{prefix}{position_hash}"
            current_ttl = self.client.ttl(key)
            
            if current_ttl == -2:  # Key doesn't exist
                logger.warning(f"Cannot extend TTL for non-existent key: {key}")
                return False
            
            if current_ttl == -1:  # Key exists but has no TTL
                # Set a new TTL
                default_ttl = (
                    settings.cache_ttl_explanations 
                    if cache_type == "explanation" 
                    else settings.cache_ttl_evaluations
                )
                self.client.expire(key, default_ttl + additional_seconds)
            else:
                # Extend existing TTL
                self.client.expire(key, current_ttl + additional_seconds)
            
            logger.debug(f"Extended TTL for {key} by {additional_seconds}s")
            return True
        except Exception as e:
            logger.error(f"Failed to extend TTL: {e}")
            return False
    
    def refresh_ttl(
        self, 
        position_hash: str, 
        cache_type: str = "explanation",
        ttl: Optional[int] = None
    ) -> bool:
        """
        Refresh TTL for a cached position (reset to full TTL).
        
        Args:
            position_hash: Hash of the chess position
            cache_type: Type of cache ('explanation', 'evaluation', 'patterns')
            ttl: New TTL value (uses default if not provided)
            
        Returns:
            True if successful, False otherwise
        """
        if not self._ensure_connection():
            return False
        
        try:
            prefix_map = {
                "explanation": self.KEY_PREFIX_EXPLANATION,
                "evaluation": self.KEY_PREFIX_EVALUATION,
                "patterns": self.KEY_PREFIX_PATTERNS,
            }
            prefix = prefix_map.get(cache_type, self.KEY_PREFIX_EXPLANATION)
            key = f"{prefix}{position_hash}"
            
            if not self.client.exists(key):
                logger.warning(f"Cannot refresh TTL for non-existent key: {key}")
                return False
            
            if ttl is None:
                ttl = (
                    settings.cache_ttl_explanations 
                    if cache_type == "explanation" 
                    else settings.cache_ttl_evaluations
                )
            
            self.client.expire(key, ttl)
            logger.debug(f"Refreshed TTL for {key} to {ttl}s")
            return True
        except Exception as e:
            logger.error(f"Failed to refresh TTL: {e}")
            return False
    
    def invalidate_position(self, position_hash: str) -> bool:
        """
        Invalidate all cache entries for a position.
        
        Args:
            position_hash: Hash of the chess position
            
        Returns:
            True if successful, False otherwise
        """
        if not self._ensure_connection():
            return False
        
        try:
            keys = [
                f"{self.KEY_PREFIX_EXPLANATION}{position_hash}",
                f"{self.KEY_PREFIX_EVALUATION}{position_hash}",
                f"{self.KEY_PREFIX_PATTERNS}{position_hash}",
                f"{self.KEY_PREFIX_ANALYSIS}{position_hash}",
            ]
            deleted = self.client.delete(*keys)
            logger.debug(f"Invalidated cache for position: {position_hash} ({deleted} keys deleted)")
            return True
        except Exception as e:
            logger.error(f"Failed to invalidate cache: {e}")
            return False
    
    def invalidate_by_pattern(self, pattern: str) -> int:
        """
        Invalidate cache entries matching a key pattern.
        
        Args:
            pattern: Redis key pattern (e.g., "explanation:*", "*:abc123")
            
        Returns:
            Number of keys deleted
        """
        if not self._ensure_connection():
            return 0
        
        try:
            keys = list(self.client.scan_iter(match=pattern))
            if not keys:
                return 0
            
            deleted = self.client.delete(*keys)
            logger.info(f"Invalidated {deleted} cache entries matching pattern: {pattern}")
            return deleted
        except Exception as e:
            logger.error(f"Failed to invalidate by pattern: {e}")
            return 0
    
    def invalidate_all_explanations(self) -> int:
        """
        Invalidate all cached explanations.
        
        Returns:
            Number of keys deleted
        """
        return self.invalidate_by_pattern(f"{self.KEY_PREFIX_EXPLANATION}*")
    
    def invalidate_all_evaluations(self) -> int:
        """
        Invalidate all cached evaluations.
        
        Returns:
            Number of keys deleted
        """
        return self.invalidate_by_pattern(f"{self.KEY_PREFIX_EVALUATION}*")
    
    def invalidate_all_patterns(self) -> int:
        """
        Invalidate all cached patterns.
        
        Returns:
            Number of keys deleted
        """
        return self.invalidate_by_pattern(f"{self.KEY_PREFIX_PATTERNS}*")
    
    def bulk_get_evaluations(
        self, 
        position_hashes: List[str]
    ) -> Dict[str, Optional[float]]:
        """
        Get multiple evaluations in a single operation.
        
        Args:
            position_hashes: List of position hashes
            
        Returns:
            Dictionary mapping position_hash to evaluation (or None if not found)
        """
        if not self._ensure_connection() or not position_hashes:
            return {ph: None for ph in position_hashes}
        
        try:
            keys = [f"{self.KEY_PREFIX_EVALUATION}{ph}" for ph in position_hashes]
            values = self.client.mget(keys)
            
            result = {}
            for ph, value in zip(position_hashes, values):
                try:
                    result[ph] = float(value) if value else None
                except (ValueError, TypeError):
                    result[ph] = None
            
            return result
        except Exception as e:
            logger.error(f"Failed to bulk get evaluations: {e}")
            return {ph: None for ph in position_hashes}
    
    def bulk_set_evaluations(
        self, 
        evaluations: Dict[str, float], 
        ttl: Optional[int] = None
    ) -> int:
        """
        Set multiple evaluations in a single operation.
        
        Args:
            evaluations: Dictionary mapping position_hash to evaluation
            ttl: Time to live in seconds (defaults to cache_ttl_evaluations)
            
        Returns:
            Number of successfully cached evaluations
        """
        if not self._ensure_connection() or not evaluations:
            return 0
        
        try:
            ttl = ttl or settings.cache_ttl_evaluations
            pipe = self.client.pipeline()
            
            for position_hash, evaluation in evaluations.items():
                key = f"{self.KEY_PREFIX_EVALUATION}{position_hash}"
                pipe.setex(key, ttl, str(evaluation))
            
            results = pipe.execute()
            success_count = sum(1 for r in results if r)
            logger.debug(f"Bulk cached {success_count}/{len(evaluations)} evaluations")
            return success_count
        except Exception as e:
            logger.error(f"Failed to bulk set evaluations: {e}")
            return 0
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics.
        
        Returns:
            Dictionary with cache statistics
        """
        if not self._ensure_connection():
            return {
                "status": "disconnected",
                "explanation_count": 0,
                "evaluation_count": 0,
                "patterns_count": 0,
            }
        
        try:
            explanation_keys = list(
                self.client.scan_iter(match=f"{self.KEY_PREFIX_EXPLANATION}*")
            )
            evaluation_keys = list(
                self.client.scan_iter(match=f"{self.KEY_PREFIX_EVALUATION}*")
            )
            patterns_keys = list(
                self.client.scan_iter(match=f"{self.KEY_PREFIX_PATTERNS}*")
            )
            
            return {
                "status": "connected",
                "explanation_count": len(explanation_keys),
                "evaluation_count": len(evaluation_keys),
                "patterns_count": len(patterns_keys),
                "total_keys": len(explanation_keys) + len(evaluation_keys) + len(patterns_keys),
            }
        except Exception as e:
            logger.error(f"Failed to get cache stats: {e}")
            return {
                "status": "error",
                "error": str(e),
            }


# Global Redis client instance
redis_client = RedisClient()

