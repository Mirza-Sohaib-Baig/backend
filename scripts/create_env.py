"""
Script to create a proper .env file from env.example
This will preserve any existing values from your current .env
"""

import os
import shutil
from pathlib import Path

def main():
    project_root = Path(__file__).parent.parent
    env_path = project_root / '.env'
    example_path = project_root / 'env.example'
    backup_path = project_root / '.env.backup'
    
    # Read existing .env if it exists
    existing_values = {}
    if env_path.exists():
        print("📖 Reading existing .env file...")
        with open(env_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    existing_values[key.strip()] = value.strip()
        
        # Create backup
        shutil.copy(env_path, backup_path)
        print(f"✅ Created backup: {backup_path}")
    
    # Read example file
    print("📖 Reading env.example...")
    with open(example_path, 'r', encoding='utf-8') as f:
        example_content = f.read()
    
    # Replace values in example with existing values
    import re
    for key, value in existing_values.items():
        # Find and replace the value in the example
        pattern = rf'^{re.escape(key)}=.*$'
        replacement = f'{key}={value}'
        example_content = re.sub(pattern, replacement, example_content, flags=re.MULTILINE)
    
    # Write new .env file
    print("✍️  Writing new .env file...")
    with open(env_path, 'w', encoding='utf-8') as f:
        f.write(example_content)
    
    print(f"\n✅ Successfully created/updated .env file!")
    print(f"\n📋 Summary:")
    print(f"   - Preserved {len(existing_values)} existing values")
    print(f"   - Added all new configuration options from env.example")
    
    if existing_values:
        print(f"\n⚠️  Please review and update these important settings:")
        if not existing_values.get('DATABASE_URL') or 'user:password' in existing_values.get('DATABASE_URL', ''):
            print(f"   - DATABASE_URL: Update with your PostgreSQL credentials")
        if not existing_values.get('SECRET_KEY') or 'your-secret-key' in existing_values.get('SECRET_KEY', ''):
            print(f"   - SECRET_KEY: Generate a secure key (python scripts/generate_secret_key.py)")
        if not existing_values.get('REDIS_URL'):
            print(f"   - REDIS_URL: Set if using RQ queue system (default: redis://localhost:6379/0)")
    else:
        print(f"\n⚠️  IMPORTANT: Update these required settings:")
        print(f"   - DATABASE_URL: Your PostgreSQL connection string")
        print(f"   - SECRET_KEY: Generate a secure key (python scripts/generate_secret_key.py)")
        print(f"   - REDIS_URL: Redis connection (if using RQ)")

if __name__ == '__main__':
    main()













