// Import an Apache Ossie semantic model into one source's metadata graph
// (backend app/ossie.py): preview what it would add, then apply it. Its
// relationships become declared evidence and its descriptions and synonyms
// reach grounding. Its metrics come back as semantic-layer YAML for review:
// the import itself never changes the semantic layer. Administrators only.
import { useEffect, useState } from "react";
import { api } from "../api";

const plural = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

/** One sentence for what a preview (or an applied import) adds. */
export function importSummary(p) {
  if (!p) return "";
  const notes = Object.keys(p.notes?.objects || {}).length
    + Object.keys(p.notes?.columns || {}).length;
  const parts = [
    `${plural(p.datasets?.length || 0, "dataset")} matched`,
    plural(p.relationships?.length || 0, "relationship"),
    plural(notes, "description or synonym", "descriptions or synonyms"),
    `${plural(p.metrics?.length || 0, "metric")} to review`,
  ];
  return `${p.model} → ${p.source}: ${parts.join(" · ")}`;
}

/** The reasons an import was refused, from the server's {message, errors}. */
export function refusal(e) {
  const errors = e?.detail?.errors;
  return Array.isArray(errors) && errors.length ? errors : [e?.message || "Import failed"];
}

export default function OssieImport({ sources, onClose, onImported }) {
  const [source, setSource] = useState(sources[0] || "");
  const [text, setText] = useState("");
  const [preview, setPreview] = useState(null);
  const [errors, setErrors] = useState([]);
  const [busy, setBusy] = useState("");
  const [imports, setImports] = useState([]);

  const loadImports = () => api("/metagraph/ossie/imports")
    .then((d) => setImports(d?.imports || []))
    .catch(() => setImports([]));
  useEffect(() => { loadImports(); }, []);

  async function send(path) {
    setBusy(path);
    setErrors([]);
    try {
      return await api(path, { method: "POST", body: JSON.stringify({ source, document: text }) });
    } catch (e) {
      setErrors(refusal(e));
      return null;
    } finally {
      setBusy("");
    }
  }

  async function runPreview() {
    setPreview(await send("/metagraph/ossie/import/preview"));
  }

  async function runImport() {
    const done = await send("/metagraph/ossie/import");
    if (!done) return;
    setPreview(null);
    setText("");
    loadImports();
    onImported?.(`Imported ${importSummary(done)}.`);
  }

  async function remove(id) {
    try {
      await api(`/metagraph/ossie/imports/${encodeURIComponent(id)}`, { method: "DELETE" });
      loadImports();
    } catch (e) {
      setErrors([e.message]);
    }
  }

  function readFile(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    file.text().then((t) => { setText(t); setPreview(null); });
  }

  return (
    <section className="conn-group ossie-import" aria-label="Import an Apache Ossie model">
      <div className="conn-group-title conn-connected-head">
        <span>Import an Apache Ossie semantic model</span>
        <button className="chip" onClick={onClose}>✕ close</button>
      </div>
      <div className="meta">
        From a Snowflake semantic view, a dbt project or a BI tool, through the Ossie
        converters. Its datasets are matched to the source&apos;s tables by name. Relationships
        become declared, descriptions and synonyms fill gaps, and metrics come back as
        semantic-layer YAML for you to review.
      </div>
      {!sources.length ? (
        <div className="meta">No source has been discovered yet.</div>
      ) : (
        <>
          <div className="ossie-row">
            <label className="meta" htmlFor="ossie-source">Into</label>
            <select id="ossie-source" value={source}
                    onChange={(e) => { setSource(e.target.value); setPreview(null); }}>
              {sources.map((name) => <option key={name} value={name}>{name}</option>)}
            </select>
            <input type="file" accept=".yaml,.yml,.json" onChange={readFile}
                   aria-label="Ossie file" />
          </div>
          <textarea className="gov-yaml ossie-text" spellCheck={false} value={text}
                    aria-label="Ossie document"
                    placeholder="Paste an Ossie semantic model (YAML or JSON), version 0.3.0.dev0"
                    onChange={(e) => { setText(e.target.value); setPreview(null); }} />
          <div className="gov-actions">
            <button className="chip" onClick={runPreview} disabled={!text.trim() || !!busy}>
              {busy.endsWith("preview") ? "checking…" : "Preview"}
            </button>
            <button className="chip primary" onClick={runImport}
                    disabled={!preview || !!busy}>
              {busy.endsWith("/import") ? "importing…" : "Import"}
            </button>
          </div>
        </>
      )}
      {errors.length > 0 && (
        <ul className="error ossie-errors">{errors.map((e) => <li key={e}>{e}</li>)}</ul>
      )}
      {preview && <OssiePreview preview={preview} />}
      {imports.length > 0 && (
        <div className="ossie-imports">
          <div className="meta">Imported models</div>
          {imports.map((i) => (
            <div key={i.id} className="conn-connected-sub">
              <b>{i.model}</b>
              <span className="meta conn-connected-where">
                into {i.source} · {plural(i.relationships, "relationship")}
              </span>
              <button className="chip" onClick={() => remove(i.id)}>Remove</button>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

export function OssiePreview({ preview: p }) {
  return (
    <div className="gov-summary ossie-preview">
      <div><b>{importSummary(p)}</b></div>
      {p.datasets.map((d) => (
        <div key={d.dataset} className="meta">
          {d.dataset} → {d.object} ({plural(d.fields, "column")}
          {d.computed ? `, ${d.computed} computed` : ""})
        </div>
      ))}
      {p.relationships.map((r) => (
        <div key={r.name} className="meta">
          joins {r.from}.{r.from_columns.join(", ")} → {r.to}.{r.to_columns.join(", ")}
        </div>
      ))}
      {p.problems.length > 0 && (
        <ul className="ossie-problems">{p.problems.map((x) => <li key={x}>{x}</li>)}</ul>
      )}
      {p.untranslated.length > 0 && (
        <ul className="ossie-problems">
          {p.untranslated.map((u) => <li key={u.metric}>{u.metric}: {u.reason}</li>)}
        </ul>
      )}
      {p.semantic_yaml && (
        <>
          <div className="meta">
            Metrics as semantic-layer YAML. Review them, then add them in Semantic layer;
            importing does not change it.
          </div>
          <textarea className="gov-yaml ossie-semantic" readOnly spellCheck={false}
                    aria-label="Proposed semantic-layer YAML" value={p.semantic_yaml} />
          {p.semantic_errors.length > 0 && (
            <ul className="ossie-problems">{p.semantic_errors.map((x) => <li key={x}>{x}</li>)}</ul>
          )}
        </>
      )}
    </div>
  );
}
