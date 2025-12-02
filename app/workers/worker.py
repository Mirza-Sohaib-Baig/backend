"""
RQ worker script for running scraping jobs
Run this script to start an RQ worker that processes jobs from the queue

Usage:
    python -m app.workers.worker [queue_name]
    
Examples:
    # Start worker for all queues
    python -m app.workers.worker
    
    # Start worker for specific queue
    python -m app.workers.worker fannie_mae
    python -m app.workers.worker housingwire
    python -m app.workers.worker reggora
"""

import sys
import os
from rq import Worker, Queue, Connection
from rq.worker import SimpleWorker
from app.rq_config import get_redis_connection, get_queue_map
from app.core.logging_config import setup_logging, get_logger
from app.core.config import settings

# Setup logging before creating logger
setup_logging(log_level="DEBUG" if settings.DEBUG else "INFO")
logger = get_logger(__name__)

# Use SimpleWorker on Windows (threading-based) instead of default Worker (fork-based)
# SimpleWorker works on all platforms but is required on Windows
if sys.platform == 'win32':
    WorkerClass = SimpleWorker
else:
    WorkerClass = Worker


def start_worker(queue_names=None):
    """Start an RQ worker"""
    try:
        # Get queues (will initialize if needed)
        queues = get_queue_map()
        
        # Determine which queues to listen to
        if queue_names:
            # Listen to specific queues
            worker_queues = [queues[name] for name in queue_names if name in queues and queues[name] is not None]
            if not worker_queues:
                logger.error(f"No valid queues found: {queue_names}")
                logger.info(f"Available queues: {list(queues.keys())}")
                return
        else:
            # Listen to all queues
            worker_queues = [q for q in queues.values() if q is not None]
        
        logger.info(f"Starting RQ worker for queues: {[q.name for q in worker_queues]}")
        
        # Create worker with proper configuration
        # On Windows, use SimpleWorker (threading-based) instead of Worker (fork-based)
        with Connection(get_redis_connection()):
            # SimpleWorker has different constructor signature than Worker
            # For SimpleWorker, we can only pass queues
            if WorkerClass == SimpleWorker:
                worker = WorkerClass(worker_queues)
                # On Windows, disable job timeout (SIGALRM not available)
                # Set job_timeout to None to disable timeout mechanism
                worker.job_timeout = None
            else:
                # Regular Worker supports more options
                worker = WorkerClass(
                    worker_queues,
                    job_timeout='30m',  # 30 minutes timeout per job
                    default_result_ttl=settings.RQ_RESULT_TTL,  # Keep results for configured duration
                )
            logger.info(f"Using {WorkerClass.__name__} (platform: {sys.platform})")
            
            # On Windows, patch the death_penalty_class to avoid SIGALRM
            if sys.platform == 'win32':
                from contextlib import nullcontext
                # Replace death_penalty_class with a no-op context manager
                # This prevents RQ from trying to use SIGALRM
                original_death_penalty = worker.death_penalty_class
                worker.death_penalty_class = lambda *args, **kwargs: nullcontext()
                logger.info("Disabled job timeout mechanism (SIGALRM not available on Windows)")
            
            worker.work()
    except KeyboardInterrupt:
        logger.info("Worker stopped by user")
    except Exception as e:
        logger.error(f"Error starting worker: {e}")
        raise


if __name__ == "__main__":
    # Get queue names from command line arguments
    queue_names = sys.argv[1:] if len(sys.argv) > 1 else None
    
    if queue_names:
        logger.info(f"Starting worker for queues: {queue_names}")
    else:
        logger.info("Starting worker for all queues")
    
    start_worker(queue_names)

