"""
Quick script to test Redis connection from Windows to WSL
"""

import sys
import redis
from app.core.config import settings
from app.core.logging_config import get_logger

logger = get_logger(__name__)


def test_redis_connection():
    """Test Redis connection"""
    print("=" * 60)
    print("Testing Redis Connection")
    print("=" * 60)
    print(f"REDIS_URL: {settings.REDIS_URL}")
    print(f"REDIS_HOST: {settings.REDIS_HOST}")
    print(f"REDIS_PORT: {settings.REDIS_PORT}")
    print(f"REDIS_DB: {settings.REDIS_DB}")
    print("=" * 60)
    
    try:
        # Try connecting with URL first
        if settings.REDIS_URL:
            print(f"\nAttempting connection using REDIS_URL...")
            r = redis.from_url(settings.REDIS_URL, decode_responses=False)
        else:
            print(f"\nAttempting connection using individual settings...")
            r = redis.Redis(
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                db=settings.REDIS_DB,
                password=settings.REDIS_PASSWORD,
                decode_responses=False
            )
        
        # Test connection
        response = r.ping()
        print(f"✅ Redis connection successful! Response: {response}")
        
        # Test basic operations
        r.set("test_key", "test_value")
        value = r.get("test_key")
        print(f"✅ Set/Get test successful: {value}")
        r.delete("test_key")
        
        # Get Redis info
        info = r.info()
        print(f"\n✅ Redis Server Info:")
        print(f"   Version: {info.get('redis_version', 'unknown')}")
        print(f"   Connected clients: {info.get('connected_clients', 'unknown')}")
        print(f"   Used memory: {info.get('used_memory_human', 'unknown')}")
        
        return True
        
    except redis.ConnectionError as e:
        print(f"\n❌ Connection Error: {e}")
        print("\nTroubleshooting tips:")
        print("1. Make sure Redis is running in WSL: wsl sudo systemctl status redis-server")
        print("2. Check WSL IP hasn't changed: wsl hostname -I")
        print("3. Verify Redis is bound to 0.0.0.0 (not just 127.0.0.1)")
        print("4. Check Windows Firewall allows port 6379")
        return False
        
    except redis.AuthenticationError as e:
        print(f"\n❌ Authentication Error: {e}")
        print("\nTroubleshooting tips:")
        print("1. Check if Redis password is set in redis.conf")
        print("2. Verify REDIS_PASSWORD in .env matches Redis password")
        print("3. Or include password in REDIS_URL: redis://:password@host:port/db")
        return False
        
    except Exception as e:
        print(f"\n❌ Unexpected Error: {e}")
        print(f"   Error type: {type(e).__name__}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = test_redis_connection()
    sys.exit(0 if success else 1)

