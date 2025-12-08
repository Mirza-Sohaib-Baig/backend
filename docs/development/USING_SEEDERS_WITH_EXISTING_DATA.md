# Using Seeders with Existing Data

## Overview

The seeders are designed to be **safe to run** on databases with existing data. They follow an "upsert" pattern - they create missing items and update existing ones without deleting or overwriting data.

## UserSeeder Behavior with Existing Data

### What the UserSeeder Does

The `UserSeeder` is **idempotent** - you can run it multiple times safely. Here's how it handles existing data:

#### 1. Super Admin Role
- **If role exists**: Updates permissions to include all current permissions (adds any new permissions)
- **If role doesn't exist**: Creates it with all permissions
- **Never deletes**: Existing role is preserved

#### 2. Admin User (admin@example.com)
- **If user exists**:
  - Ensures `super_admin` role is assigned (adds if missing)
  - **Does NOT change password** or other user properties
  - Preserves existing user data
- **If user doesn't exist**: Creates new user with provided password
- **Never overwrites**: Existing user data is safe

#### 3. Normal User (user@example.com)
- **If user exists**:
  - Ensures `viewer` role is assigned (adds if missing)
  - **Does NOT change password** or other user properties
  - Preserves existing user data
- **If user doesn't exist**: Creates new user with default password (`user123456`)
- **Never overwrites**: Existing user data is safe

## Usage Scenarios

### Scenario 1: First Time Setup (Empty Database)

```bash
# Run all seeders
python scripts/seed_db.py --admin-password "secure_password"
```

This will create:
- All permissions
- All default roles (admin, user, viewer)
- Super admin role
- Admin user
- Normal user

### Scenario 2: Database Has Existing Data

#### Option A: Safe Update (Recommended)

```bash
# Preview what will happen (dry-run)
python scripts/seed_db.py --include UserSeeder --dry-run

# Run the seeder (safe - won't overwrite existing users)
python scripts/seed_db.py --include UserSeeder --admin-password "secure_password"
```

**What happens:**
- ✅ Creates `super_admin` role if missing
- ✅ Updates `super_admin` role permissions if it exists
- ✅ Creates admin user if missing
- ✅ Assigns `super_admin` role to existing admin user if missing
- ✅ Creates normal user if missing
- ✅ Assigns `viewer` role to existing normal user if missing
- ❌ **Won't change passwords** of existing users
- ❌ **Won't delete** any existing data

#### Option B: Force Update (Use with Caution)

```bash
# Force run even if users exist (still won't overwrite passwords)
python scripts/seed_db.py --include UserSeeder --force --admin-password "secure_password"
```

**Note:** `--force` only affects the `should_run()` check. It still won't overwrite existing user passwords or delete data.

### Scenario 3: Only Create Missing Items

If you only want to create what's missing:

```bash
# This will skip if everything already exists
python scripts/seed_db.py --include UserSeeder
```

The seeder will:
- Skip if all users and roles already exist
- Only create what's missing

### Scenario 4: Update Role Permissions Only

To update the `super_admin` role with latest permissions:

```bash
# This will update the role's permissions
python scripts/seed_db.py --include UserSeeder --force
```

Even if users exist, the role permissions will be updated.

## Examples

### Example 1: Add Super Admin Role to Existing Database

You have an existing database with users but no `super_admin` role:

```bash
# Preview first
python scripts/seed_db.py --include UserSeeder --dry-run

# Run it
python scripts/seed_db.py --include UserSeeder
```

Result:
- ✅ Creates `super_admin` role
- ✅ Assigns it to existing admin user (if admin@example.com exists)
- ✅ Creates admin user if missing
- ✅ Creates normal user if missing

### Example 2: Update Existing Admin User's Role

You have an admin user but it doesn't have the `super_admin` role:

```bash
python scripts/seed_db.py --include UserSeeder
```

Result:
- ✅ Finds existing admin user
- ✅ Adds `super_admin` role to it
- ✅ Doesn't change password or other properties

### Example 3: Create New Users with Custom Details

```bash
python scripts/seed_db.py --include UserSeeder \
  --admin-username myadmin \
  --admin-email myadmin@example.com \
  --admin-password "my_secure_password" \
  --normal-user-username myuser \
  --normal-user-email myuser@example.com \
  --normal-user-password "my_user_password"
```

**Note:** If users with these emails/usernames already exist, they won't be recreated, but roles will be assigned.

## Safety Features

### 1. Dry-Run Mode

Always preview changes first:

```bash
python scripts/seed_db.py --include UserSeeder --dry-run
```

This shows what **would** happen without making any changes.

### 2. Idempotent Operations

- Running the seeder multiple times produces the same result
- No data loss or corruption
- Safe to run in production

### 3. Selective Execution

Run only what you need:

```bash
# Only create users
python scripts/seed_db.py --include UserSeeder

# Skip user creation
python scripts/seed_db.py --exclude UserSeeder
```

### 4. Password Protection

- **Existing users**: Passwords are never changed
- **New users**: Only created if password provided (admin) or default used (normal user)

## Troubleshooting

### Issue: "No permissions found"

**Solution:** Run PermissionSeeder first:

```bash
python scripts/seed_db.py --include PermissionSeeder RoleSeeder UserSeeder
```

### Issue: "Admin role not found"

**Solution:** Run RoleSeeder first:

```bash
python scripts/seed_db.py --include RoleSeeder UserSeeder
```

### Issue: User exists but role not assigned

**Solution:** Run the seeder - it will assign the role:

```bash
python scripts/seed_db.py --include UserSeeder
```

### Issue: Want to reset a user's password

**Solution:** The seeder won't change existing passwords. You need to:
1. Use the API to update the password, or
2. Manually update in the database, or
3. Delete and recreate the user (not recommended)

## Best Practices

1. **Always use dry-run first** to preview changes
2. **Run seeders in order** if running manually:
   ```bash
   python scripts/seed_db.py --include PermissionSeeder RoleSeeder UserSeeder
   ```
3. **Use specific seeders** rather than running all:
   ```bash
   python scripts/seed_db.py --include UserSeeder
   ```
4. **Check logs** to see what was created/updated
5. **Backup database** before running in production (good practice)

## Migration from Old System

If you're migrating from the old `SuperAdminSeeder`:

1. The old seeder created users with `admin` role
2. The new `UserSeeder` creates `super_admin` role
3. Running the new seeder will:
   - Create `super_admin` role
   - Assign it to existing admin users
   - Keep existing `admin` role assignments

Both roles can coexist - users can have multiple roles.
