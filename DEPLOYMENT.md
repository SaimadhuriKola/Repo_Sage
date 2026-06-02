# RepoSage Production Deployment Guide

Complete configuration for deploying RepoSage to production on Fly.io (API) and Vercel (web).

## Files Overview

### 1. `fly.toml` - API Deployment Configuration
Fly.io configuration for the RepoSage API backend.

**Key Settings:**
- **App Name:** `reposage-api`
- **Region:** `iad` (US East)
- **VM:** `shared-cpu-1x` with 512MB RAM (free tier eligible)
- **Port:** 8000 (internal), 443 (external/HTTPS)
- **Health Check:** GET `/health` every 30s
- **Auto-scaling:** 1-3 machines
- **Deployment Strategy:** Canary (gradual rollout)

**Required Secrets:**
Set via `fly secrets set KEY=value`:
- `DATABASE_URL` - PostgreSQL connection string
- `GROQ_API_KEY` - Groq LLM API key
- `GEMINI_API_KEY` - Google Gemini API key
- `SUPABASE_URL` - Supabase project URL
- `SUPABASE_SERVICE_KEY` - Supabase service role key
- `LANGFUSE_PUBLIC_KEY` - Langfuse tracing public key (optional)
- `LANGFUSE_SECRET_KEY` - Langfuse tracing secret key (optional)
- `UPSTASH_REDIS_URL` - Upstash Redis REST endpoint
- `UPSTASH_REDIS_TOKEN` - Upstash Redis token

### 2. `vercel.json` - Web Deployment Configuration
Vercel configuration for the RepoSage web frontend.

**Key Settings:**
- **Framework:** Vite
- **Build Command:** `cd apps/web && pnpm build`
- **Output Directory:** `apps/web/dist`
- **Region:** `iad1` (US East)
- **API Proxy:** `/api/*` → `https://reposage-api.fly.dev/*`

**Required Environment Variables:**
Set in Vercel project settings:
- `VITE_SUPABASE_URL` - Supabase URL
- `VITE_SUPABASE_ANON_KEY` - Supabase anonymous key
- `VITE_API_URL` - RepoSage API URL (default: `https://reposage-api.fly.dev`)

**Security Headers:**
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `X-XSS-Protection: 1; mode=block`
- `Referrer-Policy: strict-origin-when-cross-origin`

**Asset Caching:**
- Static assets: 1 year cache (immutable)

### 3. `.github/workflows/deploy.yml` - CI/CD Pipeline
GitHub Actions workflow for automated deployment.

**Triggers:**
- Push to `main` branch
- Changes to: `apps/api/**`, `apps/web/**`, `packages/**`, `fly.toml`, `vercel.json`, `.github/workflows/deploy.yml`

**Jobs:**

#### `ci-check`
- Verifies CI pipeline passed before deployment

#### `deploy-api`
- Runs: `flyctl deploy --app reposage-api --remote-only`
- Uses: `FLY_API_TOKEN` secret
- Strategy: Canary deployment (gradual rollout)

#### `deploy-web` (Parallel)
- Runs: Vercel CLI deploy with `--prod`
- Uses: `VERCEL_TOKEN`, `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID` secrets
- Updates environment variables from secrets

#### `smoke-tests` (After both deployments)
- Tests API health check (`/health` → 200)
- Tests API root endpoint
- Tests web frontend accessibility
- Verifies CORS headers
- Tests rate limiting behavior

#### `notify-deployment`
- Posts deployment status summary
- Sends Slack notification on failure (optional)

#### `rollback-api` (On critical failure)
- Documents manual rollback process
- Uses: `FLY_API_TOKEN` secret

### 4. `apps/api/app/middleware/rate_limit.py` - Rate Limiting
Upstash Redis-based rate limiting middleware.

**Rate Limits:**
- POST `/repos` (ingestion): **10 req/min**
- GET `/conversations/*/stream` (chat): **60 req/min**
- Global: **200 req/min** per user

**Features:**
- Token bucket algorithm with minute-level granularity
- Returns 429 status code when exceeded
- Includes `Retry-After` header
- Adds `X-RateLimit-*` headers to responses
- Fails open (allows request) if Redis unavailable
- Uses Upstash REST API (no extra dependencies)

**Key Format:**
```
rate:{user_id}:{endpoint}:{time_bucket}
```

User ID extracted from (in order):
1. `X-User-ID` header
2. `request.state.user_id` (set by auth middleware)
3. SHA256 hash of client IP (fallback)

### 5. `apps/api/app/middleware/error_handler.py` - Error Handling
Global exception handling middleware with Sentry integration.

**Exception Types:**

```python
# Application errors (400 status)
IngestionError(message, details)
ValidationError(message, details)
NotFoundError(resource, identifier)

# Auth errors
UnauthorizedError(message)      # 401
ForbiddenError(message)          # 403

# Service errors
ExternalServiceError(service, message)  # 503
```

**Features:**
- Catches all unhandled exceptions
- Returns structured JSON error responses
- Never exposes stack traces in production
- Logs to console with contextual data
- Sends to Sentry (if configured)
- Adds `X-Request-ID` header to responses
- Includes request ID in error response

**Error Response Format:**
```json
{
  "error": {
    "code": "INTERNAL_ERROR",
    "message": "Something went wrong. Please try again later.",
    "request_id": "550e8400-e29b-41d4-a716-446655440000"
  }
}
```

## Deployment Steps

### Prerequisites
- Fly.io account with CLI installed
- Vercel account with CLI installed
- GitHub repository with secrets configured
- PostgreSQL database
- Supabase project
- Upstash Redis instance

### 1. Set Up Fly.io

```bash
# Install flyctl
curl -L https://fly.io/install.sh | sh

# Log in
flyctl auth login

# Create app (if not already done)
flyctl apps create reposage-api

# Set secrets
flyctl secrets set \
  DATABASE_URL="postgresql://..." \
  GROQ_API_KEY="gsk_..." \
  GEMINI_API_KEY="AIza..." \
  SUPABASE_URL="https://xyz.supabase.co" \
  SUPABASE_SERVICE_KEY="eyJh..." \
  UPSTASH_REDIS_URL="https://xyz.upstash.io" \
  UPSTASH_REDIS_TOKEN="..." \
  --app reposage-api

# Deploy (initial)
cd apps/api
flyctl deploy --app reposage-api
```

### 2. Set Up Vercel

```bash
# Install Vercel CLI
npm i -g vercel

# Log in
vercel login

# Link project (in apps/web directory)
cd apps/web
vercel link

# Set environment variables
vercel env add VITE_SUPABASE_URL
vercel env add VITE_SUPABASE_ANON_KEY
vercel env add VITE_API_URL
```

### 3. Configure GitHub Secrets

In your GitHub repository settings, add:

```
FLY_API_TOKEN=<from flyctl auth token>
VERCEL_TOKEN=<from vercel CLI>
VERCEL_ORG_ID=<from vercel>
VERCEL_PROJECT_ID=<from vercel>
SENTRY_DSN=<optional, for error tracking>
SLACK_WEBHOOK_URL=<optional, for notifications>
```

### 4. Set Up GitHub Actions

Push changes to trigger automatic deployment:

```bash
git push origin main
```

Actions will:
1. Build and test (via existing CI)
2. Deploy API to Fly.io
3. Deploy web to Vercel (in parallel)
4. Run smoke tests
5. Post results

## Monitoring & Logging

### Fly.io Logs
```bash
flyctl logs --app reposage-api
flyctl logs --app reposage-api --follow
```

### Vercel Logs
```bash
vercel logs
```

### Metrics
- Fly.io dashboard: https://fly.io/dashboard/apps/reposage-api
- Vercel dashboard: https://vercel.com/dashboard
- Sentry: https://sentry.io (if configured)

## Health Checks

### API Health
```bash
curl https://reposage-api.fly.dev/health
# Returns: {"status": "ok", "version": "0.1.0"}
```

### Web Frontend
```bash
curl https://reposage.vercel.app
# Returns: HTML page with status 200
```

## Scaling

### Vertical Scaling (Fly.io)
```bash
# Increase machine size
flyctl scale count 2 --app reposage-api  # 2 machines
flyctl scale memory 1024 --app reposage-api  # 1GB RAM
```

### Horizontal Scaling
Automatic via auto-scaling: 1-3 machines based on load.

Adjust in `fly.toml`:
```toml
[[vm]]
  cpu_kind = "shared"
  cpus = 2  # Increase from 1
  memory_mb = 1024  # Increase from 512
```

## Rollback

### Automatic Rollback (if smoke tests fail)
GitHub Actions will not complete deployment if health checks fail.

### Manual Rollback (Fly.io)
```bash
# List deployments
flyctl deployments list --app reposage-api

# Rollback to previous image
flyctl images list --app reposage-api
flyctl images ref set <previous-image-ref> --app reposage-api
```

### Manual Rollback (Vercel)
1. Go to Vercel dashboard
2. Select project
3. Click "Deployments" tab
4. Click "..." on previous deployment
5. Select "Promote to Production"

## Environment Configuration

### Production (.env.production)
```
ENVIRONMENT=production
DEBUG=false
SENTRY_DSN=https://...
UPSTASH_REDIS_URL=https://...
UPSTASH_REDIS_TOKEN=...
```

### Staging (.env.staging)
```
ENVIRONMENT=staging
DEBUG=false
```

### Development (.env.development)
```
ENVIRONMENT=development
DEBUG=true
```

## Cost Estimates

### Fly.io
- Shared CPU 1x, 512MB RAM: **Free tier (3 machines)**
- Bandwidth: First 160GB/month free, then ~$0.02/GB
- Typical: $0-10/month

### Vercel
- Hobby plan (free tier): **Included**
- Pro plan: $20/month (if needed)

### Upstash Redis
- Free tier: 10,000 commands/day
- Pay-as-you-go: ~$0.20 per 100K commands
- Typical: $0-5/month

### Total Monthly: **$0-35/month** (free tier with pay-as-you-go)

## Troubleshooting

### API not responding
```bash
# Check logs
flyctl logs --app reposage-api --follow

# Check health
curl -v https://reposage-api.fly.dev/health

# SSH into machine
flyctl ssh console --app reposage-api
```

### Rate limiting issues
- Verify Upstash Redis connection
- Check `UPSTASH_REDIS_URL` and `UPSTASH_REDIS_TOKEN` secrets
- Rate limiter fails open if Redis unavailable

### CORS errors
- Verify `VITE_API_URL` matches API domain
- Check CORS middleware configuration in `apps/api/app/main.py`

### High latency
- Scale up machine size in `fly.toml`
- Add more machines: `flyctl scale count 3`
- Check database performance (Supabase dashboard)

## Security Checklist

- [ ] Set all required secrets in Fly.io and Vercel
- [ ] Enable HTTPS only (default in Fly.io)
- [ ] Configure Sentry for error tracking
- [ ] Set `DEBUG=false` in production
- [ ] Rotate secrets regularly
- [ ] Monitor rate limiting abuse (Upstash dashboard)
- [ ] Review error logs for stack traces leaking
- [ ] Set up IP allowlisting if needed (advanced)

## Next Steps

1. Deploy to production: `git push origin main`
2. Monitor deployments in GitHub Actions tab
3. Check logs: `flyctl logs --follow --app reposage-api`
4. Test endpoints: `curl https://reposage-api.fly.dev/health`
5. Monitor performance: Fly.io and Vercel dashboards
