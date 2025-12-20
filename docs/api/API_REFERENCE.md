# API Reference

## Base URL

All API endpoints are prefixed with `/api/v1`.

## Authentication

Most endpoints require authentication via JWT Bearer tokens. Include the token in the Authorization header:

```
Authorization: Bearer <access_token>
```

## Response Format

### Success Response

Most endpoints return JSON with the requested data:

```json
{
  "id": 1,
  "name": "Example",
  ...
}
```

### Error Response

Errors are returned with appropriate HTTP status codes:

```json
{
  "detail": "Error message description"
}
```

### Paginated Response

List endpoints return paginated results:

```json
{
  "items": [...],
  "total": 100,
  "page": 1,
  "size": 10,
  "pages": 10
}
```

## Authentication Endpoints

### Register User

Create a new user account.

**Endpoint:** `POST /api/v1/auth/register`

**Authentication:** Not required

**Request Body:**
```json
{
  "email": "user@example.com",
  "username": "username",
  "password": "securepassword123",
  "full_name": "Full Name" // optional
}
```

**Response:** `201 Created`
```json
{
  "id": 1,
  "email": "user@example.com",
  "username": "username",
  "full_name": "Full Name",
  "is_active": true,
  "is_superuser": false,
  "created_at": "2024-01-01T00:00:00Z"
}
```

### Login

Authenticate and receive access/refresh tokens.

**Endpoint:** `POST /api/v1/auth/login`

**Authentication:** Not required

**Request Body:**
```json
{
  "username": "username",
  "password": "securepassword123"
}
```

**Response:** `200 OK`
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

### Refresh Token

Get a new access token using a refresh token.

**Endpoint:** `POST /api/v1/auth/refresh`

**Authentication:** Not required

**Request Body:**
```json
{
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```

**Response:** `200 OK`
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

### Logout

Logout (client should discard tokens).

**Endpoint:** `POST /api/v1/auth/logout`

**Authentication:** Required

**Response:** `200 OK`
```json
{
  "message": "Successfully logged out"
}
```

### Get Current User

Get information about the currently authenticated user with permissions (for frontend UI).

**Endpoint:** `GET /api/v1/auth/me`

**Authentication:** Required

**Response:** `200 OK`
```json
{
  "id": 1,
  "email": "user@example.com",
  "username": "username",
  "full_name": "Full Name",
  "is_active": true,
  "role": "user",
  "roles": [
    {
      "id": 2,
      "name": "user",
      "description": "Default user role"
    }
  ],
  "permissions": [
    "auth:login",
    "auth:logout",
    "job:create",
    "job:read",
    "job:update",
    "data:read",
    "data:list"
  ],
  "created_at": "2024-01-01T00:00:00Z"
}
```

## Scraper Endpoints

### Run Scraper Now

Run a scraper immediately by enqueuing to RQ.

**Endpoint:** `POST /api/v1/scrape/run-now`

**Authentication:** Required

**Request Body:**
```json
{
  "name": "Reggora Scrape",
  "description": "Scrape Reggora resources", // optional
  "scraper_type": "reggora", // "reggora", "fannie_mae", or "housingwire"
  "config": { // optional
    "delay": 1.0,
    "timeout": 30,
    "batch_size": 50
  }
}
```

**Response:** `200 OK`
```json
{
  "job_id": 1,
  "rq_job_id": "abc123",
  "status": "queued",
  "message": "Job enqueued to reggora queue"
}
```

### Schedule Scraper

Schedule a scraper job for recurring execution.

**Endpoint:** `POST /api/v1/scrape/schedule`

**Authentication:** Required

**Request Body:**
```json
{
  "name": "Daily HousingWire Scrape",
  "description": "Scrape HousingWire daily", // optional
  "scraper_type": "housingwire",
  "schedule_type": "daily", // "manual", "interval", "hourly", "daily", "weekly"
  "schedule_config": { // required for non-manual schedules
    "hour": 2,
    "minute": 0
  },
  "config": { // optional
    "delay": 1.0,
    "batch_size": 50
  }
}
```

**Schedule Config Examples:**

- **Interval**: `{"minutes": 60}` - Run every 60 minutes
- **Hourly**: `{}` - Run every hour
- **Daily**: `{"hour": 2, "minute": 0}` - Run daily at 2:00 AM
- **Weekly**: `{"day_of_week": 0, "hour": 2, "minute": 0}` - Run weekly on Sunday at 2:00 AM

**Response:** `201 Created`
```json
{
  "id": 1,
  "name": "Daily HousingWire Scrape",
  "scraper_type": "housingwire",
  "status": "pending",
  "schedule_type": "daily",
  "schedule_config": {"hour": 2, "minute": 0},
  "user_id": 1,
  "created_at": "2024-01-01T00:00:00Z",
  "next_run_at": "2024-01-02T02:00:00Z"
}
```

### List Jobs

Get all scraping jobs for the current user.

**Endpoint:** `GET /api/v1/scrape/jobs`

**Authentication:** Required

**Query Parameters:**
- `page` (int, default: 1): Page number
- `size` (int, default: 10, max: 100): Items per page

**Response:** `200 OK`
```json
{
  "items": [
    {
      "id": 1,
      "name": "Daily HousingWire Scrape",
      "scraper_type": "housingwire",
      "status": "completed",
      "schedule_type": "daily",
      "created_at": "2024-01-01T00:00:00Z",
      "last_run_at": "2024-01-02T02:00:00Z",
      "next_run_at": "2024-01-03T02:00:00Z"
    }
  ],
  "total": 1,
  "page": 1,
  "size": 10,
  "pages": 1
}
```

### Get Job

Get details of a specific scraping job.

**Endpoint:** `GET /api/v1/scrape/jobs/{job_id}`

**Authentication:** Required

**Response:** `200 OK`
```json
{
  "id": 1,
  "name": "Daily HousingWire Scrape",
  "description": "Scrape HousingWire daily",
  "scraper_type": "housingwire",
  "status": "completed",
  "schedule_type": "daily",
  "schedule_config": {"hour": 2, "minute": 0},
  "config": {"delay": 1.0},
  "user_id": 1,
  "created_at": "2024-01-01T00:00:00Z",
  "updated_at": "2024-01-02T02:00:00Z",
  "last_run_at": "2024-01-02T02:00:00Z",
  "next_run_at": "2024-01-03T02:00:00Z",
  "is_active": true
}
```

### Pause Job

Pause a running scraping job.

**Endpoint:** `PATCH /api/v1/scrape/jobs/{job_id}/pause`

**Authentication:** Required

**Response:** `200 OK`
```json
{
  "id": 1,
  "status": "paused",
  ...
}
```

### Resume Job

Resume a paused scraping job.

**Endpoint:** `PATCH /api/v1/scrape/jobs/{job_id}/resume`

**Authentication:** Required

**Response:** `200 OK`
```json
{
  "id": 1,
  "status": "pending",
  ...
}
```

### Delete Job

Delete a scraping job.

**Endpoint:** `DELETE /api/v1/scrape/jobs/{job_id}`

**Authentication:** Required

**Response:** `204 No Content`

### Get Logs

Get scraping task run logs.

**Endpoint:** `GET /api/v1/scrape/logs`

**Authentication:** Required

**Query Parameters:**
- `job_id` (int, optional): Filter by job ID
- `page` (int, default: 1): Page number
- `size` (int, default: 10, max: 100): Items per page

**Response:** `200 OK`
```json
{
  "items": [
    {
      "id": 1,
      "job_id": 1,
      "status": "completed",
      "started_at": "2024-01-02T02:00:00Z",
      "completed_at": "2024-01-02T02:30:00Z",
      "items_scraped": 100,
      "items_failed": 5,
      "logs": [...]
    }
  ],
  "total": 1,
  "page": 1,
  "size": 10,
  "pages": 1
}
```

## HousingWire Endpoints

### List HousingWire Articles

Get HousingWire articles with search, pagination, and filtering.

**Endpoint:** `GET /api/v1/housingwire`

**Authentication:** Required

**Query Parameters:**
- `search` (string, optional): Search in title, content, author, and summary
- `primary_category` (string, optional): Filter by primary category
- `secondary_category` (string, optional): Filter by secondary category (checks if category exists in secondary_categories JSON array)
- `author` (string, optional): Filter by author name (partial match)
- `published_from` (string, optional): Filter articles published from this date (YYYY-MM-DD)
- `published_to` (string, optional): Filter articles published to this date (YYYY-MM-DD)
- `page` (int, default: 1): Page number
- `size` (int, default: 10, max: 100): Items per page

**Response:** `200 OK`
```json
{
  "items": [
    {
      "id": 1,
      "url": "https://example.com/article",
      "title": "Article Title",
      "author": "Author Name",
      "published_date": "2024-01-01",
      "category": "News",
      "content": "Article content...",
      "summary": "Article summary...",
      "primary_category": "News",
      "secondary_categories": ["Technology", "Business"],
      "author_link": "https://example.com/author",
      "author_bio": "Author biography...",
      "author_image_url": "https://example.com/author.jpg",
      "article_metadata": {...},
      "tags": ["tag1", "tag2"],
      "scraped_at": "2024-01-02T02:00:00Z",
      "updated_at": "2024-01-02T02:00:00Z",
      "is_active": true
    }
  ],
  "total": 100,
  "page": 1,
  "size": 10,
  "pages": 10
}
```

### Get HousingWire Article

Get a specific HousingWire article by ID.

**Endpoint:** `GET /api/v1/housingwire/{article_id}`

**Authentication:** Required

**Response:** `200 OK`
```json
{
  "id": 1,
  "url": "https://example.com/article",
  "title": "Article Title",
  "author": "Author Name",
  "published_date": "2024-01-01",
  "category": "News",
  "content": "Article content...",
  "summary": "Article summary...",
  "primary_category": "News",
  "secondary_categories": ["Technology", "Business"],
  "author_link": "https://example.com/author",
  "author_bio": "Author biography...",
  "author_image_url": "https://example.com/author.jpg",
  "article_metadata": {...},
  "tags": ["tag1", "tag2"],
  "scraped_at": "2024-01-02T02:00:00Z",
  "updated_at": "2024-01-02T02:00:00Z",
  "is_active": true
}
```

### Delete HousingWire Article

Delete a HousingWire article by ID. Requires `DATA_DELETE` permission.

**Endpoint:** `DELETE /api/v1/housingwire/{article_id}`

**Authentication:** Required (Permission: `data:delete`)

**Path Parameters:**
- `article_id` (int): The ID of the article to delete

**Response:** `204 No Content`

**Error Responses:**
- `404 Not Found`: Article not found
- `403 Forbidden`: User does not have `DATA_DELETE` permission

## Permissions & Roles Endpoints

### List Permissions

List all available permissions (admin only).

**Endpoint:** `GET /api/v1/permissions/permissions`

**Authentication:** Required (Permission: `permission:list`)

**Query Parameters:**
- `page` (int, default: 1): Page number
- `size` (int, default: 10, max: 100): Items per page

**Response:** `200 OK`
```json
{
  "items": [
    {
      "id": 1,
      "name": "job:create",
      "description": "Create scraping jobs",
      "resource": "job",
      "action": "create"
    }
  ],
  "total": 50
}
```

### Get Permission

Get a specific permission (admin only).

**Endpoint:** `GET /api/v1/permissions/permissions/{permission_id}`

**Authentication:** Required (Permission: `permission:view`)

**Response:** `200 OK`
```json
{
  "id": 1,
  "name": "job:create",
  "description": "Create scraping jobs",
  "resource": "job",
  "action": "create"
}
```

### Create Role

Create a new role (admin only).

**Endpoint:** `POST /api/v1/permissions/roles`

**Authentication:** Required (Permission: `role:create`)

**Request Body:**
```json
{
  "name": "editor",
  "description": "Editor role with content management permissions",
  "permission_ids": [1, 2, 3]
}
```

**Response:** `201 Created`
```json
{
  "id": 1,
  "name": "editor",
  "description": "Editor role with content management permissions",
  "is_system": false,
  "is_active": true,
  "permissions": [...]
}
```

### List Roles

List all roles (admin only).

**Endpoint:** `GET /api/v1/permissions/roles`

**Authentication:** Required (Permission: `role:list`)

**Query Parameters:**
- `page` (int, default: 1): Page number
- `size` (int, default: 10, max: 100): Items per page

**Response:** `200 OK`
```json
{
  "items": [
    {
      "id": 1,
      "name": "admin",
      "description": "Administrator role",
      "is_system": true,
      "is_active": true,
      "permissions": [...]
    }
  ],
  "total": 5
}
```

### Get Role

Get a specific role (admin only).

**Endpoint:** `GET /api/v1/permissions/roles/{role_id}`

**Authentication:** Required (Permission: `role:read`)

**Response:** `200 OK`
```json
{
  "id": 1,
  "name": "admin",
  "description": "Administrator role",
  "is_system": true,
  "is_active": true,
  "permissions": [...]
}
```

### Update Role

Update a role (admin only).

**Endpoint:** `PATCH /api/v1/permissions/roles/{role_id}`

**Authentication:** Required (Permission: `role:update`)

**Request Body:**
```json
{
  "description": "Updated description",
  "permission_ids": [1, 2, 3, 4]
}
```

**Response:** `200 OK`
```json
{
  "id": 1,
  "name": "editor",
  "description": "Updated description",
  "permissions": [...]
}
```

### Delete Role

Delete a role (admin only).

**Endpoint:** `DELETE /api/v1/permissions/roles/{role_id}`

**Authentication:** Required (Permission: `role:delete`)

**Response:** `204 No Content`

### Assign Roles to User

Assign roles to a user (admin only).

**Endpoint:** `POST /api/v1/permissions/users/{user_id}/roles`

**Authentication:** Required (Permission: `role:assign`)

**Request Body:**
```json
{
  "role_ids": [1, 2]
}
```

**Response:** `200 OK`
```json
{
  "user_id": 1,
  "roles": [
    {
      "id": 1,
      "name": "editor",
      ...
    }
  ]
}
```

### Get User Roles

Get roles for a user.

**Endpoint:** `GET /api/v1/permissions/users/{user_id}/roles`

**Authentication:** Required (Permission: `user:read`)

**Response:** `200 OK`
```json
{
  "user_id": 1,
  "roles": [
    {
      "id": 1,
      "name": "editor",
      ...
    }
  ]
}
```

## User Permission Management Endpoints

### Get My Permissions

Get current user's permissions (for frontend UI).

**Endpoint:** `GET /api/v1/permissions/me/permissions`

**Authentication:** Required

**Response:** `200 OK`
```json
[
  "auth:login",
  "auth:logout",
  "job:create",
  "job:read",
  "job:update",
  "data:read",
  "data:list"
]
```

### Get User Permissions

Get all permissions for a user including roles, grants, denials, and effective permissions.

**Endpoint:** `GET /api/v1/permissions/users/{user_id}/permissions`

**Authentication:** Required (Permission: `user:read`)

**Path Parameters:**
- `user_id` (int): User ID

**Response:** `200 OK`
```json
{
  "user_id": 1,
  "roles": [
    {
      "id": 2,
      "name": "user",
      "description": "Default user role",
      "permissions": [...]
    }
  ],
  "granted_permissions": [
    {
      "id": 15,
      "name": "job:run",
      "description": "Run job",
      "resource": "job",
      "action": "run"
    }
  ],
  "denied_permissions": [
    {
      "id": 37,
      "name": "job:delete",
      "description": "Delete job",
      "resource": "job",
      "action": "delete"
    }
  ],
  "effective_permissions": [
    "auth:login",
    "job:create",
    "job:read",
    "job:run",
    "data:read"
  ]
}
```

### Grant Permission to User

Grant a specific permission to a user (beyond their roles).

**Endpoint:** `POST /api/v1/permissions/users/{user_id}/permissions/{permission_id}/grant`

**Authentication:** Required (Permission: `user:manage_roles`)

**Path Parameters:**
- `user_id` (int): User ID
- `permission_id` (int): Permission ID to grant

**Response:** `200 OK`
```json
{
  "user_id": 1,
  "permission_id": 15,
  "permission_name": "job:run",
  "message": "Permission granted successfully"
}
```

### Deny Permission from User

Deny a specific permission from a user (even if they have it via role).

**Endpoint:** `POST /api/v1/permissions/users/{user_id}/permissions/{permission_id}/deny`

**Authentication:** Required (Permission: `user:manage_roles`)

**Path Parameters:**
- `user_id` (int): User ID
- `permission_id` (int): Permission ID to deny

**Request Body (optional):**
```json
{
  "reason": "Temporary restriction due to policy violation"
}
```

**Response:** `200 OK`
```json
{
  "user_id": 1,
  "permission_id": 37,
  "permission_name": "job:delete",
  "reason": "Temporary restriction due to policy violation",
  "message": "Permission denied successfully"
}
```

**Note:** Cannot deny permissions from superusers.

### Revoke Permission Grant

Remove a permission grant from a user.

**Endpoint:** `DELETE /api/v1/permissions/users/{user_id}/permissions/{permission_id}/grant`

**Authentication:** Required (Permission: `user:manage_roles`)

**Path Parameters:**
- `user_id` (int): User ID
- `permission_id` (int): Permission ID to revoke grant for

**Response:** `200 OK`
```json
{
  "user_id": 1,
  "permission_id": 15,
  "permission_name": "job:run",
  "message": "Permission grant revoked successfully"
}
```

### Revoke Permission Denial

Remove a permission denial from a user (restore permission if they have it via role).

**Endpoint:** `DELETE /api/v1/permissions/users/{user_id}/permissions/{permission_id}/deny`

**Authentication:** Required (Permission: `user:manage_roles`)

**Path Parameters:**
- `user_id` (int): User ID
- `permission_id` (int): Permission ID to revoke denial for

**Response:** `200 OK`
```json
{
  "user_id": 1,
  "permission_id": 37,
  "permission_name": "job:delete",
  "message": "Permission denial revoked successfully"
}
```

## Error Codes

| Status Code | Description |
|-------------|-------------|
| 200 | Success |
| 201 | Created |
| 204 | No Content |
| 400 | Bad Request |
| 401 | Unauthorized |
| 403 | Forbidden |
| 404 | Not Found |
| 500 | Internal Server Error |

## Rate Limiting

Currently, no rate limiting is implemented. Consider implementing rate limiting for production deployments.

## Interactive API Documentation

When the server is running, access interactive API documentation:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

These provide interactive documentation where you can test endpoints directly.
