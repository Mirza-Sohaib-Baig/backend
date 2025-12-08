"""
Script to migrate existing .env file to the new format based on env.example
This script preserves existing values and adds new required settings with defaults.
"""

import os
import re
from pathlib import Path

def read_env_file(filepath: str) -> dict:
    """Read .env file and return as dictionary"""
    env_vars = {}
    if os.path.exists(filepath):
        with open(filepath, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                # Skip comments and empty lines
                if not line or line.startswith('#'):
                    continue
                # Parse KEY=VALUE
                if '=' in line:
                    key, value = line.split('=', 1)
                    env_vars[key.strip()] = value.strip()
    return env_vars

def read_example_file(filepath: str) -> str:
    """Read env.example file"""
    with open(filepath, 'r', encoding='utf-8') as f:
        return f.read()

def migrate_env():
    """Migrate .env file to new format"""
    project_root = Path(__file__).parent.parent
    env_path = project_root / '.env'
    example_path = project_root / 'env.example'
    
    # Read existing .env values
    existing_vars = read_env_file(str(env_path))
    
    # Read example template
    example_content = read_example_file(str(example_path))
    
    # Create new .env content by replacing values in example
    new_content = example_content
    
    # Replace values for existing variables
    for key, value in existing_vars.items():
        # Find the line with this key and replace the value
        pattern = rf'^{re.escape(key)}=.*$'
        replacement = f'{key}={value}'
        new_content = re.sub(pattern, replacement, new_content, flags=re.MULTILINE)
    
    # Write backup of old .env
    if env_path.exists():
        backup_path = project_root / '.env.backup'
        with open(env_path, 'r', encoding='utf-8') as f:
            with open(backup_path, 'w', encoding='utf-8') as backup:
                backup.write(f.read())
        print(f"✅ Created backup: {backup_path}")
    
    # Write new .env
    with open(env_path, 'w', encoding='utf-8') as f:
        f.write(new_content)
    
    print(f"✅ Migrated .env file successfully!")
    print(f"\n📝 Please review and update the following required settings:")
    print(f"   - DATABASE_URL: {existing_vars.get('DATABASE_URL', 'NOT SET')}")
    print(f"   - SECRET_KEY: {'SET' if existing_vars.get('SECRET_KEY') and existing_vars.get('SECRET_KEY') != 'your-secret-key-here-change-in-production' else 'NEEDS UPDATE'}")
    print(f"   - REDIS_URL: {existing_vars.get('REDIS_URL', 'NOT SET (using default)')}")
    print(f"\n💡 A backup of your old .env has been saved as .env.backup")

if __name__ == '__main__':
    migrate_env()













