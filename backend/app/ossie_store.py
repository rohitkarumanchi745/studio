"""Apache Ossie imports, as the metadata graph keeps them.

app/ossie.py parses, validates and plans an import and writes it here. The
graph's lower layers only read what an administrator imported: metarelations
folds the relationships into each source's evidence, metaground lets the
descriptions and synonyms steer grounding. This leaf holds the table and
those reads, so the lower layers never import the interchange module above
them (tests/test_layering.py).
"""
import json

from . import db


def init_tables():
    with db.connect() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS meta_ossie_imports (
            id TEXT PRIMARY KEY,
            source TEXT NOT NULL,
            model TEXT NOT NULL,
            document TEXT NOT NULL,
            resolved TEXT NOT NULL,
            applied_by TEXT,
            applied_at REAL NOT NULL
        );
        CREATE UNIQUE INDEX IF NOT EXISTS idx_meta_ossie_import ON meta_ossie_imports(source, model);
        """)
        c.commit()


def imports(source):
    """Every import into `source`, oldest first, its `resolved` part parsed."""
    with db.connect() as c:
        rows = [dict(r) for r in c.execute(
            "SELECT * FROM meta_ossie_imports WHERE source=? ORDER BY applied_at",
            (source,)).fetchall()]
    return _decoded(rows)


def all_imports():
    """Persisted imports, including those for disconnected sources.

    An administrator must still be able to inspect or delete an import before
    reconnecting the source; active metadata readers continue to use imports().
    """
    with db.connect() as c:
        rows = [dict(r) for r in c.execute(
            "SELECT * FROM meta_ossie_imports ORDER BY applied_at").fetchall()]
    return _decoded(rows)


def _decoded(rows):
    for row in rows:
        row["resolved"] = json.loads(row["resolved"] or "{}")
    return rows


def relationships(source):
    """The relationships Ossie imports declared on `source`, each with the
    name of the model that declared it."""
    return [{**rel, "model": row["model"]} for row in imports(source)
            for rel in row["resolved"].get("relationships") or []]


def notes(source):
    """Descriptions and synonyms imports gave `source`'s objects and columns:
    {"objects": {object: {description, synonyms}},
     "columns": {(object, column): {description, synonyms}}}. Where two
    imports describe the same thing, the earlier description stands and the
    synonyms add up."""
    out = {"objects": {}, "columns": {}}
    for row in imports(source):
        resolved = row["resolved"]
        for obj, note in (resolved.get("objects") or {}).items():
            slot = out["objects"].setdefault(obj, {"synonyms": []})
            slot["description"] = slot.get("description") or note.get("description")
            slot["synonyms"] += [s for s in note.get("synonyms") or [] if s not in slot["synonyms"]]
        for key, note in (resolved.get("columns") or {}).items():
            obj, col = key.split("\u0000", 1)
            slot = out["columns"].setdefault((obj, col), {"synonyms": []})
            slot["description"] = slot.get("description") or note.get("description")
            slot["synonyms"] += [s for s in note.get("synonyms") or [] if s not in slot["synonyms"]]
    return out
