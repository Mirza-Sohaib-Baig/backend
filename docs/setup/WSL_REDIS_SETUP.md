# Connecting to Redis in WSL from Windows

This guide explains how to connect your Windows application to Redis running in WSL (Windows Subsystem for Linux).

## Step 1: Get WSL IP Address

### Method 1: From Windows PowerShell/CMD

```powershell
# Get WSL IP address
wsl hostname -I
```

Or:

```powershell
# Get WSL IP address (alternative)
wsl ip addr show eth0 | grep "inet\b" | awk '{print $2}' | cut -d/ -f1
```

### Method 2: From WSL Terminal

```bash
# Inside WSL
hostname -I
# or
ip addr show eth0 | grep "inet\b" | awk '{print $2}' | cut -d/ -f1
```

**Note**: WSL IP addresses can change on reboot. For a more stable solution, see Step 4.

## Step 2: Configure Redis in WSL

Redis needs to be configured to accept connections from outside localhost.

### Edit Redis Configuration

```bash
# Inside WSL
sudo nano /etc/redis/redis.conf
```

Or if using a different Redis installation:

```bash
# Find Redis config file
sudo find / -name redis.conf 2>/dev/null
```

### Update Configuration

Find and modify these lines:

```conf
# Bind to all interfaces (0.0.0.0) instead of just localhost
bind 0.0.0.0

# If protected mode is enabled, you may need to disable it or set a password
protected-mode no

# Optional: Set a password for security
# requirepass your_redis_password
```

**Important**: If you set a password, you'll need to include it in your connection string.

### Restart Redis

```bash
# Inside WSL
sudo systemctl restart redis-server

# Or if using service command
sudo service redis-server restart

# Verify Redis is running
sudo systemctl status redis-server
```

## Step 3: Configure Windows Firewall (if needed)

If you can't connect, you may need to allow the connection through Windows Firewall:

```powershell
# Run as Administrator in PowerShell
New-NetFirewallRule -DisplayName "WSL Redis" -Direction Inbound -LocalPort 6379 -Protocol TCP -Action Allow
```

## Step 4: Configure Your Application

### Option A: Use WSL IP Address (Dynamic)

Get the current WSL IP and add to your `.env` file:

```env
# Replace <WSL_IP> with the IP from Step 1
REDIS_URL=redis://<WSL_IP>:6379/0

# Or use individual settings
REDIS_HOST=<WSL_IP>
REDIS_PORT=6379
REDIS_DB=0
```

**Example**:
```env
REDIS_URL=redis://172.20.10.2:6379/0
```

### Option B: Use WSL Hostname (Recommended)

WSL2 provides a hostname that Windows can resolve. Use:

```env
# WSL hostname (usually your WSL distribution name)
REDIS_URL=redis://<WSL_HOSTNAME>.local:6379/0

# Example if your WSL distro is "Ubuntu"
REDIS_URL=redis://Ubuntu.local:6379/0
```

To find your WSL hostname:
```bash
# Inside WSL
hostname
```

### Option C: Use localhost with Port Forwarding (WSL2)

WSL2 has built-in port forwarding. You can use `localhost`:

```env
REDIS_URL=redis://localhost:6379/0
```

However, you may need to set up port forwarding manually:

```powershell
# Run as Administrator in PowerShell
# Forward port 6379 from WSL to Windows
netsh interface portproxy add v4tov4 listenport=6379 listenaddress=0.0.0.0 connectport=6379 connectaddress=<WSL_IP>
```

**Note**: This needs to be re-run if WSL IP changes.

### Option D: Use WSL IP with Static Configuration

For a more permanent solution, you can configure WSL to use a static IP. However, this is more complex and not recommended for most users.

## Step 5: Test Connection

### From Windows (PowerShell)

```powershell
# Test Redis connection
wsl redis-cli -h <WSL_IP> ping
# Should return: PONG
```

### From Your Application

Use the provided test script:

```bash
# Run the Redis connection test utility
python -m tests.utils.test_redis_connection
```

Or from the project root:
```bash
python tests/utils/test_redis_connection.py
```

## Troubleshooting

### Connection Refused

1. **Check Redis is running in WSL**:
   ```bash
   wsl sudo systemctl status redis-server
   ```

2. **Check Redis is listening on all interfaces**:
   ```bash
   wsl sudo netstat -tlnp | grep 6379
   # Should show: 0.0.0.0:6379 (not just 127.0.0.1:6379)
   ```

3. **Check Windows Firewall**:
   - Ensure port 6379 is allowed
   - Try temporarily disabling firewall to test

4. **Verify WSL IP hasn't changed**:
   ```powershell
   wsl hostname -I
   ```

### Connection Timeout

1. **Check if WSL IP changed** (WSL IPs can change on reboot)
2. **Try using WSL hostname instead** (Option B above)
3. **Check network connectivity**:
   ```powershell
   ping <WSL_IP>
   ```

### Authentication Error

If you set a password in Redis config:

```env
REDIS_URL=redis://:<password>@<WSL_IP>:6379/0
```

Or:

```env
REDIS_HOST=<WSL_IP>
REDIS_PORT=6379
REDIS_PASSWORD=your_redis_password
```

## Recommended Setup

For development, I recommend:

1. **Use WSL hostname** (Option B) - more stable than IP
2. **Bind Redis to 0.0.0.0** - allows external connections
3. **Set a password** - for security
4. **Use environment variables** - easy to change

Example `.env`:

```env
# Redis connection (WSL)
REDIS_URL=redis://:your_password@Ubuntu.local:6379/0

# Or without password
REDIS_URL=redis://Ubuntu.local:6379/0
```

## Production Considerations

For production:
- Use a dedicated Redis server (not WSL)
- Use proper authentication
- Use SSL/TLS if possible
- Configure proper firewall rules
- Use connection pooling
- Monitor Redis performance

## Quick Start Script

Save this as `setup_wsl_redis.sh` and run in WSL:

```bash
#!/bin/bash
# Setup Redis for WSL to Windows connection

# Get WSL IP
WSL_IP=$(hostname -I | awk '{print $1}')
echo "WSL IP: $WSL_IP"

# Backup original config
sudo cp /etc/redis/redis.conf /etc/redis/redis.conf.backup

# Update bind address
sudo sed -i 's/^bind 127.0.0.1/bind 0.0.0.0/' /etc/redis/redis.conf

# Disable protected mode (or set password)
sudo sed -i 's/^protected-mode yes/protected-mode no/' /etc/redis/redis.conf

# Restart Redis
sudo systemctl restart redis-server

echo "✅ Redis configured!"
echo "Add to your .env file:"
echo "REDIS_URL=redis://$WSL_IP:6379/0"
```

Make it executable and run:
```bash
chmod +x setup_wsl_redis.sh
./setup_wsl_redis.sh
```

