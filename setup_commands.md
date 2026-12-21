1. Open ubunutu terminal and run
sudo service redis-server start

2. Test
redis-cli ping

---
To connect to postgres through powershell terminal

'''
& "C:\Program Files\PostgreSQL\19\bin\psql.exe" -U postgres -h localhost -p 5432 -d postgres
'''
---
To check Redis
Open ubunut and run command:
sudo service redis-server status

ss -tulpn | grep 6379
---

ALEMBIC COMMANDS

alembic revision --autogenerate -m "create initial schema"
 alembic upgrade head
 alembic current

 ---
Generate a random secret locally using Powershell for JWT

python -c "import secrets; print(secrets.token_urlsafe(48))"
 ---
----------------------------------------------------------------
----------------------------------------------------------------
Create zip file of project

$src = "D:\Knoxy"
$stage = "$env:TEMP\Knoxy_clean_stage"
$zipPath = "D:\Knoxy_clean.zip"

if (Test-Path $stage) { Remove-Item -Recurse -Force $stage }
if (Test-Path $zipPath) { Remove-Item -Force $zipPath }

$excludeDirs = @(
    ".venv", ".venv313", ".git", "__pycache__", "storage",
    "node_modules", ".next", "dist", "build", "out",
    ".cache", ".parcel-cache", ".turbo", ".vite", "coverage"
)

$excludeFiles = @(
    "docs", ".env", ".env.*", "*.md",
    "*.log", "*.tsbuildinfo", ".DS_Store", "Thumbs.db"
)

robocopy $src $stage /E /XD $excludeDirs /XF $excludeFiles /NFL /NDL /NJH /NJS /NP | Out-Null

Compress-Archive -Path "$stage\*" -DestinationPath $zipPath -Force
Remove-Item -Recurse -Force $stage

----------------------------------------------------------------
----------------------------------------------------------------
### Test the refresh workflow

## Test A — Login
Call POST /api/v1/auth/login:
{
  "email": "testuser@example.com",
  "password": "MySecurePassword123"
}


Save the returned refresh token locally as R1.
Expected: 200 OK. 
---
##  Test B — Refresh

Call POST /api/v1/auth/refresh:
{
  "refresh_token": "R1"
}

Replace R1 with the actual token.
Expected: 200 OK, containing a new access token and refresh token.

Save the new refresh token as R2.

Expected behavior
 R1 is now marked used; R2 is active.
---
##  Test C — Refresh again
Send R2 to /api/v1/auth/refresh.

Expected: 200 OK.

Save the returned refresh token as R3.
---
##  Test D — Reuse the old token
Now send R1 again.

Expected: 401 Unauthorized.

This is the important security test. Reusing R1 should revoke the entire family, including R3.
---
## Test E — Verify family revocation
Try refreshing with R3.

Expected: 401 Unauthorized.

The token family has been revoked because an already-used token was presented again.
---
## Test F — Test logout
Log in again to create a fresh session. Save its refresh token.

Call POST /api/v1/auth/logout:
{
  "refresh_token": "YOUR_NEW_REFRESH_TOKEN"
}

Expected:
{
  "message": "Logged out successfully."
}

Try refreshing with that token afterward.

Expected: 401 Unauthorized.

### Inspect Redis directly
You can use redis-cli in your WSL Ubuntu terminal.

List the session keys:
```
redis-cli KEYS "session:*"
```

Inspect an individual session:
```
redis-cli HGETALL "session:YOUR_JTI"
```

An active session should look conceptually like:
user_id
<user-uuid>
family_id
<family-uuid>
status
active


After rotation, the old session should show:
status
used


After reuse detection or logout:
status
revoked


Avoid using FLUSHALL or FLUSHDB because those commands can delete unrelated Redis data.
----------------------------------------------------------------
----------------------------------------------------------------
How to run pytest

```
 python -m pytest tests/api/test_health.py -v
```