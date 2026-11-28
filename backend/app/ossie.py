"""Apache Ossie interchange for the metadata knowledge graph.

Apache Ossie (incubating, formerly Open Semantic Interchange) is a YAML/JSON
specification for exchanging semantic models: datasets, fields, keys,
relationships, metrics and AI context, plus an ontology layer above them. It
is a document format, not a service. This module makes the metadata graph
speak it for SQL-addressable connectors.

EXPORT. Each source's semantic model is built from the graph's own record:
the objects and columns discovery wrote, the relationships metarelations
keeps, the semantic layer's metrics and dimensions as metametrics checked
them, and the primary keys the catalog declared. Discovery reaches SQL-shaped
connectors through list_tables and get_schema, so the export does too, and it
makes no warehouse call. A Cypher label is not a SQL dataset. The canonical
entities (metaentities) become an
Ossie ontology, one concept per entity, with a mapping document per source
tying each verified member column to its concept.

IMPORT. An administrator can load an Ossie semantic model made by another
tool (a Snowflake semantic view, a dbt project, a BI tool, through the Ossie
converters) into one source's graph:
- its relationships become graph evidence, trusted only when the catalog
  verifies the target key or an administrator approves them, recomputed with
  the rest (metarelations.build) and dropped when a table or column goes away;
- its descriptions and synonyms reach grounding where the catalog has none;
- its metrics come back as a semantic-layer YAML proposal. The semantic YAML
  stays the source of truth, so nothing is applied without review.

Design:
- WHAT A ROLE MAY SEE, AND NO MORE. Objects come from metagraph.visible_objects
  (RBAC), columns lose governance's deny_columns, and a relationship, key,
  metric or entity member that reads a hidden table or denied column is left
  out without a trace. A document that leaves Studio says nothing a role
  could not already read.
- PORTABLE MEANS TRUSTED. Only relationships a join plan may rely on
  (declared, verified, observed) and whose many-to-one direction is known are
  Ossie relationships. A join inferred from names, or one seen without a
  direction, travels under the STUDIO extension only, which Ossie defines as
  carried but not interpreted.
- FAITHFUL METRICS. A metric's expression is the SQL Studio compiles for it
  (semantic._agg_sql), and every field mirrors a column under its exact name,
  so the expression resolves in Ossie exactly as it does here.
- VALIDATED BOTH WAYS. Every document is checked against the Ossie JSON
  Schemas vendored in ossie_schemas/ (pinned to SPEC_COMMIT), plus the name
  rules the schema cannot express. An export that fails is a bug and raises;
  an import that fails is refused with the reasons.
- SPEC DRAFT. 0.3.0.dev0 is unreleased and may still change. The version is
  pinned, so a newer draft is a deliberate update (ossie_schemas/NOTICE).
"""
import io
import json
import os
import re
import time
import uuid
import zipfile
from datetime import datetime, timezone

import yaml
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel

from . import db, ossie_store
from .auth import current_user

router = APIRouter(prefix="/metagraph/ossie", tags=["metagraph"])

SPEC_VERSION = "0.3.0.dev0"
SPEC_COMMIT = "34e4d3752b8bc35cb5d6afbfa079bf89cffccb72"
#: The vendor name on the extensions Studio writes and reads back.
VENDOR = "STUDIO"
#: Identifier length every Ossie consumer must accept (expression_language.md).
MAX_IDENTIFIER = 128
MAX_IMPORT_BYTES = 2_000_000
ONTOLOGY_NAME = "studio_entities"
_SCHEMA_DIR = os.path.join(os.path.dirname(__file__), "ossie_schemas")
_RAW = "https://raw.githubusercontent.com/apache/ossie/main/"


# ── Types and identifiers ────────────────────────────────────────────────

_INTEGER_TYPES = {
    "int", "integer", "int2", "int4", "int8", "int16", "int32", "int64", "int128",
    "uint8", "uint16", "uint32", "uint64", "tinyint", "smallint", "mediumint", "bigint",
    "hugeint", "serial", "smallserial", "bigserial", "serial4", "serial8", "long",
    "short", "byte", "varint", "counter", "ubigint", "uinteger", "usmallint", "utinyint",
}
_DECIMAL_TYPES = {"decimal", "numeric", "dec", "number", "money", "smallmoney",
                  "bignumeric", "bigdecimal"}
_FLOAT_TYPES = {"float", "float4", "float8", "float32", "float64", "double", "real",
                "binary_float", "binary_double"}
_STRING_TYPES = {"char", "character", "varchar", "nchar", "nvarchar", "text", "ntext",
                 "tinytext", "mediumtext", "longtext", "string", "clob", "nclob", "citext",
                 "varchar2", "nvarchar2", "name", "bpchar", "ascii", "uuid", "timeuuid",
                 "uniqueidentifier", "enum", "set", "keyword"}
_BOOLEAN_TYPES = {"bool", "boolean", "logical"}
_OPAQUE_TYPES = {
    "json", "jsonb", "variant", "object", "array", "map", "struct", "record", "row",
    "geography", "geometry", "point", "polygon", "linestring", "xml", "hstore",
    "tsvector", "tsquery", "interval", "duration", "binary", "varbinary", "bytea", "blob",
    "longblob", "mediumblob", "tinyblob", "image", "bytes", "raw", "inet", "cidr",
    "macaddr", "bit", "varbit", "list", "tuple", "frozen", "timetz", "rowversion",
    "sql_variant", "hierarchyid", "vector", "super", "union",
}
#: Dialects whose bare TIMESTAMP is an instant (local or UTC-normalised time).
_TIMESTAMP_IS_INSTANT = {"databricks", "spark", "bigquery", "mysql", "mariadb", "cql",
                         "cassandra"}


def datatype(sql_type, dialect=""):
    """The Ossie DataType of a column's physical type, or None when the type
    is unknown (Ossie: omit datatype rather than guess). A type Studio knows
    but Ossie has no portable name for (JSON, arrays, binary, geography …)
    is Opaque; the physical name rides along in the STUDIO extension."""
    t = " ".join(str(sql_type or "").lower().split())
    if not t:
        return None
    dialect = str(dialect or "").lower()
    if t.endswith("[]") or t.startswith("_"):
        return "Opaque"                                 # Postgres arrays
    base = re.split(r"[\s(<\[]", t, maxsplit=1)[0]
    args = re.search(r"\(\s*(\d+)?\s*(?:,\s*(-?\d+)\s*)?\)", t)
    zoned = ("with time zone" in t or "with local time zone" in t
             or "tz=" in t or base in ("timestamptz", "timestamp_tz", "timestamp_ltz",
                                       "datetimeoffset"))

    if base in _BOOLEAN_TYPES or (base == "bit" and dialect == "mssql" and not args):
        return "Boolean"
    if base == "timestamp" and dialect == "mssql":
        return "Opaque"                                 # SQL Server's rowversion
    if base in ("timestamptz", "timestamp_tz", "timestamp_ltz", "datetimeoffset"):
        return "DateTimeTz"
    if base.startswith("timestamp") or base in ("datetime", "datetime2", "smalldatetime",
                                                "localdatetime"):
        if zoned:
            return "DateTimeTz"
        if "without time zone" in t or base in ("timestamp_ntz", "datetime", "datetime2",
                                                 "smalldatetime", "localdatetime"):
            if base == "datetime" and dialect == "cypher":
                return "DateTimeTz"                     # Neo4j DateTime is zoned
            return "DateTime"
        if dialect == "cypher" or dialect in _TIMESTAMP_IS_INSTANT:
            return "DateTimeTz"
        return "DateTime"
    if base == "date":
        return "DateTime" if dialect == "oracle" else "Date"
    if base in ("time", "localtime"):
        if zoned or (base == "time" and dialect == "cypher"):
            return "Opaque"                             # a time with an offset
        return "Time"
    if base in _OPAQUE_TYPES:
        return "Opaque"
    if base in _INTEGER_TYPES:
        return "Integer"
    if base in _DECIMAL_TYPES:
        precision, scale = (args.group(1), args.group(2)) if args else (None, None)
        if scale is not None:
            return "Integer" if int(scale) == 0 else "Decimal"
        if base == "number" and dialect in ("snowflake", "oracle") and precision is not None:
            return "Integer"                            # NUMBER(p) is NUMBER(p,0)
        if base == "number" and dialect == "snowflake":
            return "Integer"                            # bare NUMBER is NUMBER(38,0)
        return "Decimal"
    if base in _FLOAT_TYPES:
        return "Float"
    if base in _STRING_TYPES:
        return "String"
    return None


_SIMPLE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
#: SQL:2003 reserved words a column is likely to be named; quoted when used.
_RESERVED = {
    "ALL", "ALTER", "AND", "ANY", "AS", "ASC", "AT", "BETWEEN", "BOTH", "BY", "CASE", "CAST",
    "CHECK", "COLLATE", "COLUMN", "CONSTRAINT", "CREATE", "CROSS", "CURRENT",
    "CURRENT_DATE", "CURRENT_TIME", "CURRENT_TIMESTAMP", "CURRENT_USER", "DATE", "DAY",
    "DEFAULT", "DELETE", "DESC", "DISTINCT", "DROP", "ELSE", "END", "ESCAPE", "EXCEPT",
    "EXISTS", "FALSE", "FETCH", "FILTER", "FOR", "FOREIGN", "FROM", "FULL", "GRANT", "GROUP",
    "HAVING", "HOUR", "IN", "INNER", "INSERT", "INTERSECT", "INTERVAL", "INTO", "IS", "JOIN",
    "LEADING", "LEFT", "LIKE", "LIMIT", "LOCAL", "MINUTE", "MONTH", "NATURAL", "NOT", "NULL",
    "OF", "OFFSET", "ON", "ONLY", "OR", "ORDER", "OUTER", "OVER", "PARTITION", "PRIMARY",
    "RANGE", "REFERENCES", "RIGHT", "ROW", "ROWS", "SECOND", "SELECT", "SESSION_USER", "SET",
    "SOME", "SYSTEM_USER", "TABLE", "THEN", "TIME", "TIMESTAMP", "TO", "TRAILING", "TRUE",
    "UNION", "UNIQUE", "UPDATE", "USER", "USING", "VALUE", "VALUES", "WHEN", "WHERE",
    "WINDOW", "WITH", "YEAR", "AGG", "METRIC",
}


def ident(name):
    """`name` as an OSSIE_SQL_2026 identifier. A regular identifier written in
    one case stays bare (it matches case-insensitively); anything else is
    double-quoted, which in ANSI SQL is an exact match."""
    s = str(name)
    if _SIMPLE.match(s) and (s == s.lower() or s == s.upper()) and s.upper() not in _RESERVED:
        return s
    return '"' + s.replace('"', '""') + '"'


#: Ossie's registered names for the dialects Studio's connectors speak
#: (extensions/dialects.md). Any other dialect travels under its own name,
#: which Ossie accepts and treats as opaque.
_OSSIE_DIALECTS = {"postgres": "POSTGRES", "postgresql": "POSTGRES", "snowflake": "SNOWFLAKE",
                   "databricks": "DATABRICKS", "bigquery": "BIGQUERY", "trino": "TRINO",
                   "clickhouse": "CLICKHOUSE", "redshift": "REDSHIFT", "ansi": "ANSI_SQL"}


def ossie_dialect(dialect):
    d = str(dialect or "").strip().lower()
    return _OSSIE_DIALECTS.get(d) or (re.sub(r"[^A-Z0-9_]+", "_", d.upper()) or "ANSI_SQL")


# The portable expression language is a *subset* of SQL, not just SQL with
# ANSI quoting. Keep this list conservative: an unfamiliar function still
# exports under the source dialect, but must not be advertised to other
# engines as OSSIE_SQL_2026. These are functions defined by the pinned Ossie
# expression language and used by Studio's semantic compiler.
_PORTABLE_FUNCTIONS = frozenset({
    "SUM", "COUNT", "AVG", "MIN", "MAX", "MEDIAN", "PERCENTILE_CONT",
    "PERCENTILE_DISC", "STDDEV", "STDDEV_POP", "STDDEV_SAMP", "VARIANCE",
    "VAR_POP", "VAR_SAMP", "DATE_TRUNC", "DATEADD", "DATEDIFF", "DATE_PART",
    "YEAR", "QUARTER", "MONTH", "DAY", "DAYOFYEAR", "HOUR", "MINUTE",
    "SECOND", "CURRENT_DATE", "CURRENT_TIME", "CURRENT_TIMESTAMP", "CONCAT",
    "LENGTH", "LOWER", "UPPER", "TRIM", "LTRIM", "RTRIM", "LEFT", "RIGHT",
    "SUBSTRING", "REPLACE", "SPLIT_PART", "POSITION", "COALESCE", "NULLIF",
    "IF", "IFF", "IFNULL", "NVL", "NVL2", "ABS", "ROUND", "FLOOR",
    "CEIL", "CEILING", "TRUNC", "TRUNCATE", "MOD", "SIGN", "POWER",
    "SQRT", "EXP", "LN", "LOG", "LOG10", "GREATEST", "LEAST", "CAST",
})
_PORTABLE_PARENS = frozenset({"IN", "FILTER", "GROUP", "OVER", "WHEN", "AND",
                              "OR", "NOT", "THEN", "ELSE", "IS", "BETWEEN"})
_NON_EXPRESSION_WORDS = frozenset({
    "SELECT", "FROM", "JOIN", "UNION", "INTERSECT", "EXCEPT", "INSERT",
    "UPDATE", "DELETE", "CREATE", "ALTER", "DROP", "HAVING", "QUALIFY",
    "LIMIT", "OFFSET",
})
_PORTABLE_PUNCT = frozenset("(),.+-*/%=<>!|")


def portable(sql):
    """Whether an expression is written in syntax OSSIE_SQL_2026 shares: ANSI
    double-quoted identifiers, supported functions and expression operators.
    Unknown constructs are dialect-only rather than optimistically portable."""
    from . import queryguard
    try:
        toks, cleaned, spans = queryguard.lex(str(sql))
    except Exception:
        return False
    if not toks:
        return False
    for i, ((kind, text), (start, _end)) in enumerate(zip(toks, spans)):
        if kind == "ident" and cleaned[start] != '"':
            return False
        if kind == "word":
            word = text.upper()
            if "$" in text or word in _NON_EXPRESSION_WORDS:
                return False
            if i + 1 < len(toks) and toks[i + 1] == ("punct", "(") \
                    and word not in _PORTABLE_FUNCTIONS | _PORTABLE_PARENS:
                return False
            if word == "WHERE" and not (i >= 2 and toks[i - 1] == ("punct", "(")
                                        and toks[i - 2] == ("word", "FILTER")):
                return False
            if word == "GROUP" and i + 1 < len(toks) and toks[i + 1] == ("punct", "(") \
                    and not (i >= 1 and toks[i - 1] == ("word", "WITHIN")):
                return False
        if kind == "punct":
            if text not in _PORTABLE_PUNCT:
                return False
            if text == "|" and not ((i and toks[i - 1] == ("punct", "|")) or
                                      (i + 1 < len(toks) and toks[i + 1] == ("punct", "|"))):
                return False
            if text == "!" and (i + 1 == len(toks) or toks[i + 1] != ("punct", "=")):
                return False
            if text == "-" and i + 1 < len(toks) and toks[i + 1] == ("punct", ">"):
                return False             # JSON extraction in several dialects
    return True


def _expression(portable_sql, native_sql, dialect):
    """An Ossie expression: the portable form when it is portable, and the
    exact SQL Studio runs on this source under its own dialect."""
    out = {}
    if portable_sql and portable(portable_sql):
        out["sql"] = portable_sql
    # The source's native form is not redundant: identical text can have
    # different semantics across dialects (integer division and rounding,
    # for example). Always carry the exact expression Studio executes.
    if native_sql:
        out["dialects"] = [{"dialect": ossie_dialect(dialect), "expression": native_sql}]
    return out or None


def _physical(obj):
    """What a dataset's `source` names: the object as its catalog qualifies
    it. A dot inside a table's own name is not another namespace component.
    The connector's explicit namespace, when available, disambiguates it."""
    name, ns = str(obj["name"]), str(obj.get("namespace") or "")
    if ns:
        prefix = ns + "."
        table = name[len(prefix):] if name.startswith(prefix) else name
        parts = [*ns.split("."), table]
    else:
        parts = [name]
    return ".".join(ident(p) for p in parts)


def _safe_name(raw, fallback="item"):
    """A regular identifier for a generated name (dataset, relationship)."""
    s = re.sub(r"[^a-z0-9_]+", "_", str(raw or "").lower()).strip("_")
    if not s:
        s = fallback
    if not ("a" <= s[0] <= "z" or s[0] == "_"):
        s = f"t_{s}"
    return s[:MAX_IDENTIFIER]


class _Names:
    """One case-insensitive namespace (Ossie compares regular names that way)."""

    def __init__(self):
        self.taken = set()

    def has(self, name):
        return str(name).casefold() in self.taken

    def take(self, name):
        base, n = str(name), 2
        candidate = base
        while candidate.casefold() in self.taken:
            suffix = f"_{n}"
            candidate = base[:MAX_IDENTIFIER - len(suffix)] + suffix
            n += 1
        self.taken.add(candidate.casefold())
        return candidate


def _iso(ts):
    return (datetime.fromtimestamp(float(ts), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            if ts else None)


def _ext(data):
    return [{"vendor_name": VENDOR, "data": {k: v for k, v in data.items() if v not in
                                             (None, [], {}, "")}}]


def _ai(synonyms=(), instructions=None):
    out = {}
    if instructions:
        out["instructions"] = instructions
    syn = [str(s) for s in dict.fromkeys(synonyms or []) if str(s).strip()]
    if syn:
        out["synonyms"] = syn
    return out or None


# ── Export: one source's semantic model ──────────────────────────────────

class NothingToExport(LookupError):
    """The source has no object this caller may read, or was never discovered."""


def _dialect(source):
    try:
        from .connectors import get_connector
        # SQLConn's EngineDialect carries the identifier-folding rule learned
        # from the actual engine. Keep that information for import matching.
        return getattr(get_connector(source), "dialect", "") or ""
    except Exception:
        return ""


def semantic_model(user, source):
    """The Ossie semantic model of `source` as `user` may see it, plus the
    datasets and fields it holds ({"document", "datasets": {object: {...}}}).

    Raises NothingToExport when nothing is visible: Ossie requires at least
    one dataset, and an empty document would tell a reader nothing true."""
    from . import governance, metagraph, metametrics, metarelations
    from .connectors import get_connector

    if not getattr(get_connector(source), "ossie_sql_model", False):
        raise NothingToExport(f"{source} does not expose SQL-addressable datasets for Ossie")

    objects = metagraph.visible_objects(user, source)
    if not objects:
        raise NothingToExport(f"{source} has no discovered tables you may read")
    dialect = _dialect(source)
    state = metagraph._state(source) or {}
    if state.get("status") != "ok":
        raise NothingToExport(
            f"{source} discovery is {state.get('status') or 'not available'}; "
            "Ossie export needs a complete, settled snapshot")
    notes = ossie_store.notes(source)
    keys = metarelations.primary_keys(source)
    skipped = []

    datasets, by_object, ds_names = [], {}, _Names()
    bare_count = {}
    for obj in objects:
        bare = _safe_name(str(obj["name"]).split(".")[-1], "dataset")
        bare_count[bare.casefold()] = bare_count.get(bare.casefold(), 0) + 1
    for obj in objects:
        name = str(obj["name"])
        bare = _safe_name(name.split(".")[-1], "dataset")
        wanted = bare if bare_count[bare.casefold()] == 1 else _safe_name(
            name if "." in name else f"{obj.get('namespace') or ''}_{name}", "dataset")
        ds_name = ds_names.take(wanted)
        columns = governance.governed_schema(source, name, obj.get("columns") or [])
        fields, field_of, names = [], {}, _Names()
        for col in columns:
            col_name = str(col.get("name") or "")
            if not col_name or len(col_name) > MAX_IDENTIFIER:
                skipped.append({"kind": "column", "dataset": ds_name, "name": col_name[:80],
                                "reason": f"names longer than {MAX_IDENTIFIER} characters "
                                          "are not portable"})
                continue
            if names.has(col_name):
                skipped.append({"kind": "column", "dataset": ds_name, "name": col_name,
                                "reason": "another column has the same name in another case"})
                continue
            names.take(col_name)
            note = notes["columns"].get((name, col_name)) or {}
            field = {"name": col_name, "expression": {"sql": ident(col_name)}}
            kind = datatype(col.get("type"), dialect)
            if kind:
                field["datatype"] = kind
            description = col.get("description") or note.get("description")
            if description:
                field["description"] = description
            ai = _ai(note.get("synonyms"))
            if ai:
                field["ai_context"] = ai
            if col.get("type"):
                field["nonportable_extensions"] = _ext({"type": str(col["type"])})
            fields.append(field)
            field_of[col_name.casefold()] = field
        if not fields:
            # A dataset that declares no fields exposes nothing (Name Resolution).
            skipped.append({"kind": "dataset", "name": ds_name,
                            "reason": "no column of it can be shared"})
            ds_names.taken.discard(ds_name.casefold())
            continue
        note = notes["objects"].get(name) or {}
        dataset = {"name": ds_name, "source": _physical(obj)}
        pk = keys.get(name)
        if pk and all(c.casefold() in field_of for c in pk) \
                and len({c.casefold() for c in pk}) == len(pk):
            dataset["primary_key"] = [field_of[c.casefold()]["name"] for c in pk]
        description = obj.get("description") or note.get("description")
        if description:
            dataset["description"] = description
        ai = _ai(note.get("synonyms"))
        if ai:
            dataset["ai_context"] = ai
        dataset["fields"] = fields
        dataset["nonportable_extensions"] = _ext({
            "object": name, "kind": obj.get("kind"), "namespace": obj.get("namespace"),
            "domain": obj.get("domain"), "owner": obj.get("owner")})
        datasets.append(dataset)
        by_object[name] = {"dataset": dataset, "fields": field_of, "names": names}

    if not datasets:
        raise NothingToExport(f"{source} has no column you may read")

    # Metrics and dimensions, as the semantic layer defines them and the
    # graph checked them. Only valid ones: a broken or drifted definition is
    # never answered from, so it is not offered to another tool either.
    for d in metametrics.for_source(source, set(by_object)):
        target = by_object.get(d.get("object"))
        if target is None:
            continue
        if d["status"] != "valid":
            skipped.append({"kind": d["kind"], "name": d["name"],
                            "reason": f"its check is {d['status']}"})
            continue
        if not all(str(c).casefold() in target["fields"] for c in d.get("columns") or []):
            continue          # it reads a column this document cannot carry
        (_add_metric if d["kind"] == "metric" else _add_dimension)(target, d, dialect)
    for target in by_object.values():
        metrics = target["dataset"].pop("_metrics", [])
        if metrics:
            target["dataset"]["metrics"] = metrics

    relationships, unverified, lineage = [], [], []
    rel_names = _Names()
    for rel in metarelations.current(source, set(by_object)):
        a, b = by_object.get(rel["from_object"]), by_object.get(rel["to_object"])
        if a is None or b is None:
            continue
        if rel["kind"] == "derived_from":
            lineage.append({"dataset": a["dataset"]["name"], "reads": b["dataset"]["name"],
                            "evidence": [e.get("label") for e in rel["evidence"]]})
            continue
        if rel["kind"] != "join":
            continue
        fcols = [a["fields"].get(str(c).casefold()) for c in rel["from_columns"]]
        tcols = [b["fields"].get(str(c).casefold()) for c in rel["to_columns"]]
        if not fcols or None in fcols or None in tcols or len(fcols) != len(tcols):
            continue          # a column of it is denied or not portable
        edge = {"from": a["dataset"]["name"], "to": b["dataset"]["name"],
                "from_columns": [f["name"] for f in fcols],
                "to_columns": [f["name"] for f in tcols]}
        if metarelations.trusted(rel) and rel.get("directed"):
            relationships.append({
                "name": rel_names.take(_safe_name(
                    f"{edge['from']}_{'_'.join(edge['from_columns'])}_to_{edge['to']}",
                    "relationship")),
                **edge,
                "nonportable_extensions": _ext({
                    "state": rel["state"], "confidence": rel["confidence"],
                    "evidence": [e.get("label") for e in rel["evidence"]]})})
        else:
            unverified.append({**edge, "state": rel["state"],
                               "confidence": rel["confidence"],
                               "directed": bool(rel.get("directed"))})

    doc = {
        "version": SPEC_VERSION,
        "name": source,
        "description": f"{source}, as Studio's metadata graph records it",
        "ai_context": {"instructions": (
            "Relationships here were declared in the catalog, verified by an "
            "administrator, or observed in views and successful queries; joins "
            "inferred from column names alone are not among them. Metrics are "
            "Studio semantic-layer definitions checked against the current tables.")},
        "datasets": datasets,
    }
    if relationships:
        doc["relationships"] = relationships
    doc["nonportable_extensions"] = _ext({
        "source": source, "dialect": dialect,
        "discovered_at": _iso(state.get("ok_at")), "exported_at": _iso(time.time()),
        "ossie_commit": SPEC_COMMIT, "lineage": lineage,
        "unverified_joins": unverified, "skipped": skipped})
    errors = validate(doc)
    if errors:
        raise RuntimeError(f"Ossie export of {source} failed validation: {errors[:5]}")
    return {"document": doc, "datasets": {o: t["dataset"]["name"] for o, t in by_object.items()},
            "fields": {o: {k: f["name"] for k, f in t["fields"].items()}
                       for o, t in by_object.items()}}


def _metric_sql(d, dialect):
    """The SQL Studio compiles for a metric (semantic._agg_sql), with the
    model's filter folded into the metric's own condition: Ossie has no
    dataset-level WHERE. None where the aggregate has no form in `dialect`."""
    from . import semantic
    where = " AND ".join(f"({x})" for x in (d.get("model_filter"), d.get("filter")) if x)
    try:
        return semantic._agg_sql({"agg": d.get("agg") or "sum", "expr": d["expr"],
                                  "filter": where or None}, dialect)
    except ValueError:
        return None


def _bare_field(target, expr):
    """The column field `expr` names when it is just one column reference."""
    from . import queryguard
    try:
        toks, _cleaned, _spans = queryguard.lex(str(expr))
    except Exception:
        return None
    if len(toks) == 1 and toks[0][0] in ("word", "ident"):
        return target["fields"].get(toks[0][1].casefold())
    return None


def _add_metric(target, d, dialect):
    agg = (d.get("agg") or "sum").lower()
    name = d["name"]
    expression = _expression(_metric_sql(d, "ansi"), _metric_sql(d, dialect), dialect)
    if expression is None:
        return
    # Fields and dataset-scoped metrics share one namespace; a column keeps
    # its name, so a metric named like one is renamed (and keeps its own name
    # as a synonym and in the STUDIO extension, which an import reads back).
    renamed = target["names"].has(name)
    final = target["names"].take(f"{name}_metric" if renamed else name)
    metric = {"name": final, "expression": expression}
    if d.get("description"):
        metric["description"] = d["description"]
    column = _bare_field(target, d["expr"])
    if agg in ("count", "count_distinct"):
        metric["datatype"] = "Integer"
    elif column and agg == "sum" and column.get("datatype") in ("Integer", "Decimal", "Float"):
        metric["datatype"] = column["datatype"]
    elif column and agg in ("min", "max") and column.get("datatype"):
        metric["datatype"] = column["datatype"]
    ai = _ai(list(d.get("synonyms") or []) + ([name] if renamed else []),
             "Certified for answers in Studio." if d.get("certified") else None)
    if ai:
        metric["ai_context"] = ai
    metric["nonportable_extensions"] = _ext({
        "studio_name": name if renamed else None, "agg": agg, "expr": d["expr"],
        "filter": d.get("filter"), "model_filter": d.get("model_filter"),
        "certified": bool(d.get("certified")), "owner": d.get("owner"),
        "version": d.get("declared_version")})
    target["dataset"].setdefault("_metrics", []).append(metric)


def _add_dimension(target, d, dialect):
    """A semantic dimension as a field. One that is just a column, under the
    column's own name, enriches that column's field instead of repeating it."""
    from . import semantic
    expr, grain = str(d["expr"]).strip(), d.get("grain")
    column = _bare_field(target, expr)
    synonyms = list(d.get("synonyms") or [])
    if column is not None and not grain and column["name"].casefold() == d["name"].casefold():
        ai = _ai((column.get("ai_context") or {}).get("synonyms", []) + synonyms,
                 "Certified for answers in Studio." if d.get("certified") else None)
        if ai:
            column["ai_context"] = ai
        if d.get("description") and not column.get("description"):
            column["description"] = d["description"]
        return
    if grain:
        expression = _expression(f"DATE_TRUNC('{grain}', {expr})",
                                 semantic._time_trunc(dialect, expr, grain), dialect)
    else:
        expression = _expression(expr, expr, dialect)
    if expression is None:
        return
    renamed = target["names"].has(d["name"])
    final = target["names"].take(f"{d['name']}_dimension" if renamed else d["name"])
    field = {"name": final, "expression": expression}
    if grain:
        field["dimension"] = {"is_time": True}
    elif column is not None and column.get("datatype"):
        field["datatype"] = column["datatype"]
    if d.get("description"):
        field["description"] = d["description"]
    ai = _ai(synonyms + ([d["name"]] if renamed else []),
             "Certified for answers in Studio." if d.get("certified") else None)
    if ai:
        field["ai_context"] = ai
    field["nonportable_extensions"] = _ext({
        "studio_name": d["name"] if renamed else None, "expr": expr, "grain": grain,
        "certified": bool(d.get("certified")), "owner": d.get("owner"),
        "version": d.get("declared_version")})
    target["dataset"]["fields"].append(field)
    target["fields"][final.casefold()] = field


# ── Export: the entities as an ontology, and how each source maps to it ──

def _concept(name):
    words = re.findall(r"[A-Za-z0-9]+", str(name))
    s = "".join(w[:1].upper() + w[1:] for w in words) or "Entity"
    return s if s[0].isalpha() else f"E{s}"


_VALUE_BASE = {"String": "String", "Integer": "Integer", "Decimal": "Decimal",
               "Float": "Float", "Boolean": "Boolean", "Date": "Date", "DateTime": "DateTime"}


def _entity_members(user, models):
    """Verified, visible members of each entity whose column the exported
    models carry: [(entity, [(source, dataset, field, datatype)])]."""
    from . import metaentities, metagraph
    out = []
    for ent in metaentities.visible(user, metagraph._live_sources()):
        kept = []
        for m in ent["members"]:
            if m["state"] != "verified":
                continue
            model = models.get(m["source"])
            if model is None or m["object"] not in model["datasets"]:
                continue
            field = model["fields"][m["object"]].get(str(m["column"]).casefold())
            if field is None:
                continue      # its column is denied or not portable
            dataset = model["datasets"][m["object"]]
            fdoc = next(f for d in model["document"]["datasets"] if d["name"] == dataset
                        for f in d["fields"] if f["name"] == field)
            kept.append((m["source"], dataset, field, fdoc.get("datatype")))
        if kept:
            out.append((ent, kept))
    return out


def _concepts(user, models):
    """[(entity, members, concept, key concept)]: concept names allocated
    once, so the ontology and every mapping name them alike."""
    out, taken = [], _Names()
    for ent, members in _entity_members(user, models):
        concept = taken.take(_concept(ent["name"]))
        out.append((ent, members, concept, taken.take(f"{concept}Key")))
    return out


def ontology(user, models):
    """The canonical entities as an Ossie ontology: per entity an EntityType
    identified by a key ValueType. None when no entity has a verified member."""
    entities = _concepts(user, models)
    if not entities:
        return None
    components = []
    for ent, members, concept, key in entities:
        kinds = {k for *_rest, k in members if k}
        value = {"concept": key, "type": "ValueType",
                 "description": f"The key that identifies a {ent['name']} across sources."}
        if len(kinds) == 1 and next(iter(kinds)) in _VALUE_BASE:
            value["extends"] = [_VALUE_BASE[next(iter(kinds))]]
        entity = {"concept": concept, "type": "EntityType", "identify_by": ["key"],
                  "relationships": [{
                      "name": "key", "roles": [{"concept": key}], "multiplicity": "OneToOne",
                      "verbalizes": [f"{{{concept}}} is identified by {{{key}}}",
                                     f"{{{key}}} identifies {{{concept}}}"]}],
                  "annotations": {"studio": {"entity": ent["name"],
                                             **({"domain": ent["domain"]}
                                                if ent.get("domain") else {})}}}
        if ent.get("description"):
            entity["description"] = ent["description"]
        components += [value, entity]
    doc = {"version": SPEC_VERSION, "name": ONTOLOGY_NAME,
           "description": "The business entities Studio carries between sources, each "
                          "with the keys an administrator or table owner verified.",
           "ontology": components}
    errors = validate(doc, "ontology")
    if errors:
        raise RuntimeError(f"Ossie ontology failed validation: {errors[:5]}")
    return doc


def mapping(user, source, models):
    """How `source`'s semantic model populates the entity ontology, or None
    when none of its columns is a verified member of an entity."""
    by_concept = {}
    for _ent, members, concept, _key in _concepts(user, models):
        for member_source, dataset, field, _kind in members:
            if member_source == source:
                by_concept.setdefault(concept, []).append(
                    {"referent_mappings": [{"relationship": "key",
                                            "expression": f"{ident(dataset)}.{ident(field)}"}]})
    if not by_concept:
        return None
    doc = {"version": SPEC_VERSION, "name": f"{source}_to_{ONTOLOGY_NAME}",
           "description": f"Which columns of {source} identify each business entity.",
           "ontology_ref": {"name": ONTOLOGY_NAME, "iri": f"./{ONTOLOGY_NAME}.ontology.yaml"},
           "semantic_model_ref": {"name": source, "iri": f"./{_filename(source)}"
                                                          ".semantic_model.yaml"},
           "concept_mappings": [{"concept": c, "object_mappings": m}
                                for c, m in by_concept.items()]}
    errors = validate(doc, "mapping")
    if errors:
        raise RuntimeError(f"Ossie mapping of {source} failed validation: {errors[:5]}")
    return doc


def _filename(name):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", str(name)).strip("._") or "model"


def exportable_sources(user):
    from . import metagraph, rbac
    allowed = set(rbac.allowed_sources(user["role"]))
    return [s for s in metagraph._live_sources() if s in allowed]


def all_models(user):
    """{source: semantic_model(...)} for every source this user may export."""
    out = {}
    for source in exportable_sources(user):
        try:
            out[source] = semantic_model(user, source)
        except NothingToExport:
            continue
    return out


def bundle(user):
    """Every document this user may export, one file each in a zip: Ossie
    defines no bundle format, so separate documents are the exchange."""
    models = all_models(user)
    if not models:
        raise NothingToExport("No discovered source has tables you may read")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for source, model in models.items():
            z.writestr(f"{_filename(source)}.semantic_model.yaml", dump(model["document"]))
        onto = ontology(user, models)
        if onto:
            z.writestr(f"{ONTOLOGY_NAME}.ontology.yaml", dump(onto))
            for source in models:
                doc = mapping(user, source, models)
                if doc:
                    z.writestr(f"{_filename(source)}.mapping.yaml", dump(doc))
    return buf.getvalue(), sorted(models)


def dump(doc, fmt="yaml"):
    if fmt == "json":
        return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
    return yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=100)


# ── Validation ───────────────────────────────────────────────────────────

_VALIDATORS = {}


def _validator(kind):
    if kind in _VALIDATORS:
        return _VALIDATORS[kind]
    from jsonschema import Draft202012Validator
    from referencing import Registry, Resource
    from referencing.jsonschema import DRAFT202012
    files = {"semantic_model": "ossie-schema.json", "ontology": "ontology.json",
             "mapping": "mapping.json"}
    schemas = {k: json.load(open(os.path.join(_SCHEMA_DIR, f), encoding="utf-8"))
               for k, f in files.items()}
    resources = []
    for key, path in (("semantic_model", "core-spec/ossie-schema.json"),
                      ("ontology", "ontology/ontology.json"),
                      ("mapping", "ontology/mapping.json")):
        res = Resource.from_contents(schemas[key], default_specification=DRAFT202012)
        resources += [(schemas[key]["$id"], res), (_RAW + path, res)]
    registry = Registry().with_resources(resources)
    for key, schema in schemas.items():
        _VALIDATORS[key] = Draft202012Validator(schema, registry=registry)
    return _VALIDATORS[kind]


def validate(doc, kind="semantic_model"):
    """Every problem with `doc`, as short readable strings (none = valid):
    the Ossie JSON Schema, then the name rules the schema cannot express."""
    errors = []
    for err in sorted(_validator(kind).iter_errors(doc), key=lambda e: list(e.path)):
        where = "/".join(str(p) for p in err.path) or "document"
        errors.append(f"{where}: {err.message[:300]}")
    if errors or kind != "semantic_model":
        return errors
    datasets, ds_names = {}, set()
    for d in doc["datasets"]:
        key = d["name"].casefold()
        if key in ds_names:
            errors.append(f"dataset {d['name']}: name used twice")
        ds_names.add(key)
        names = {}
        for f in d.get("fields") or []:
            if f["name"].casefold() in names:
                errors.append(f"dataset {d['name']}: field {f['name']} declared twice")
            names[f["name"].casefold()] = "field"
            if len(f["name"]) > MAX_IDENTIFIER:
                errors.append(f"dataset {d['name']}: field name over {MAX_IDENTIFIER} characters")
        for m in d.get("metrics") or []:
            if m["name"].casefold() in names:
                errors.append(f"dataset {d['name']}: metric {m['name']} shares a name with "
                              f"a {names[m['name'].casefold()]}")
            names[m["name"].casefold()] = "metric"
        fields = {f["name"].casefold() for f in d.get("fields") or []}
        for key_name, cols in [("primary_key", d.get("primary_key") or [])] + [
                ("unique_keys", k) for k in d.get("unique_keys") or []]:
            folded = [c.casefold() for c in cols]
            if len(set(folded)) != len(folded):
                errors.append(f"dataset {d['name']}: {key_name} names a field twice")
            for c in cols:
                if c.casefold() not in fields:
                    errors.append(f"dataset {d['name']}: {key_name} names {c}, which is not "
                                  "a field")
        datasets[d["name"].casefold()] = fields
    rel_names = set()
    for r in doc.get("relationships") or []:
        if r["name"].casefold() in rel_names:
            errors.append(f"relationship {r['name']}: name used twice")
        rel_names.add(r["name"].casefold())
        if len(r["from_columns"]) != len(r["to_columns"]):
            errors.append(f"relationship {r['name']}: from_columns and to_columns differ "
                          "in length")
        for side, cols in (("from", r["from_columns"]), ("to", r["to_columns"])):
            fields = datasets.get(r[side].casefold())
            if fields is None:
                errors.append(f"relationship {r['name']}: no dataset {r[side]}")
                continue
            for c in cols:
                if c.casefold() not in fields:
                    errors.append(f"relationship {r['name']}: {c} is not a field of {r[side]}")
    metric_names = set()
    for m in doc.get("metrics") or []:
        if m["name"].casefold() in metric_names:
            errors.append(f"metric {m['name']}: name used twice")
        metric_names.add(m["name"].casefold())
    return errors


# ── Import ───────────────────────────────────────────────────────────────

class ImportRejected(ValueError):
    def __init__(self, errors):
        super().__init__("; ".join(errors[:3]))
        self.errors = list(errors)


class _StrictLoader(yaml.SafeLoader):
    """safe_load, minus what an imported document may not carry: duplicate
    keys (the Ossie SDK rejects them too) and aliases, one of which can
    expand a small file into an enormous structure."""

    def compose_node(self, parent, index):
        if self.check_event(yaml.events.AliasEvent):
            raise yaml.composer.ComposerError(None, None, "YAML aliases are not accepted",
                                              self.peek_event().start_mark)
        return super().compose_node(parent, index)


def _strict_mapping(loader, node):
    out = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=True)
        if key in out:
            raise yaml.constructor.ConstructorError(None, None, f"duplicate key {key!r}",
                                                    key_node.start_mark)
        out[key] = loader.construct_object(value_node, deep=True)
    return out


_StrictLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _strict_mapping)


def _json_pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"duplicate key {key!r}")
        out[key] = value
    return out


def _no_constant(name):
    raise ValueError(f"{name} is not a JSON number Ossie accepts")


def parse(text):
    """One Ossie document from YAML or JSON text."""
    if isinstance(text, (bytes, bytearray)):
        text = text.decode("utf-8", errors="replace")
    text = str(text or "")
    if not text.strip():
        raise ImportRejected(["the document is empty"])
    if len(text.encode("utf-8")) > MAX_IMPORT_BYTES:
        raise ImportRejected([f"the document is over {MAX_IMPORT_BYTES // 1_000_000} MB"])
    try:
        if text.lstrip().startswith("{"):
            doc = json.loads(text, object_pairs_hook=_json_pairs, parse_constant=_no_constant)
        else:
            doc = yaml.load(text, Loader=_StrictLoader)  # noqa: S506 (a SafeLoader)
    except (TypeError, ValueError, yaml.YAMLError) as exc:
        raise ImportRejected([f"not valid YAML or JSON: {' '.join(str(exc).split())[:300]}"])
    if not isinstance(doc, dict):
        raise ImportRejected(["an Ossie document is a mapping at the top level"])
    try:
        json.dumps(doc, allow_nan=False)
    except (TypeError, ValueError):
        raise ImportRejected([
            "the document holds a value JSON cannot represent: an unquoted YAML date or "
            "timestamp, or a number that is not finite. Quote it."])
    return doc


def _parts(ref):
    """`db.schema.table` as its name parts, or None when it is not a plain
    dotted name (a query, say)."""
    from . import queryguard
    try:
        toks, _cleaned, _spans = queryguard.lex(str(ref))
    except Exception:
        return None
    parts, expect_name = [], True
    for kind, text in toks:
        if expect_name and kind in ("word", "ident"):
            parts.append((text, kind == "ident"))
        elif not expect_name and (kind, text) == ("punct", "."):
            pass
        else:
            return None
        expect_name = not expect_name
    return parts if parts and not expect_name else None


def _match_object(ref, objects, dialect=""):
    """The discovered object a dataset's `source` names: the same name parts
    at the end, interpreted with the connector's identifier rules. A written
    qualifier beyond the catalog name is never discarded. None when nothing
    matches, "ambiguous" when several do."""
    from . import queryguard
    parts = _parts(ref)
    if not parts:
        return None
    hits = []
    for name, obj in objects.items():
        ns = str(obj.get("namespace") or "")
        table = str(name)
        if ns:
            prefix = ns + "."
            if table.startswith(prefix):
                table = table[len(prefix):]
        own = [*ns.split("."), table] if ns else [table]
        if len(parts) > len(own):
            continue
        ok = all(queryguard._canon(queryguard._Ident(p, quoted), dialect)
                 == queryguard._catalog_canon(o, dialect)
                 for (p, quoted), o in zip(parts, own[-len(parts):]))
        if ok:
            hits.append(name)
    if len(hits) > 1:
        return "ambiguous"     # `orders` in two schemas: qualify it in the document
    return hits[0] if hits else None


def _field_column(field, columns, dialect):
    """The column a field exposes when its expression is one column name."""
    from . import queryguard
    expression = field.get("expression") or {}
    sql = expression.get("sql")
    if not sql:
        native = [d for d in expression.get("dialects") or []
                  if d.get("dialect") == ossie_dialect(dialect)]
        sql = native[0]["expression"] if native else None
    parts = _parts(sql) if sql else None
    if not parts:
        return None
    if len(parts) == 2 and parts[0] == ("source", False):
        parts = parts[1:]
    if len(parts) != 1:
        return None
    text, quoted = parts[0]
    return columns.get(queryguard._canon(queryguard._Ident(text, quoted), dialect))


def _synonyms(ai):
    if isinstance(ai, dict):
        return [str(s) for s in ai.get("synonyms") or [] if str(s).strip()][:50]
    return []


def _studio_ext(item):
    for ext in item.get("nonportable_extensions") or []:
        if ext.get("vendor_name") == VENDOR and isinstance(ext.get("data"), dict):
            return ext["data"]
    return {}


_STUDIO_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_AGG_WORDS = {"sum": "sum", "avg": "avg", "min": "min", "max": "max", "count": "count",
              "median": "median"}


def _rewrite(fragment, match):
    """A dataset-scoped Ossie expression fragment rewritten for Studio's
    semantic layer, which reads the table itself: a field becomes its column
    (or its expression, in parentheses) and `source.column` the column.
    Returns (sql, None) or (None, why)."""
    from . import metametrics, queryguard
    try:
        toks, cleaned, spans = queryguard.lex(fragment)
    except Exception as exc:
        return None, f"its expression does not parse ({exc})"
    fields = match["fields"]
    has_source_field = "source" in fields
    out, at, i = [], 0, 0
    while i < len(toks):
        kind, text = toks[i]
        start, end = spans[i]
        nxt = toks[i + 1] if i + 1 < len(toks) else None
        if kind not in ("word", "ident"):
            i += 1
            continue
        if kind == "word" and text.lower() in ("agg", "metric") and nxt == ("punct", "("):
            return None, f"{text.upper()}() has no form in Studio's semantic layer"
        if nxt == ("punct", "("):
            i += 1
            continue                                    # a function name
        if kind == "word" and text.lower() in metametrics._SQL_WORDS:
            i += 1
            continue
        if nxt == ("punct", "."):
            third = toks[i + 2] if i + 2 < len(toks) else None
            if (kind == "word" and text.lower() == "source" and not has_source_field
                    and third and third[0] in ("word", "ident")):
                column = match["columns"].get(queryguard._canon(
                    queryguard._Ident(third[1], third[0] == "ident"), match["dialect"]))
                if column is None:
                    return None, f"source.{third[1]} is not a column of {match['object']}"
                out += [cleaned[at:start], ident(column)]
                at = spans[i + 2][1]
                i += 3
                continue
            return None, (f"{text}.{third[1] if third else ''} reaches outside its dataset; "
                          "Studio's semantic layer reads one table")
        field = fields.get(text.casefold()) if kind == "word" else next(
            (f for f in fields.values() if f["name"] == text), None)
        if field is None:
            return None, f"{text} is not a field of this dataset"
        replacement = ident(field["column"]) if field["column"] else (
            f"({field['expression_sql']})" if field.get("expression_sql") else None)
        if replacement is None:
            return None, f"field {field['name']} has no portable expression"
        out += [cleaned[at:start], replacement]
        at = end
        i += 1
    out.append(cleaned[at:])
    return "".join(out).strip(), None


def _translate_metric(metric, match):
    """One dataset-scoped Ossie metric as a Studio semantic metric:
    ({name, agg, expr, filter, description, synonyms}, None) or (None, why).
    A metric Studio itself exported comes back exactly as it was."""
    from . import queryguard
    ext = _studio_ext(metric)
    name = ext.get("studio_name") or metric["name"]
    if not _STUDIO_NAME.match(str(name)):
        name = _safe_name(name, "metric")
    base = {"name": name, "description": metric.get("description") or "",
            "synonyms": [s for s in _synonyms(metric.get("ai_context")) if s != name]}
    if ext.get("agg") in _AGG_WORDS.values() or ext.get("agg") == "count_distinct":
        if ext.get("expr"):
            # The model's filter applied to every metric of its table; a
            # proposed metric stands alone, so it carries that condition too.
            conditions = [x for x in (ext.get("model_filter"), ext.get("filter")) if x]
            where = (" AND ".join(f"({x})" for x in conditions) if len(conditions) > 1
                     else conditions[0] if conditions else None)
            return {**base, "agg": ext["agg"], "expr": ext["expr"], "filter": where}, None
    sql = (metric.get("expression") or {}).get("sql")
    if not sql:
        return None, "it has no portable expression"
    try:
        toks, cleaned, spans = queryguard.lex(sql)
    except Exception as exc:
        return None, f"its expression does not parse ({exc})"
    if len(toks) < 3 or toks[0][0] != "word" or toks[1] != ("punct", "("):
        return None, "it is not a single aggregate"
    fn = toks[0][1].lower()
    close = queryguard._skip_parens(toks, 1)
    if close > len(toks) or toks[close - 1] != ("punct", ")"):
        return None, "its parentheses do not balance"
    inner = cleaned[spans[1][1]:spans[close - 1][0]].strip()
    rest, filter_sql = close, None
    if fn == "percentile_cont":
        if inner.replace(" ", "") not in ("0.5", ".5"):
            return None, "only the median (0.5) percentile has a semantic-layer form"
        if [t[1].lower() for t in toks[rest:rest + 2]] != ["within", "group"] \
                or rest + 2 >= len(toks) or toks[rest + 2] != ("punct", "("):
            return None, "PERCENTILE_CONT needs WITHIN GROUP (ORDER BY …)"
        end = queryguard._skip_parens(toks, rest + 2)
        body = toks[rest + 3:end - 1]
        if [t[1].lower() for t in body[:2]] != ["order", "by"]:
            return None, "PERCENTILE_CONT needs WITHIN GROUP (ORDER BY …)"
        fn, inner = "median", cleaned[spans[rest + 5][0]:spans[end - 1][0]].strip()
        rest = end
    if rest < len(toks):
        if [t[1].lower() for t in toks[rest:rest + 1]] != ["filter"] \
                or rest + 2 >= len(toks) or toks[rest + 1] != ("punct", "(") \
                or toks[rest + 2][1].lower() != "where":
            return None, "it is not a single aggregate"
        end = queryguard._skip_parens(toks, rest + 1)
        if end != len(toks):
            return None, "it is not a single aggregate"
        filter_sql = cleaned[spans[rest + 2][1]:spans[end - 1][0]].strip()
    agg = _AGG_WORDS.get(fn)
    if agg is None:
        return None, f"{fn.upper()} has no form in Studio's semantic layer"
    if fn != "median" and close - 1 > 3 and toks[2][0] == "word" \
            and toks[2][1].lower() == "distinct":
        if agg != "count":
            return None, f"{fn.upper()}(DISTINCT …) has no form in Studio's semantic layer"
        agg, inner = "count_distinct", cleaned[spans[3][0]:spans[close - 1][0]].strip()
    if inner == "*":
        if agg != "count":
            return None, "only COUNT takes *"
        expr = "*"
    else:
        expr, why = _rewrite(inner, match)
        if why:
            return None, why
    if filter_sql:
        filter_sql, why = _rewrite(filter_sql, match)
        if why:
            return None, why
    return {**base, "agg": agg, "expr": expr, "filter": filter_sql}, None


def plan(user, source, doc):
    """What importing `doc` into `source` would do, without doing any of it.
    Raises ImportRejected when the document is not valid Ossie or names no
    table of the source."""
    from . import governance, metagraph, queryguard, semantic
    if "semantic_model" in doc and "datasets" not in doc:
        raise ImportRejected([
            "this is an earlier Ossie shape (a semantic_model list). Move one model to the "
            f"document root and set version: {SPEC_VERSION}."])
    errors = validate(doc)
    if errors:
        raise ImportRejected(errors)
    objects = {o["name"]: o for o in metagraph.visible_objects(user, source)}
    if not objects:
        raise ImportRejected([f"{source} has no discovered tables yet; discover it first"])
    dialect = _dialect(source)
    problems, matches, datasets = [], {}, []
    for ds in doc["datasets"]:
        obj = _match_object(ds["source"], objects, dialect)
        if obj in (None, "ambiguous"):
            problems.append(f"dataset {ds['name']}: {ds['source']} "
                            + ("matches several tables" if obj else
                               f"is not a table or view of {source}"))
            continue
        visible_columns = governance.governed_schema(
            source, obj, objects[obj].get("columns") or [])
        columns = {}
        for col in visible_columns:
            name = str(col["name"])
            canonical = queryguard._catalog_canon(name, dialect)
            if canonical in columns and columns[canonical] != name:
                # A connector that reports two columns with the same engine
                # identity cannot bind either one safely.
                columns[canonical] = None
            elif canonical not in columns:
                columns[canonical] = name
        fields = {}
        for f in ds.get("fields") or []:
            column = _field_column(f, columns, dialect)
            fields[f["name"].casefold()] = {
                "name": f["name"], "column": column,
                "expression_sql": (f.get("expression") or {}).get("sql"),
                "description": f.get("description"),
                "synonyms": _synonyms(f.get("ai_context"))}
        matches[ds["name"].casefold()] = {"dataset": ds, "object": obj, "fields": fields,
                                          "columns": columns, "dialect": dialect}
        datasets.append({"dataset": ds["name"], "object": obj,
                         "fields": sum(1 for f in fields.values() if f["column"]),
                         "computed": sum(1 for f in fields.values() if not f["column"])})
    if not matches:
        raise ImportRejected(problems or [f"no dataset names a table of {source}"])

    relationships = []
    for r in doc.get("relationships") or []:
        a, b = matches.get(r["from"].casefold()), matches.get(r["to"].casefold())
        if a is None or b is None:
            problems.append(f"relationship {r['name']}: its datasets did not both match")
            continue
        fc = [(a["fields"].get(c.casefold()) or {}).get("column") for c in r["from_columns"]]
        tc = [(b["fields"].get(c.casefold()) or {}).get("column") for c in r["to_columns"]]
        if None in fc or None in tc:
            problems.append(f"relationship {r['name']}: a key field is computed, not a column")
            continue
        relationships.append({"name": r["name"], "from": a["object"], "from_columns": fc,
                              "to": b["object"], "to_columns": tc})

    notes = {"objects": {}, "columns": {}}
    for m in matches.values():
        ds = m["dataset"]
        if ds.get("description") or _synonyms(ds.get("ai_context")):
            notes["objects"][m["object"]] = {"description": ds.get("description"),
                                             "synonyms": _synonyms(ds.get("ai_context"))}
        for f in m["fields"].values():
            if f["column"] and (f["description"] or f["synonyms"]):
                notes["columns"][f"{m['object']}\u0000{f['column']}"] = {
                    "description": f["description"], "synonyms": f["synonyms"]}

    proposal, translated, untranslated = [], [], []
    for m in matches.values():
        metrics = []
        for metric in m["dataset"].get("metrics") or []:
            studio, why = _translate_metric(metric, m)
            if why:
                untranslated.append({"metric": f"{m['dataset']['name']}.{metric['name']}",
                                     "reason": why})
                continue
            entry = {"name": studio["name"], "agg": studio["agg"], "expr": studio["expr"]}
            if studio.get("filter"):
                entry["filter"] = studio["filter"]
            if studio.get("description"):
                entry["description"] = studio["description"]
            if studio.get("synonyms"):
                entry["synonyms"] = studio["synonyms"]
            metrics.append(entry)
            translated.append(f"{m['object']}.{studio['name']}")
        if metrics:
            proposal.append({"source": source, "table": m["object"], "metrics": metrics})
    for metric in doc.get("metrics") or []:
        untranslated.append({"metric": metric["name"],
                             "reason": "a model-scoped metric spans datasets; Studio's "
                                       "semantic layer defines metrics on one table"})
    semantic_yaml, semantic_errors = None, []
    if proposal:
        semantic_yaml = yaml.safe_dump({"models": proposal}, sort_keys=False,
                                       allow_unicode=True, width=100)
        ok, semantic_errors, _doc = semantic.validate(semantic_yaml)
        if ok:
            semantic_errors = []
    return {"source": source, "model": doc["name"], "datasets": datasets,
            "relationships": relationships, "notes": notes,
            "metrics": translated, "untranslated": untranslated,
            "semantic_yaml": semantic_yaml, "semantic_errors": semantic_errors,
            "problems": problems}


def apply(user, source, doc):
    """Import `doc` into `source`: record it (replacing an earlier import of
    the same model) and recompute the source's relationships with it."""
    from . import metagraph
    result = plan(user, source, doc)
    if result["problems"]:
        raise ImportRejected(result["problems"])
    resolved = {"relationships": result["relationships"], **result["notes"]}
    now = time.time()
    with db.connect() as c:
        row = c.execute("SELECT id FROM meta_ossie_imports WHERE source=? AND model=?",
                        (source, doc["name"])).fetchone()
        import_id = row["id"] if row else f"ossie-{uuid.uuid4().hex[:16]}"
        c.execute("DELETE FROM meta_ossie_imports WHERE source=? AND model=?",
                  (source, doc["name"]))
        c.execute("INSERT INTO meta_ossie_imports (id, source, model, document, resolved, "
                  "applied_by, applied_at) VALUES (?,?,?,?,?,?,?)",
                  (import_id, source, doc["name"], json.dumps(doc, ensure_ascii=False),
                   json.dumps(resolved, ensure_ascii=False), user["id"], now))
        c.commit()
    # Relationships, metric baselines, the Neo4j mirror and the search index,
    # recomputed from the record with the import in it.
    metagraph.refresh_now(source)
    return {**result, "id": import_id, "applied_at": now}


def remove(source, import_id):
    from . import metagraph
    with db.connect() as c:
        cur = c.execute("DELETE FROM meta_ossie_imports WHERE id=? AND source=?",
                        (import_id, source))
        c.commit()
    if not getattr(cur, "rowcount", 0):
        return False
    if source in metagraph._live_sources():
        metagraph.refresh_now(source)
    return True


# ── API ──────────────────────────────────────────────────────────────────

class ImportIn(BaseModel):
    source: str
    document: str


def _download(text_or_bytes, filename, media_type):
    body = text_or_bytes.encode("utf-8") if isinstance(text_or_bytes, str) else text_or_bytes
    return Response(content=body, media_type=media_type,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


def _format(fmt):
    fmt = (fmt or "yaml").lower()
    if fmt not in ("yaml", "json"):
        raise HTTPException(400, "format must be yaml or json")
    return fmt, ("application/json" if fmt == "json" else "application/yaml")


def _admin(user):
    if user["role"] != "admin":
        raise HTTPException(403, "Only administrators can import Ossie models")


@router.get("/sources/{source}")
def export_source(source: str, format: str = "yaml", user=Depends(current_user)):
    """One source's Ossie semantic model, as this user may see it."""
    from . import metagraph
    metagraph._visible_source(user, source)
    fmt, media = _format(format)
    try:
        model = semantic_model(user, source)
    except NothingToExport as exc:
        raise HTTPException(409, str(exc))
    db.log_activity(user, "ossie_export", source=source, prompt=f"semantic model ({fmt})")
    return _download(dump(model["document"], fmt),
                     f"{_filename(source)}.semantic_model.{fmt}", media)


@router.get("/ontology")
def export_ontology(format: str = "yaml", user=Depends(current_user)):
    """The canonical entities as an Ossie ontology."""
    fmt, media = _format(format)
    doc = ontology(user, all_models(user))
    if doc is None:
        raise HTTPException(409, "No entity has a verified key you may read")
    db.log_activity(user, "ossie_export", prompt=f"ontology ({fmt})")
    return _download(dump(doc, fmt), f"{ONTOLOGY_NAME}.ontology.{fmt}", media)


@router.get("/mappings/{source}")
def export_mapping(source: str, format: str = "yaml", user=Depends(current_user)):
    """How one source's semantic model populates the entity ontology."""
    from . import metagraph
    metagraph._visible_source(user, source)
    fmt, media = _format(format)
    doc = mapping(user, source, all_models(user))
    if doc is None:
        raise HTTPException(409, f"No column of {source} is a verified entity key")
    db.log_activity(user, "ossie_export", source=source, prompt=f"mapping ({fmt})")
    return _download(dump(doc, fmt), f"{_filename(source)}.mapping.{fmt}", media)


@router.get("/export")
def export_all(user=Depends(current_user)):
    """Every source's semantic model, the entity ontology and its mappings,
    one document per file, in a zip."""
    try:
        data, sources = bundle(user)
    except NothingToExport as exc:
        raise HTTPException(409, str(exc))
    db.log_activity(user, "ossie_export", prompt=f"bundle of {len(sources)} source(s)")
    return _download(data, "studio-ossie.zip", "application/zip")


def _import_target(user, body):
    from . import metagraph
    _admin(user)
    metagraph._visible_source(user, body.source)
    try:
        return parse(body.document)
    except ImportRejected as exc:
        raise HTTPException(400, {"message": str(exc), "errors": exc.errors})


@router.post("/import/preview")
def preview_import(body: ImportIn, user=Depends(current_user)):
    """What an import would add, changing nothing."""
    doc = _import_target(user, body)
    try:
        return plan(user, body.source, doc)
    except ImportRejected as exc:
        raise HTTPException(400, {"message": str(exc), "errors": exc.errors})


@router.post("/import")
def apply_import(body: ImportIn, user=Depends(current_user)):
    """Import an Ossie semantic model into a source's graph."""
    doc = _import_target(user, body)
    try:
        result = apply(user, body.source, doc)
    except ImportRejected as exc:
        raise HTTPException(400, {"message": str(exc), "errors": exc.errors})
    db.log_activity(user, "ossie_import", source=body.source,
                    prompt=f"{doc['name']}: {len(result['relationships'])} relationship(s)")
    return result


@router.get("/imports")
def list_imports(user=Depends(current_user)):
    from . import metagraph
    _admin(user)
    out = []
    live = set(metagraph._live_sources())
    for row in ossie_store.all_imports():
        resolved = row["resolved"]
        out.append({"id": row["id"], "source": row["source"], "model": row["model"],
                    "connected": row["source"] in live, "applied_at": row["applied_at"],
                    "relationships": len(resolved.get("relationships") or []),
                    "notes": len(resolved.get("objects") or {})
                    + len(resolved.get("columns") or {})})
    return {"imports": out}


@router.delete("/imports/{import_id}")
def delete_import(import_id: str, user=Depends(current_user)):
    _admin(user)
    with db.connect() as c:
        row = c.execute("SELECT source, model FROM meta_ossie_imports WHERE id=?",
                        (import_id,)).fetchone()
    if row is None or not remove(row["source"], import_id):
        raise HTTPException(404, "Not found")
    db.log_activity(user, "ossie_import_removed", source=row["source"], prompt=row["model"])
    return {"id": import_id, "removed": True}
