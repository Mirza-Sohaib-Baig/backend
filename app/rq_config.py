"""
RQ (Redis Queue) configuration
"""

import redis
from rq import Queue
from typing import Dict, Optional
from app.core.config import settings
from app.core.logging_config import get_logger

logger = get_logger(__name__)

# Redis connection
redis_conn: Optional[redis.Redis] = None

# Queues for each scraper
fannie_mae_queue: Optional[Queue] = None
housingwire_queue: Optional[Queue] = None
reggora_queue: Optional[Queue] = None
default_queue: Optional[Queue] = None

# Queue mapping
QUEUE_MAP: Dict[str, Optional[Queue]] = {}


def get_redis_connection() -> redis.Redis:
    """Get or create Redis connection"""
    global redis_conn
    
    if redis_conn is None:
        # Parse Redis URL if provided, otherwise use individual settings
        if settings.REDIS_URL:
            redis_conn = redis.from_url(settings.REDIS_URL, decode_responses=False)
        else:
            redis_conn = redis.Redis(
                host=getattr(settings, 'REDIS_HOST', 'localhost'),
                port=getattr(settings, 'REDIS_PORT', 6379),
                db=getattr(settings, 'REDIS_DB', 0),
                password=getattr(settings, 'REDIS_PASSWORD', None),
                decode_responses=False  # RQ needs bytes
            )
        
        # Test connection
        try:
            redis_conn.ping()
            logger.info("Redis connection established")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise
    
    return redis_conn


def get_queue(queue_name: str) -> Queue:
    """Get or create a queue by name"""
    global fannie_mae_queue, housingwire_queue, reggora_queue, default_queue
    
    conn = get_redis_connection()
    
    if queue_name == 'fannie_mae':
        if fannie_mae_queue is None:
            fannie_mae_queue = Queue('fannie_mae', connection=conn)
        return fannie_mae_queue
    elif queue_name == 'housingwire':
        if housingwire_queue is None:
            housingwire_queue = Queue('housingwire', connection=conn)
        return housingwire_queue
    elif queue_name == 'reggora':
        if reggora_queue is None:
            reggora_queue = Queue('reggora', connection=conn)
        return reggora_queue
    else:
        if default_queue is None:
            default_queue = Queue('default', connection=conn)
        return default_queue


def initialize_queues():
    """Initialize all queues"""
    global QUEUE_MAP, fannie_mae_queue, housingwire_queue, reggora_queue, default_queue
    
    try:
        conn = get_redis_connection()
        
        # Create queue instances and update global variables
        fannie_mae_queue = Queue('fannie_mae', connection=conn)
        housingwire_queue = Queue('housingwire', connection=conn)
        reggora_queue = Queue('reggora', connection=conn)
        default_queue = Queue('default', connection=conn)
        
        # Update QUEUE_MAP in-place to maintain references from other modules
        QUEUE_MAP.clear()
        QUEUE_MAP.update({
            'fannie_mae': fannie_mae_queue,
            'housingwire': housingwire_queue,
            'reggora': reggora_queue,
            'default': default_queue,
        })
        
        logger.info(f"RQ queues initialized: {list(QUEUE_MAP.keys())}")
        return QUEUE_MAP
    except Exception as e:
        logger.error(f"Failed to initialize RQ queues: {e}", exc_info=True)
        # Clear map to avoid KeyError issues
        QUEUE_MAP.clear()
        raise


def get_queue_map() -> Dict[str, Optional[Queue]]:
    """Get the queue map, initializing if necessary"""
    if not QUEUE_MAP:
        initialize_queues()
    return QUEUE_MAP


# Initialize queues on import
try:
    initialize_queues()
except Exception as e:
    logger.warning(f"Failed to initialize RQ queues: {e}. RQ functionality will not be available.")

