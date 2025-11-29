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
from app.rq_config import get_redis_connection, QUEUE_MAP, initialize_queues
from app.core.logging_config import get_logger

logger = get_logger(__name__)


def start_worker(queue_names=None):
    """Start an RQ worker"""
    try:
        # Initialize queues
        queues = initialize_queues()
        
        # Determine which queues to listen to
        if queue_names:
            # Listen to specific queues
            worker_queues = [queues[name] for name in queue_names if name in queues]
            if not worker_queues:
                logger.error(f"No valid queues found: {queue_names}")
                logger.info(f"Available queues: {list(queues.keys())}")
                return
        else:
            # Listen to all queues
            worker_queues = list(queues.values())
        
        logger.info(f"Starting RQ worker for queues: {[q.name for q in worker_queues]}")
        
        # Create worker
        with Connection(get_redis_connection()):
            worker = Worker(worker_queues)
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

