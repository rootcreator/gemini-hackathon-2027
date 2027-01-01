"use client";

import { useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Run } from "@/lib/types";

export default function ExperimentPanel({
  metricsKeys,
  baselineRun,
  altRun,
  busy,
  onRunBaseline,
  onRunAlt,
  onExplain,
}: {
  metricsKeys: string[];
  baselineRun: Run | null;
  altRun: Run | null;
  busy: boolean;
  onRunBaseline: () => void;
  onRunAlt: (overrides: Record<string, unknown>, name: string) => void;
  onExplain: (run: Run) => void;
}) {
  const [overrideKey, setOverrideKey] = useState("");
  const [overrideVal, setOverrideVal] = useState("1");

  const chartData = metricsKeys.map((k) => ({
    metric: k,
    baseline: Number(baselineRun?.results.metrics?.[k] ?? 0) || 0,
    scenario: Number(altRun?.results.metrics?.[k] ?? 0) || 0,
  }));

  return (
    <div className="border-t border-zinc-800 bg-zinc-900/50 p-3">
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <button
          onClick={onRunBaseline}
          disabled={busy}
          className="rounded-md bg-emerald-700 px-3 py-1.5 text-xs font-medium hover:bg-emerald-600 disabled:opacity-40"
        >
          Run baseline
        </button>
        <div className="flex items-center gap-1 text-xs text-zinc-400">
          <input
            value={overrideKey}
            onChange={(e) => setOverrideKey(e.target.value)}
            placeholder="override e.g. vehicle.capacity"
            className="w-44 rounded border border-zinc-700 bg-zinc-950 px-2 py-1 text-zinc-200"
          />
          <input
            value={overrideVal}
            onChange={(e) => setOverrideVal(e.target.value)}
            className="w-16 rounded border border-zinc-700 bg-zinc-950 px-2 py-1 text-zinc-200"
          />
          <button
            onClick={() => {
              const key = overrideKey.trim();
              if (!key) return;
              const val = isNaN(Number(overrideVal)) ? overrideVal : Number(overrideVal);
              onRunAlt({ [key]: val }, `override ${key}`);
            }}
            disabled={busy || !overrideKey.trim()}
            className="rounded-md bg-amber-700 px-3 py-1.5 font-medium hover:bg-amber-600 disabled:opacity-40"
          >
            Run scenario
          </button>
        </div>
        {baselineRun && (
          <button onClick={() => onExplain(baselineRun)} className="rounded-md border border-zinc-600 px-3 py-1.5 text-xs hover:bg-zinc-800">
            Explain baseline
          </button>
        )}
        {altRun && (
          <button onClick={() => onExplain(altRun)} className="rounded-md border border-zinc-600 px-3 py-1.5 text-xs hover:bg-zinc-800">
            Explain scenario
          </button>
        )}
      </div>

      {chartData.length > 0 ? (
        <div className="h-44">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <CartesianGrid stroke="#3f3f46" strokeDasharray="3 3" />
              <XAxis dataKey="metric" tick={{ fontSize: 10, fill: "#a1a1aa" }} />
              <YAxis tick={{ fontSize: 10, fill: "#a1a1aa" }} />
              <Tooltip contentStyle={{ background: "#18181b", border: "1px solid #3f3f46", fontSize: 12 }} />
              <Bar dataKey="baseline" fill="#3b82f6" name="baseline" />
              <Bar dataKey="scenario" fill="#f59e0b" name="scenario" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <p className="py-6 text-center text-xs text-zinc-600">
          Run a baseline and a scenario to compare metrics.
        </p>
      )}
    </div>
  );
}
