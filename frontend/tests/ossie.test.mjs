// Apache Ossie on the Integrations screen: a source's ⬇ Ossie download once
// it has been discovered, Export and Import in the Connected list, and what
// an import preview says it would add.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createRequire, Module } from "node:module";
import { fileURLToPath } from "node:url";
import path from "node:path";
import { build } from "esbuild";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";

const frontend = fileURLToPath(new URL("../", import.meta.url));
const require = createRequire(import.meta.url);
const bundle = await build({
  stdin: {
    contents: `export {OssieChip} from "./src/components/MetadataLine.jsx";
      export {ConnectedSources} from "./src/components/DataConnections.jsx";
      export {default as OssieImport, OssiePreview, importSummary, refusal,
              selectedImportSource, previewIsCurrent}
        from "./src/components/OssieImport.jsx";`,
    resolveDir: frontend, loader: "jsx",
  },
  bundle: true, write: false, format: "cjs", platform: "node", jsx: "automatic",
  external: ["react", "react/jsx-runtime"],
});
const compiled = new Module(path.join(frontend, "ossie-test.cjs"));
compiled.filename = path.join(frontend, "ossie-test.cjs");
compiled.paths = Module._nodeModulePaths(frontend);
compiled.require = (id) => require(id);
compiled._compile(bundle.outputFiles[0].text, compiled.filename);
const { OssieChip, ConnectedSources, OssieImport, OssiePreview, importSummary, refusal,
        selectedImportSource, previewIsCurrent } =
  compiled.exports;

const NOW = 1_800_000_000;
const FOUND = { status: "ok", kinds: { table: 3 }, discovered_at: NOW };

test("⬇ Ossie appears once a source is discovered, and only with an exporter", () => {
  const asked = [];
  const el = React.createElement(OssieChip, { name: "shop", summary: FOUND,
                                              onExport: (name) => asked.push(name) });
  assert.match(renderToStaticMarkup(el), /⬇ Ossie/);
  el.type(el.props).props.onClick();
  assert.deepEqual(asked, ["shop"]);
  for (const props of [{ summary: { status: "queued" }, onExport() {} }, { summary: FOUND }]) {
    assert.equal(renderToStaticMarkup(React.createElement(OssieChip, { name: "shop", ...props })),
                 "");
  }
  assert.equal(renderToStaticMarkup(React.createElement(OssieChip, {
    name: "neo4j", summary: { ...FOUND, ossie_exportable: false }, onExport() {} })), "");
  assert.equal(renderToStaticMarkup(React.createElement(OssieChip, {
    name: "shop", summary: { ...FOUND, status: "partial" }, onExport() {} })), "");
  assert.match(renderToStaticMarkup(React.createElement(OssieChip,
    { name: "shop", summary: FOUND, busy: true, onExport() {} })), /disabled="".*exporting…/);
});

test("the Connected list offers Ossie only where the marketplace wires it", () => {
  const tiles = [{ id: "postgres", meta: { label: "PostgreSQL" },
                   instances: [{ name: "shop", configured: true }] }];
  const base = { tiles, scans: { shop: FOUND }, rescanning: [], onRediscover() {}, onPick() {} };
  assert.doesNotMatch(renderToStaticMarkup(React.createElement(ConnectedSources, base)), /Ossie/);
  const html = renderToStaticMarkup(React.createElement(ConnectedSources, {
    ...base, onOssie() {}, onOssieAll() {}, onOssieImport() {}, ossieBusy: "shop" }));
  assert.match(html, /⬇ Export Ossie/);
  assert.match(html, /⇧ Import Ossie/);
  assert.match(html, /↻ Rediscover<\/button><button class="chip" disabled="".*?>exporting…/);
});

const PREVIEW = {
  source: "shop", model: "shop_dbt",
  datasets: [{ dataset: "orders", object: "orders", fields: 4, computed: 1 }],
  relationships: [{ name: "notes_to_orders", from: "order_notes", from_columns: ["order_id"],
                    to: "orders", to_columns: ["order_id"] }],
  notes: { objects: { orders: {} }, columns: { "orders\u0000amount": {} } },
  metrics: ["orders.net_revenue"],
  untranslated: [{ metric: "orders.ratio", reason: "it is not a single aggregate" }],
  semantic_yaml: "models:\n- source: shop\n  table: orders\n", semantic_errors: [],
  problems: ["dataset ghost: public.nowhere is not a table or view of shop"],
};

test("a preview says what an import adds, and that the semantic layer is not changed", () => {
  assert.equal(importSummary(PREVIEW), "shop_dbt → shop: 1 dataset matched · 1 relationship · "
    + "2 descriptions or synonyms · 1 metric to review");
  const html = renderToStaticMarkup(React.createElement(OssiePreview, { preview: PREVIEW }));
  assert.match(html, /orders → orders \(4 columns, 1 computed\)/);
  assert.match(html, /joins order_notes\.order_id → orders\.order_id/);
  assert.match(html, /orders\.ratio: it is not a single aggregate/);
  assert.match(html, /dataset ghost: public\.nowhere is not a table or view of shop/);
  assert.match(html, /importing does not change it/);
  assert.match(html, /readonly="".*models:/s);
  assert.deepEqual(refusal({ detail: { errors: ["a", "b"] } }), ["a", "b"]);
  assert.deepEqual(refusal(new Error("boom")), ["boom"]);
});

test("the import panel asks for a discovered source first", () => {
  const none = renderToStaticMarkup(React.createElement(OssieImport, { sources: [], onClose() {} }));
  assert.match(none, /No source has been discovered yet/);
  const some = renderToStaticMarkup(React.createElement(OssieImport,
    { sources: ["shop", "ledger"], onClose() {} }));
  assert.match(some, /<option value="shop" selected="">shop<\/option><option value="ledger">/);
  assert.match(some, /Preview<\/button><button class="chip primary" disabled="">Import/);
});

test("a source arriving after mount becomes the effective import target", () => {
  assert.equal(selectedImportSource([], ""), "");
  assert.equal(selectedImportSource(["shop", "ledger"], ""), "shop");
  assert.equal(selectedImportSource(["shop", "ledger"], "ledger"), "ledger");
  // A disconnected source must not remain selected when the prop changes.
  assert.equal(selectedImportSource(["shop"], "ledger"), "shop");
});

test("a delayed preview cannot authorize a changed source or document", () => {
  const requested = { source: "shop", document: "name: first" };
  assert.equal(previewIsCurrent(requested, requested, 3, 3), true);
  // A text edit or source change while the preview is in flight invalidates it.
  assert.equal(previewIsCurrent(requested,
    { source: "shop", document: "name: second" }, 3, 4), false);
  assert.equal(previewIsCurrent(requested,
    { source: "ledger", document: "name: first" }, 3, 3), false);
  // A later preview request also supersedes the response from the earlier one.
  assert.equal(previewIsCurrent(requested, requested, 3, 4), false);
});
