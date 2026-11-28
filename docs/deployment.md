[← Studio](../README.md) · [All docs](README.md)

# Deployment

Studio ships as one Docker image. The backend serves both the API and the
built frontend from the same address.

## On Railway

- Every push to `main` builds and deploys automatically.
- Add Postgres and Redis, and set `DATABASE_URL` and `REDIS_URL`.
- A deploy goes live only after its health check passes.

## Before the first deploy

- Set `STUDIO_SECRET` to at least 32 random characters. Studio won't start
  without it.
- Set `STUDIO_ADMIN_EMAIL` and `STUDIO_ADMIN_PASSWORD` for the first
  administrator, or sign in with SSO.
- Never set `STUDIO_DEMO_MODE` in production.

![The Railway deployment](images/deployment.png)

[Full technical reference](reference/deployment.md)
