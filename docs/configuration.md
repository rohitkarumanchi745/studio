[← Studio](../README.md) · [All docs](README.md)

# Configuration

Studio is configured with environment variables. `backend/.env.example`
lists every one, with a comment.

## The essentials

- `STUDIO_SECRET`: signs logins and encrypts stored keys. Required in
  production.
- `STUDIO_LLM`: the AI model, such as `anthropic:claude-sonnet-5`.
- `ANTHROPIC_API_KEY` or `OPENAI_API_KEY`: the key for that model.
- `DATABASE_URL`: Postgres for Studio's own data. Without it, Studio uses
  SQLite.
- `REDIS_URL`: a shared cache for dashboard tiles. Without it, each process
  keeps its own.
- `STUDIO_ADMIN_EMAIL` and `STUDIO_ADMIN_PASSWORD`: the first administrator.

[Every setting, grouped by area](reference/configuration.md)
