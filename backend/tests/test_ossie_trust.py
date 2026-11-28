"""Imported Ossie relationships must not become trusted joins by assertion alone."""

from app import metarelations


OBJECTS = {
    "line_items": {"kind": "table", "columns": [
        {"name": "join_token", "type": "INTEGER"}]},
    "orders": {"kind": "table", "columns": [
        {"name": "id", "type": "INTEGER"}, {"name": "store_id", "type": "INTEGER"}]},
}
IMPORTED = [{"from": "line_items", "from_columns": ["join_token"],
             "to": "orders", "to_columns": ["id"], "model": "retail"}]
EDGE = ("join", "line_items", ("join_token",), "orders", ("id",), True)


def test_imported_edge_without_catalog_key_is_not_trusted_or_routable():
    edge = metarelations.build(OBJECTS, imported=IMPORTED)[EDGE]
    assert edge["state"] == "inferred"
    assert edge["confidence"] < 0.6
    assert edge["evidence"][0]["type"] == "ossie_relationship_unverified"
    visible = [{"kind": "join", "from_object": "line_items", "to_object": "orders",
                "state": edge["state"], "confidence": edge["confidence"]}]
    assert metarelations.join_path(visible, ["line_items", "orders"])[0] == []


def test_imported_edge_to_catalog_primary_key_is_trusted():
    edge = metarelations.build(
        OBJECTS, constraints={"primary_keys": {"orders": ["id"]}},
        imported=IMPORTED)[EDGE]
    assert edge["state"] == "declared"
    assert edge["confidence"] == 1.0
    assert edge["evidence"][0]["type"] == "ossie_relationship"


def test_imported_edge_to_nonunique_column_stays_unverified():
    edge_key = ("join", "line_items", ("join_token",), "orders", ("store_id",), True)
    rel = [{**IMPORTED[0], "to_columns": ["store_id"]}]
    edge = metarelations.build(
        OBJECTS, constraints={"primary_keys": {"orders": ["id"]}},
        imported=rel)[edge_key]
    assert edge["state"] == "inferred"
    assert edge["confidence"] < 0.6


def test_imported_edge_to_catalog_unique_key_is_trusted():
    edge = metarelations.build(
        OBJECTS, constraints={"unique_keys": {"orders": [["id"]]}},
        imported=IMPORTED)[EDGE]
    assert edge["state"] == "declared"


def test_imported_edge_keeps_exact_case_sensitive_catalog_column():
    objects = {**OBJECTS, "orders": {"kind": "table", "columns": [
        {"name": "id", "type": "INTEGER"}, {"name": "Id", "type": "INTEGER"}]}}
    exact = [{**IMPORTED[0], "to_columns": ["Id"]}]
    edge_key = ("join", "line_items", ("join_token",), "orders", ("Id",), True)
    rels = metarelations.build(
        objects, constraints={"primary_keys": {"orders": ["Id"]}}, imported=exact)
    assert rels[edge_key]["state"] == "declared"
    ambiguous = [{**IMPORTED[0], "to_columns": ["ID"]}]
    rels = metarelations.build(objects, imported=ambiguous)
    assert edge_key not in rels


def test_imported_edge_cannot_borrow_key_from_differently_cased_column():
    objects = {**OBJECTS, "orders": {"kind": "table", "columns": [
        {"name": "id", "type": "INTEGER"}, {"name": "Id", "type": "INTEGER"}]}}
    for constraints in ({"primary_keys": {"orders": ["Id"]}},
                        {"unique_keys": {"orders": [["Id"]]}}):
        edge = metarelations.build(objects, constraints=constraints,
                                   imported=IMPORTED)[EDGE]
        assert edge["state"] == "inferred"
        assert edge["confidence"] < 0.6
        assert edge["evidence"][0]["type"] == "ossie_relationship_unverified"
