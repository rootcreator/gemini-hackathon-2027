"use client";

import { useMemo, useState } from "react";

export interface InspectorTarget {
  kind: "entity" | "resource" | "variable";
  id: string;
  item: Record<string, unknown>;
}

interface Field {
  /** dotted path inside the model element, e.g. "capacity" or "attributes.wait_time.default" */
  path: string;
  /** override key sent to the engine, e.g. "nurse.capacity" or "patient.arrival_time" */
  overrideKey: string;
  label: string;
  kind: "number" | "string" | "boolean";
  value: unknown;
}

function isScalar(v: unknown): v is string | number | boolean | null {
  return v === null || ["string", "number", "boolean"].includes(typeof v);
}

function collectFields(target: InspectorTarget): Field[] {
  const { kind, id, item } = target;
  const fields: Field[] = [];

  const push = (path: string, overrideKey: string, label: string, v: unknown) => {
    const k: Field["kind"] = typeof v === "number" ? "number"
      : typeof v === "boolean" ? "boolean" : "string";
    fields.push({ path, overrideKey, label, kind: k, value: v });
  };

  for (const [key, v] of Object.entries(item)) {
    if (["id", "attributes", "distribution"].includes(key)) continue;
    if (isScalar(v)) push(key, `${id}.${key}`, key, v);
  }

  if (kind === "entity") {
    const attrs = (item.attributes ?? {}) as Record<string, { default?: unknown }>;
    for (const [aname, adef] of Object.entries(attrs)) {
      if (isScalar(adef?.default)) {
        push(`attributes.${aname}.default`, `${id}.${aname}`, `attr.${aname}`, adef.default);
      }
    }
  }
  if (kind === "variable") {
    // engine overrides match the bare variable id
    const vField = fields.find((f) => f.path === "value");
    if (vField) vField.overrideKey = id;
  }
  return fields;
}

export default function InspectorPanel({
  target,
  busy,
  onApplyToModel,
  onRunScenario,
}: {
  target: InspectorTarget;
  busy: boolean;
  onApplyToModel: (instruction: string) => void;
  onRunScenario: (overrides: Record<string, unknown>, name: string) => void;
}) {
  const fields = useMemo(() => collectFields(target), [target]);
  const [edits, setEdits] = useState<Record<string, string>>({});

  const dirty = Object.keys(edits).length > 0;

  const setEdit = (path: string, raw: string) =>
    setEdits((prev) => ({ ...prev, [path]: raw }));

  const parsed = (f: Field): unknown => {
    const raw = edits[f.path];
    if (raw === undefined) return f.value;
    if (f.kind === "number") return raw === "" ? f.value : Number(raw);
    if (f.kind === "boolean") return raw === "true";
    return raw;
  };

  const applyToModel = () => {
    const sets = fields
      .filter((f) => edits[f.path] !== undefined)
      .map((f) => `set ${target.id}.${f.path} to ${JSON.stringify(parsed(f))}`);
    if (sets.length) onApplyToModel(sets.join("; "));
    setEdits({});
  };

  const runScenario = () => {
    const overrides: Record<string, unknown> = {};
    for (const f of fields) {
      if (edits[f.path] !== undefined) overrides[f.overrideKey] = parsed(f);
    }
    onRunScenario(overrides, `inspector:${target.id}`);
    setEdits({});
  };

  return (
    <div className="flex h-full w-64 shrink-0 flex-col border-l border-zinc-800 bg-zinc-925 bg-zinc-900/60 text-xs">
      <div className="border-b border-zinc-800 px-3 py-2">
        <div className="text-[10px] uppercase tracking-wide text-zinc-500">{target.kind}</div>
        <div className="font-mono text-sm text-zinc-200">{target.id}</div>
      </div>
      <div className="flex-1 space-y-2 overflow-y-auto p-3">
        {fields.map((f) => (
          <label key={f.path} className="block">
            <span className="mb-0.5 block text-zinc-500">{f.label}</span>
            {f.kind === "boolean" ? (
              <select
                value={String(edits[f.path] ?? f.value)}
                onChange={(e) => setEdit(f.path, e.target.value)}
                className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1 text-zinc-200"
              >
                <option value="true">true</option>
                <option value="false">false</option>
              </select>
            ) : (
              <input
                value={edits[f.path] ?? String(f.value ?? "")}
                onChange={(e) => setEdit(f.path, e.target.value)}
                className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1 text-zinc-200"
                inputMode={f.kind === "number" ? "decimal" : "text"}
              />
            )}
          </label>
        ))}
      </div>
      <div className="space-y-2 border-t border-zinc-800 p-3">
        <button
          onClick={applyToModel}
          disabled={!dirty || busy}
          className="w-full rounded bg-blue-700 px-2 py-1.5 font-medium text-white hover:bg-blue-600 disabled:opacity-40"
        >
          Apply to model
        </button>
        <button
          onClick={runScenario}
          disabled={!dirty || busy}
          className="w-full rounded border border-zinc-600 px-2 py-1.5 text-zinc-300 hover:bg-zinc-800 disabled:opacity-40"
        >
          Run as scenario override
        </button>
        {dirty && <p className="text-center text-zinc-600">{Object.keys(edits).length} field(s) modified</p>}
      </div>
    </div>
  );
}
