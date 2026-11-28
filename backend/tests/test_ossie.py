"""Apache Ossie interchange for the metadata knowledge graph (app/ossie.py).

Two real SQLite sources, discovered the way any connector is:
- `shop`: customers (keyed by id, with a denied email column), orders (a
  declared foreign key to customers), order_notes (hidden from analysts) and
  a view joining orders to customers;
- `ledger`: payments carrying customer_id, so Customer spans both sources.

Every exported document is checked against the vendored Ossie JSON Schemas.
"""
import importlib
import io
import json
import sqlite3
import time
import types
import zipfile

import pytest
import yaml
from fastapi import HTTPException

from app.connectors.base import Connector

ADMIN = {"id": "u-admin", "email": "admin@studio.test", "role": "admin", "name": "Admin"}
ANALYST = {"id": "u-analyst", "email": "analyst@studio.test", "role": "analyst", "name": "Ana"}
VIEWER = {"id": "u-viewer", "email": "viewer@studio.test", "role": "viewer", "name": "Vi"}

SHOP = [
    "CREATE TABLE customers (id INTEGER PRIMARY KEY, email TEXT, segment TEXT, "
    "signup_date DATE)",
    "CREATE TABLE orders (order_id INTEGER PRIMARY KEY, customer_id INTEGER "
    "REFERENCES customers(id), amount REAL, status TEXT, ordered_at TIMESTAMP, "
    "quantity INTEGER)",
    "CREATE TABLE order_notes (order_id INTEGER, note TEXT)",
    "CREATE VIEW v_paid AS SELECT o.order_id, c.segment, o.amount FROM orders o "
    "JOIN customers c ON o.customer_id = c.id WHERE o.status = 'paid'",
]
LEDGER = ["CREATE TABLE payments (payment_id INTEGER PRIMARY KEY, customer_id INTEGER, "
          "paid REAL)"]

POLICY = """version: 1
roles:
  admin: { sources: "*" }
  analyst: { sources: { shop: [customers, orders, v_paid], ledger: "*" } }
  viewer: { sources: { ledger: "*" } }
compliance:
  shop:
    customers:
      deny_columns: [email]
"""

SEMANTIC = """models:
  - source: shop
    table: orders
    filter: "status <> 'test'"
    metrics:
      - name: revenue
        agg: sum
        expr: amount
        filter: "status = 'paid'"
        synonyms: [sales, turnover]
        description: Paid order value
        certified: true
        owner: finance@shop.test
      - name: order_count
        agg: count
        expr: "*"
      - name: buyers
        agg: count_distinct
        expr: customer_id
      - name: quantity
        agg: sum
        expr: quantity
      - name: typical_amount
        agg: median
        expr: amount
    dimensions:
      - name: status
        expr: status
        synonyms: [state]
      - name: month
        expr: ordered_at
        grain: month
  - source: shop
    table: customers
    metrics:
      - name: customer_count
        agg: count
        expr: "*"
      - name: emails
        agg: count_distinct
        expr: email
"""


class SqliteSource(Connector):
    dialect = "sqlite"

    def __init__(self, name, path):
        self.name, self.path = name, path

    def configured(self):
        return True

    def _kinds(self):
        with sqlite3.connect(self.path) as c:
            return dict(c.execute("SELECT name, type FROM sqlite_master WHERE type IN "
                                  "('table', 'view') ORDER BY name").fetchall())

    def list_tables(self):
        return sorted(self._kinds())

    def get_schema(self, table):
        with sqlite3.connect(self.path) as c:
            return [{"name": r[1], "type": r[2]}
                    for r in c.execute(f'PRAGMA table_info("{table}")')]

    def describe_relations(self):
        kinds = self._kinds()
        return {t: {"kind": kinds[t], "namespace": None, "columns": self.get_schema(t)}
                for t in self.list_tables()}

    def describe_constraints(self):
        pks, fks = {}, []
        with sqlite3.connect(self.path) as c:
            for t, kind in self._kinds().items():
                if kind != "table":
                    continue
                info = list(c.execute(f'PRAGMA table_info("{t}")'))
                cols = [r[1] for r in sorted(info, key=lambda r: r[5]) if r[5]]
                if cols:
                    pks[t] = cols
                for r in c.execute(f'PRAGMA foreign_key_list("{t}")'):
                    fks.append({"name": f"fk_{t}_{r[3]}", "from": t, "from_columns": [r[3]],
                                "to": r[2], "to_columns": [r[4]]})
        return {"primary_keys": pks, "foreign_keys": fks}

    def view_definitions(self):
        with sqlite3.connect(self.path) as c:
            return {n: sql.split(" AS ", 1)[1] for n, sql in c.execute(
                "SELECT name, sql FROM sqlite_master WHERE type='view'")}

    def run_query(self, sql):
        with sqlite3.connect(self.path) as c:
            cur = c.execute(sql)
            return [d[0] for d in cur.description], [list(r) for r in cur.fetchall()]


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_DB_PATH", str(tmp_path / "ossie.db"))
    monkeypatch.setenv("STUDIO_SECRET", "ossie-secret")
    for k in ("METAGRAPH_NEO4J_URI", "METAGRAPH_NEO4J_USER", "METAGRAPH_NEO4J_PASSWORD",
              "NEO4J_URI", "NEO4J_DATABASE", "STUDIO_METAGRAPH_TENANT", "HARRIER_EMBED_URL"):
        monkeypatch.delenv(k, raising=False)
    from app import db as _db
    importlib.reload(_db)
    from app import (connections, connectors, governance, jobs, metaentities, metaground,
                     metagraph, metarelations, ossie, queries, semantic)
    from app.connectors import demo
    _db.init_db()
    for module in (jobs, metagraph, connections, queries, governance, semantic):
        module.init_tables()
    monkeypatch.setattr(demo, "WAREHOUSE_PATH", str(tmp_path / "demo_warehouse.db"))
    for name, ddl in (("shop", SHOP), ("ledger", LEDGER)):
        with sqlite3.connect(tmp_path / f"{name}.db") as c:
            for statement in ddl:
                c.execute(statement)
        monkeypatch.setitem(connectors._REGISTRY, name,
                            SqliteSource(name, str(tmp_path / f"{name}.db")))
    governance._set(POLICY, "test")
    with _db.connect() as c:
        for u in (ADMIN, ANALYST, VIEWER):
            c.execute("INSERT INTO users (id, email, password_hash, name, role, verified, "
                      "created_at) VALUES (?,?,?,?,?,1,?)",
                      (u["id"], u["email"], _db.UNUSABLE_PASSWORD_HASH, u["name"], u["role"],
                       time.time()))
        c.commit()
    handler = jobs.handlers()["metagraph_discover"]
    for source in ("shop", "ledger"):
        handler({"source": source, "trigger": "test"}, None)
    metagraph.tick_once()                                   # proposes the entities
    semantic.apply_yaml(semantic.YamlIn(yaml=SEMANTIC), user=ADMIN)
    yield types.SimpleNamespace(db=_db, mg=metagraph, me=metaentities, mr=metarelations,
                                mgr=metaground, ossie=ossie, semantic=semantic, mp=monkeypatch)
    governance._STATE.update(doc=None, yaml="", source=None)
    semantic._STATE.update(doc=None, yaml="", source=None)


def model(env, user, source="shop"):
    return env.ossie.semantic_model(user, source)["document"]


def dataset(doc, name):
    return next(d for d in doc["datasets"] if d["name"] == name)


def field(ds, name):
    return next(f for f in ds["fields"] if f["name"] == name)


def metric(ds, name):
    return next(m for m in ds.get("metrics") or [] if m["name"] == name)


def studio(item):
    return next(e["data"] for e in item["nonportable_extensions"] if e["vendor_name"] == "STUDIO")


# ── Types and names ──────────────────────────────────────────────────────

@pytest.mark.parametrize("sql_type,dialect,expected", [
    ("integer", "postgres", "Integer"), ("BIGINT UNSIGNED", "mysql", "Integer"),
    ("INT64", "bigquery", "Integer"), ("NUMBER(38,0)", "snowflake", "Integer"),
    ("NUMBER", "snowflake", "Integer"), ("NUMBER(10)", "oracle", "Integer"),
    ("NUMBER", "oracle", "Decimal"), ("numeric(12,2)", "postgres", "Decimal"),
    ("numeric", "postgres", "Decimal"), ("decimal(10,2)", "databricks", "Decimal"),
    ("double precision", "postgres", "Float"), ("REAL", "sqlite", "Float"),
    ("FLOAT64", "bigquery", "Float"), ("character varying(255)", "postgres", "String"),
    ("VARCHAR(16777216)", "snowflake", "String"), ("string", "databricks", "String"),
    ("uuid", "postgres", "String"), ("enum('a','b')", "mysql", "String"),
    ("boolean", "postgres", "Boolean"), ("bit", "mssql", "Boolean"),
    ("bit(8)", "postgres", "Opaque"), ("date", "postgres", "Date"),
    ("DATE", "oracle", "DateTime"), ("time without time zone", "postgres", "Time"),
    ("time with time zone", "postgres", "Opaque"),
    ("timestamp without time zone", "postgres", "DateTime"),
    ("timestamp with time zone", "postgres", "DateTimeTz"),
    ("timestamptz", "postgres", "DateTimeTz"), ("timestamp", "postgres", "DateTime"),
    ("timestamp", "databricks", "DateTimeTz"), ("timestamp_ntz", "databricks", "DateTime"),
    ("TIMESTAMP_NTZ(9)", "snowflake", "DateTime"), ("TIMESTAMP_LTZ(9)", "snowflake", "DateTimeTz"),
    ("TIMESTAMP", "bigquery", "DateTimeTz"), ("DATETIME", "bigquery", "DateTime"),
    ("datetimeoffset(7)", "mssql", "DateTimeTz"), ("timestamp", "mssql", "Opaque"),
    ("timestamp", "cql", "DateTimeTz"), ("DateTime", "cypher", "DateTimeTz"),
    ("LocalDateTime", "cypher", "DateTime"), ("timestamp[us, tz=UTC]", "", "DateTimeTz"),
    ("jsonb", "postgres", "Opaque"), ("integer[]", "postgres", "Opaque"),
    ("array<string>", "databricks", "Opaque"), ("VARIANT", "snowflake", "Opaque"),
    ("bytea", "postgres", "Opaque"), ("GEOGRAPHY", "bigquery", "Opaque"),
    ("", "postgres", None), ("mystery_type", "postgres", None),
])
def test_physical_types_map_to_ossie_types_per_dialect(sql_type, dialect, expected):
    from app import ossie
    assert ossie.datatype(sql_type, dialect) == expected


def test_identifiers_stay_bare_only_when_regular():
    from app import ossie
    assert ossie.ident("order_id") == "order_id"
    assert ossie.ident("ORDER_ID") == "ORDER_ID"
    assert ossie.ident("UnitPrice") == '"UnitPrice"'          # mixed case: exact match
    assert ossie.ident("Unit Price") == '"Unit Price"'
    assert ossie.ident('say "hi"') == '"say ""hi"""'
    assert ossie.ident("date") == '"date"'                    # a reserved word
    assert ossie.ossie_dialect("postgres") == "POSTGRES"
    assert ossie.ossie_dialect("sqlite") == "SQLITE"
    assert ossie.portable("SUM(amount) FILTER (WHERE status = 'paid')")
    assert not ossie.portable("amount::numeric")
    assert not ossie.portable("`amount` + 1")
    assert not ossie.portable("TRY_TO_NUMBER(amount)")
    assert not ossie.portable("SELECT amount FROM orders")
    assert ossie._expression("SUM(amount)", "SUM(amount)", "snowflake") == {
        "sql": "SUM(amount)", "dialects": [{"dialect": "SNOWFLAKE", "expression": "SUM(amount)"}]}
    assert ossie._expression("TRY_TO_NUMBER(amount)", "TRY_TO_NUMBER(amount)",
                             "snowflake") == {"dialects": [{"dialect": "SNOWFLAKE",
                                                               "expression": "TRY_TO_NUMBER(amount)"}]}


def test_names_qualify_and_match_whatever_the_connector_reports():
    from app import ossie
    pg = {"orders": {"name": "orders", "namespace": "public"},
          "customers": {"name": "customers", "namespace": "public"}}
    dbx = {"main.sales.orders": {"name": "main.sales.orders", "namespace": "main.sales"},
           "main.finance.orders": {"name": "main.finance.orders", "namespace": "main.finance"}}
    assert ossie._physical(pg["orders"]) == "public.orders"
    assert ossie._physical(dbx["main.sales.orders"]) == "main.sales.orders"
    assert ossie._physical({"name": "Order Items", "namespace": "Sales"}) == '"Sales"."Order Items"'
    assert ossie._physical({"name": "events", "namespace": None}) == "events"
    assert ossie._match_object("analytics.public.orders", pg, "postgres") is None
    assert ossie._match_object("other_db.public.orders", pg, "postgres") is None
    assert ossie._match_object("PUBLIC.ORDERS", pg) == "orders"
    assert ossie._match_object('"PUBLIC".orders', pg, "postgres") is None
    assert ossie._match_object("orders", dbx) == "ambiguous"
    assert ossie._match_object("sales.orders", dbx) == "main.sales.orders"
    assert ossie._match_object("SELECT * FROM orders", pg) is None
    assert ossie._physical({"name": "public.Order.Items", "namespace": "public"}) == \
        'public."Order.Items"'
    assert ossie._match_object('public."Order.Items"', {
        "public.Order.Items": {"namespace": "public"}}, "postgres") == "public.Order.Items"


def test_import_identity_respects_engine_case_rules():
    from app import ossie, queryguard
    pg = {"orders": {"namespace": "public"}, "Orders": {"namespace": "public"}}
    assert ossie._match_object("public.orders", pg, "postgres") == "orders"
    assert ossie._match_object('public."Orders"', pg, "postgres") == "Orders"
    assert ossie._match_object("public.Orders", pg, "postgres") == "orders"
    columns = {queryguard._catalog_canon(name, "postgres"): name for name in ("id", "Id")}
    assert ossie._field_column({"expression": {"sql": "Id"}}, columns, "postgres") == "id"
    assert ossie._field_column({"expression": {"sql": '"Id"'}}, columns, "postgres") == "Id"


# ── Export ───────────────────────────────────────────────────────────────

def test_a_source_exports_as_a_valid_semantic_model(env):
    doc = model(env, ADMIN)
    assert env.ossie.validate(doc) == []
    assert doc["version"] == "0.3.0.dev0" and doc["name"] == "shop"
    assert [d["name"] for d in doc["datasets"]] == ["customers", "order_notes", "orders",
                                                    "v_paid"]
    orders = dataset(doc, "orders")
    assert orders["source"] == "orders" and orders["primary_key"] == ["order_id"]
    assert {f["name"]: f.get("datatype") for f in orders["fields"]
            if f["name"] != "month"} == {
        "order_id": "Integer", "customer_id": "Integer", "amount": "Float",
        "status": "String", "ordered_at": "DateTime", "quantity": "Integer"}
    assert studio(field(orders, "ordered_at")) == {"type": "TIMESTAMP"}
    assert studio(orders)["kind"] == "table"
    assert studio(dataset(doc, "v_paid"))["kind"] == "view"

    # The declared foreign key is a portable Ossie relationship, many → one.
    assert doc["relationships"] == [{
        "name": "orders_customer_id_to_customers", "from": "orders", "to": "customers",
        "from_columns": ["customer_id"], "to_columns": ["id"],
        "nonportable_extensions": doc["relationships"][0]["nonportable_extensions"]}]
    assert studio(doc["relationships"][0])["state"] == "declared"
    ext = studio(doc)
    assert {(x["dataset"], x["reads"]) for x in ext["lineage"]} == {
        ("v_paid", "orders"), ("v_paid", "customers")}
    # A join inferred from names never becomes a portable relationship.
    assert all(j["state"] not in ("declared", "verified", "observed") or not j["directed"]
               for j in ext["unverified_joins"])
    assert ext["source"] == "shop" and ext["dialect"] == "sqlite"
    assert ext["ossie_commit"] == env.ossie.SPEC_COMMIT


def test_non_sql_connector_does_not_export_invented_sql(env):
    from app.connectors import get_connector
    conn = get_connector("shop")
    env.mp.setattr(conn, "ossie_sql_model", False)
    assert env.mg._summary(ADMIN, "shop")["ossie_exportable"] is False
    with pytest.raises(env.ossie.NothingToExport, match="SQL-addressable"):
        env.ossie.semantic_model(ADMIN, "shop")
    with pytest.raises(HTTPException) as exc:
        env.ossie.export_source("shop", user=ADMIN)
    assert exc.value.status_code == 409


def test_partial_snapshot_cannot_claim_a_complete_semantic_model(env):
    actual = env.mg._state
    env.mp.setattr(env.mg, "_state", lambda source: {**actual(source), "status": "partial"})
    with pytest.raises(env.ossie.NothingToExport, match="complete, settled snapshot"):
        env.ossie.semantic_model(ADMIN, "shop")


def test_metrics_carry_the_sql_studio_compiles(env):
    orders = dataset(model(env, ADMIN), "orders")
    revenue = metric(orders, "revenue")
    # The model's filter is folded into the metric's own condition.
    expected_sql = "SUM(CASE WHEN (status <> 'test') AND (status = 'paid') THEN amount ELSE 0 END)"
    assert revenue["expression"] == {"sql": expected_sql,
                                     "dialects": [{"dialect": "SQLITE", "expression": expected_sql}]}
    assert revenue["datatype"] == "Float" and revenue["description"] == "Paid order value"
    assert revenue["ai_context"] == {"instructions": "Certified for answers in Studio.",
                                     "synonyms": ["sales", "turnover"]}
    assert studio(revenue)["certified"] is True
    assert studio(revenue)["owner"] == "finance@shop.test"
    assert metric(orders, "order_count")["expression"]["sql"] == \
        "COUNT(CASE WHEN (status <> 'test') THEN 1 END)"
    assert metric(orders, "order_count")["datatype"] == "Integer"
    assert metric(orders, "buyers")["expression"]["sql"].startswith("COUNT(DISTINCT CASE")
    # SQLite has no median, so only the portable form travels.
    median = metric(orders, "typical_amount")["expression"]
    assert median["sql"].startswith("PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY CASE")
    assert "dialects" not in median
    # A metric named like a column is renamed: fields and metrics share a namespace.
    quantity = metric(orders, "quantity_metric")
    assert studio(quantity)["studio_name"] == "quantity"
    assert "quantity" in quantity["ai_context"]["synonyms"]
    assert field(orders, "quantity")["expression"] == {"sql": "quantity"}

    # A dimension that is a column enriches it; a time grain is its own field,
    # portable DATE_TRUNC plus the SQL SQLite really runs.
    assert field(orders, "status")["ai_context"] == {"synonyms": ["state"]}
    month = field(orders, "month")
    assert month["dimension"] == {"is_time": True}
    assert month["expression"]["sql"] == "DATE_TRUNC('month', ordered_at)"
    assert month["expression"]["dialects"][0]["dialect"] == "SQLITE"
    assert "strftime" in month["expression"]["dialects"][0]["expression"]


def test_an_export_shows_a_role_only_what_it_may_read(env):
    admin = model(env, ADMIN)
    customers = dataset(admin, "customers")
    # A denied column is gone for every role, and so is a metric reading it.
    assert [f["name"] for f in customers["fields"]] == ["id", "segment", "signup_date"]
    assert [m["name"] for m in customers["metrics"]] == ["customer_count"]
    assert "email" not in env.ossie.dump(admin)

    analyst = model(env, ANALYST)
    assert env.ossie.validate(analyst) == []
    assert [d["name"] for d in analyst["datasets"]] == ["customers", "orders", "v_paid"]
    text = env.ossie.dump(analyst)
    assert "order_notes" not in text and "note" not in text and "email" not in text

    with pytest.raises(HTTPException) as e:
        env.ossie.export_source("shop", user=VIEWER)
    assert e.value.status_code == 404


def test_export_endpoints_download_yaml_json_and_a_bundle(env):
    response = env.ossie.export_source("shop", "yaml", user=ANALYST)
    assert response.media_type == "application/yaml"
    assert response.headers["content-disposition"] == \
        'attachment; filename="shop.semantic_model.yaml"'
    assert env.ossie.validate(yaml.safe_load(response.body)) == []
    as_json = json.loads(env.ossie.export_source("shop", "json", user=ANALYST).body)
    assert as_json["name"] == "shop"
    with pytest.raises(HTTPException) as e:
        env.ossie.export_source("shop", "xml", user=ANALYST)
    assert e.value.status_code == 400

    with env.db.connect() as c:
        actions = [r["action"] for r in c.execute("SELECT action FROM audit_log").fetchall()]
    assert actions.count("ossie_export") == 2

    bundle = env.ossie.export_all(user=ANALYST)
    names = zipfile.ZipFile(io.BytesIO(bundle.body)).namelist()
    assert sorted(names) == ["ledger.semantic_model.yaml", "shop.semantic_model.yaml"]
    for name in names:
        doc = yaml.safe_load(zipfile.ZipFile(io.BytesIO(bundle.body)).read(name))
        assert env.ossie.validate(doc) == []


# ── The entities as an ontology ──────────────────────────────────────────

def _verify_customer(env):
    ent = next(e for e in env.mg.list_entities(user=ADMIN)["entities"] if e["name"] == "Customer")
    for m in ent["members"]:
        env.mg.review_entity_member(m["id"], {"decision": "verified"}, user=ADMIN)
    return ent


def test_verified_entities_export_as_an_ontology_with_a_mapping_per_source(env):
    # A proposal joins nothing, and is exported as nothing.
    with pytest.raises(HTTPException) as e:
        env.ossie.export_ontology(user=ADMIN)
    assert e.value.status_code == 409
    _verify_customer(env)

    models = env.ossie.all_models(ADMIN)
    onto = env.ossie.ontology(ADMIN, models)
    assert env.ossie.validate(onto, "ontology") == []
    concepts = {c["concept"]: c for c in onto["ontology"]}
    assert concepts["CustomerKey"] == {
        "concept": "CustomerKey", "type": "ValueType", "extends": ["Integer"],
        "description": "The key that identifies a Customer across sources."}
    assert concepts["Customer"]["identify_by"] == ["key"]
    assert concepts["Customer"]["relationships"][0]["roles"] == [{"concept": "CustomerKey"}]

    shop = env.ossie.mapping(ADMIN, "shop", models)
    assert env.ossie.validate(shop, "mapping") == []
    assert shop["semantic_model_ref"] == {"name": "shop", "iri": "./shop.semantic_model.yaml"}
    expressions = sorted(r["expression"] for m in shop["concept_mappings"][0]["object_mappings"]
                         for r in m["referent_mappings"])
    assert expressions == ["customers.id", "orders.customer_id"]
    ledger = env.ossie.mapping(ADMIN, "ledger", models)
    assert ledger["concept_mappings"][0]["object_mappings"][0]["referent_mappings"][0][
        "expression"] == "payments.customer_id"

    # A role that reads only the ledger learns nothing of the shop's members.
    viewer_models = env.ossie.all_models(VIEWER)
    assert sorted(viewer_models) == ["ledger"]
    assert env.ossie.mapping(VIEWER, "shop", viewer_models) is None
    assert "shop" not in env.ossie.dump(env.ossie.ontology(VIEWER, viewer_models))

    names = zipfile.ZipFile(io.BytesIO(env.ossie.export_all(user=ADMIN).body)).namelist()
    assert {"studio_entities.ontology.yaml", "shop.mapping.yaml",
            "ledger.mapping.yaml"} <= set(names)


# ── Import ───────────────────────────────────────────────────────────────

FROM_DBT = """
version: 0.3.0.dev0
name: shop_dbt
datasets:
  - name: orders
    source: analytics.main.orders
    description: Every order placed in the shop
    ai_context:
      synonyms: [purchases]
    fields:
      - name: order_id
        expression: { sql: order_id }
      - name: buyer
        expression: { sql: customer_id }
      - name: amount
        expression: { sql: amount }
        description: Order total in USD
      - name: status
        expression: { sql: status }
      - name: amount_usd
        expression: { sql: amount * 1.0 }
    metrics:
      - name: net_revenue
        expression: { sql: "SUM(amount) FILTER (WHERE status = 'paid')" }
        ai_context: { synonyms: [net sales] }
      - name: distinct_buyers
        expression: { sql: COUNT(DISTINCT buyer) }
      - name: big_orders
        expression: { sql: COUNT(*) FILTER (WHERE amount_usd > 100) }
      - name: src_quantity
        expression: { sql: SUM(source.quantity) }
      - name: ratio
        expression: { sql: SUM(amount) / COUNT(*) }
  - name: order_notes
    source: order_notes
    fields:
      - name: order_id
        expression: { sql: order_id }
  - name: ghost
    source: public.nowhere
    fields:
      - name: id
        expression: { sql: id }
relationships:
  - name: notes_to_orders
    from: order_notes
    to: orders
    from_columns: [order_id]
    to_columns: [order_id]
metrics:
  - name: revenue_per_note
    expression: { sql: SUM(orders.amount) / COUNT(order_notes.order_id) }
"""

FROM_DBT_LOCAL = FROM_DBT.replace("source: analytics.main.orders", "source: orders")


def _rel(env, source, frm, to):
    return next((r for r in env.mr.current(source, {o["name"] for o in env.mg.visible_objects(
        ADMIN, source, with_columns=False)}) if r["kind"] == "join"
        and r["from_object"] == frm and r["to_object"] == to), None)


def test_an_imported_model_enriches_the_graph(env):
    before = _rel(env, "shop", "order_notes", "orders")
    assert before is None or before["state"] == "inferred"
    preview = env.ossie.preview_import(env.ossie.ImportIn(source="shop", document=FROM_DBT_LOCAL),
                                       user=ADMIN)
    assert [d["object"] for d in preview["datasets"]] == ["orders", "order_notes"]
    assert preview["problems"] == [
        "dataset ghost: public.nowhere is not a table or view of shop"]
    assert preview["relationships"] == [{
        "name": "notes_to_orders", "from": "order_notes", "from_columns": ["order_id"],
        "to": "orders", "to_columns": ["order_id"]}]
    assert _rel(env, "shop", "order_notes", "orders") == before        # nothing applied yet

    # Metrics come back as a semantic-layer proposal, field names resolved.
    proposal = yaml.safe_load(preview["semantic_yaml"])["models"][0]
    assert proposal["table"] == "orders"
    assert {m["name"]: (m["agg"], m["expr"], m.get("filter")) for m in proposal["metrics"]} == {
        "net_revenue": ("sum", "amount", "status = 'paid'"),
        "distinct_buyers": ("count_distinct", "customer_id", None),
        "big_orders": ("count", "*", "(amount * 1.0) > 100"),
        "src_quantity": ("sum", "quantity", None)}
    assert preview["semantic_errors"] == []
    why = {u["metric"]: u["reason"] for u in preview["untranslated"]}
    assert why["orders.ratio"] == "it is not a single aggregate"
    assert "spans datasets" in why["revenue_per_note"]

    with pytest.raises(HTTPException) as e:
        env.ossie.apply_import(env.ossie.ImportIn(source="shop", document=FROM_DBT_LOCAL),
                               user=ADMIN)
    assert e.value.status_code == 400
    assert env.ossie.list_imports(user=ADMIN)["imports"] == []
    complete = env.ossie.parse(FROM_DBT_LOCAL)
    complete["datasets"] = [d for d in complete["datasets"] if d["name"] != "ghost"]
    result = env.ossie.apply_import(env.ossie.ImportIn(
        source="shop", document=env.ossie.dump(complete)), user=ADMIN)
    rel = _rel(env, "shop", "order_notes", "orders")
    assert rel["state"] == "declared"
    assert "declared in the Ossie model shop_dbt" in [e["label"] for e in rel["evidence"]]
    # The semantic layer is untouched until an administrator applies the proposal.
    assert "net_revenue" not in env.semantic.current_yaml()

    # Descriptions fill gaps; synonyms point grounding at the table.
    orders = dataset(model(env, ADMIN), "orders")
    assert orders["description"] == "Every order placed in the shop"
    assert orders["ai_context"] == {"synonyms": ["purchases"]}
    assert field(orders, "amount")["description"] == "Order total in USD"
    objects = env.mgr._objects("shop", ["orders", "customers"])
    ranked = env.mgr.score("how many purchases last week", objects,
                           env.mgr._synonym_hints("shop", objects))
    assert ranked[0][0] == "orders"

    listed = env.ossie.list_imports(user=ADMIN)["imports"]
    assert [(i["source"], i["model"], i["relationships"]) for i in listed] == [
        ("shop", "shop_dbt", 1)]
    env.ossie.delete_import(result["id"], user=ADMIN)
    after = _rel(env, "shop", "order_notes", "orders")
    assert after is None or after["state"] == "inferred"
    assert "description" not in dataset(model(env, ADMIN), "orders")


def test_import_rejects_foreign_catalog_and_denied_columns(env):
    foreign = env.ossie.parse(FROM_DBT)
    foreign["datasets"] = [d for d in foreign["datasets"] if d["name"] != "ghost"]
    preview = env.ossie.plan(ADMIN, "shop", foreign)
    assert any("analytics.main.orders" in problem for problem in preview["problems"])
    with pytest.raises(env.ossie.ImportRejected):
        env.ossie.apply(ADMIN, "shop", foreign)
    assert env.ossie.list_imports(user=ADMIN)["imports"] == []

    safe = model(env, ADMIN)
    customers = dataset(safe, "customers")
    customers["fields"].append({"name": "exposed_email", "expression": {"sql": "email"},
                                "description": "Private address"})
    preview = env.ossie.plan(ADMIN, "shop", safe)
    assert "customers\u0000email" not in preview["notes"]["columns"]
    assert next(d for d in preview["datasets"] if d["dataset"] == "customers")["computed"] >= 1


def test_disconnected_source_import_remains_manageable(env):
    complete = env.ossie.parse(FROM_DBT_LOCAL)
    complete["datasets"] = [d for d in complete["datasets"] if d["name"] != "ghost"]
    result = env.ossie.apply(ADMIN, "shop", complete)
    env.mp.setattr(env.mg, "_live_sources", lambda: ["ledger"])
    imports = env.ossie.list_imports(user=ADMIN)["imports"]
    assert len(imports) == 1 and imports[0]["connected"] is False
    assert env.ossie.delete_import(result["id"], user=ADMIN)["removed"] is True
    assert env.ossie.list_imports(user=ADMIN)["imports"] == []


def test_studio_reads_its_own_export_back_exactly(env):
    exported = env.ossie.dump(model(env, ADMIN))
    preview = env.ossie.preview_import(env.ossie.ImportIn(source="shop", document=exported),
                                       user=ADMIN)
    assert preview["problems"] == []
    assert {(r["from"], r["to"]) for r in preview["relationships"]} == {("orders", "customers")}
    metrics = {(m["table"], x["name"]): x for m in yaml.safe_load(preview["semantic_yaml"])[
        "models"] for x in m["metrics"]}
    assert metrics[("orders", "revenue")] == {
        "name": "revenue", "agg": "sum", "expr": "amount",
        "filter": "(status <> 'test') AND (status = 'paid')",
        "description": "Paid order value", "synonyms": ["sales", "turnover"]}
    assert metrics[("orders", "quantity")]["expr"] == "quantity"       # its own name again
    assert ("customers", "customer_count") in metrics


def test_only_administrators_import(env):
    with pytest.raises(HTTPException) as e:
        env.ossie.preview_import(env.ossie.ImportIn(source="shop", document=FROM_DBT),
                                 user=ANALYST)
    assert e.value.status_code == 403
    with pytest.raises(HTTPException) as e:
        env.ossie.list_imports(user=ANALYST)
    assert e.value.status_code == 403


@pytest.mark.parametrize("text,needle", [
    ("version: 0.3.0.dev0\nname: a\nname: b\ndatasets: []\n", "duplicate key"),
    ('{"version": "0.3.0.dev0", "name": "a", "name": "b"}', "duplicate key"),
    ("version: 0.3.0.dev0\nname: &n a\ndescription: *n\ndatasets: []\n", "aliases"),
    ('{"version": "0.3.0.dev0", "name": "a", "datasets": [], "x": NaN}', "not valid"),
    ("version: 0.3.0.dev0\nname: a\nnonportable_extensions:\n  - vendor_name: X\n"
     "    data: {when: 2024-01-01}\ndatasets: []\n", "JSON cannot represent"),
    ("- just\n- a list\n", "mapping at the top level"),
    ("", "empty"),
])
def test_unsafe_or_malformed_documents_are_refused(text, needle):
    from app import ossie
    with pytest.raises(ossie.ImportRejected) as e:
        ossie.parse(text)
    assert needle in str(e.value)


def test_invalid_ossie_is_refused_with_its_reasons(env):
    old = "version: 0.1.1\nsemantic_model:\n  - name: x\n    datasets: []\n"
    with pytest.raises(HTTPException) as e:
        env.ossie.preview_import(env.ossie.ImportIn(source="shop", document=old), user=ADMIN)
    assert "earlier Ossie shape" in e.value.detail["message"]
    bad = ("version: 0.3.0.dev0\nname: x\ndatasets:\n  - name: orders\n    source: orders\n"
           "    primary_key: [nope]\n    fields:\n      - name: a\n        expression: {sql: a}\n"
           "      - name: A\n        expression: {sql: a}\n")
    with pytest.raises(HTTPException) as e:
        env.ossie.preview_import(env.ossie.ImportIn(source="shop", document=bad), user=ADMIN)
    errors = e.value.detail["errors"]
    assert "dataset orders: field A declared twice" in errors
    assert "dataset orders: primary_key names nope, which is not a field" in errors
    env.mp.setattr(env.ossie, "MAX_IMPORT_BYTES", 10)
    with pytest.raises(env.ossie.ImportRejected):
        env.ossie.parse("version: 0.3.0.dev0\nname: long enough\n")


def test_an_imported_relationship_needs_both_tables_and_every_column():
    from app import metarelations
    objects = {"a": {"kind": "table", "columns": [{"name": "id", "type": "INTEGER"},
                                                  {"name": "b_id", "type": "INTEGER"}]},
               "b": {"kind": "table", "columns": [{"name": "id", "type": "INTEGER"}]}}
    good = {"from": "a", "from_columns": ["B_ID"], "to": "b", "to_columns": ["id"], "model": "m"}
    rels = metarelations.build(objects, constraints={"primary_keys": {"b": ["id"]}}, imported=[
        good, {**good, "from_columns": ["gone"]}, {**good, "to": "missing"}])
    declared = {k: v for k, v in rels.items() if v["state"] == "declared"}
    assert list(declared) == [("join", "a", ("b_id",), "b", ("id",), True)]
    assert declared[("join", "a", ("b_id",), "b", ("id",), True)]["evidence"][0]["type"] == \
        "ossie_relationship"
