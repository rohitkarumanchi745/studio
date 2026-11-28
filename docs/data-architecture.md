[← Studio](../README.md) · [All docs](README.md)

# Data architecture

Studio keeps its own data (users, chats, dashboards, learning records) in
PostgreSQL, or in SQLite when no database is set. The same code runs on both.

## Main parts

- Background jobs wait in a database table, so no separate queue service is
  needed.
- Dashboard tiles are cached in memory first, then in Redis.
- Database changes are applied automatically at startup.

![Studio's tables](images/data-model.png)

[Full technical reference](reference/data-architecture.md)
