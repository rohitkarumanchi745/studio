[← Studio](../README.md) · [All docs](README.md)

# Security

## What Studio enforces

- **One checkpoint for data.** Every query passes the same steps in the same
  order: access check, read-only check, row limit, run, masking, audit log.
- **Roles.** Admin, analyst and viewer. Each role sees only its allowed
  sources and tables.
- **Read-only queries.** One statement at a time, and only reads: SQL
  `SELECT`, or a read-only graph query.
- **Hidden and masked columns.** Governance can hide a column completely or
  mask its values.
- **Audit log.** Every query is recorded with who ran it.
- **Writes need a person.** Jobs and pipelines wait for an administrator's
  approval.

[Full technical reference](reference/security.md)
