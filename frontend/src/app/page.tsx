"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/lib/api";
import type { ChatMessage, ModelRecord, Run, Scenario, SimModel, Workspace } from "@/lib/types";
import ConversationPanel from "@/components/ConversationPanel";
import ModelCanvas from "@/components/ModelCanvas";
import ExperimentPanel from "@/components/ExperimentPanel";
import VoiceButton from "@/components/VoiceButton";
import GestureButton from "@/components/GestureButton";
import InspectorPanel, { type InspectorTarget } from "@/components/InspectorPanel";

export default function Home() {
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [model, setModel] = useState<ModelRecord | null>(null);
  const [modelJson, setModelJson] = useState<SimModel | null>(null);
  const [baselineScenario, setBaselineScenario] = useState<Scenario | null>(null);
  const [altScenario, setAltScenario] = useState<Scenario | null>(null);
  const [baselineRun, setBaselineRun] = useState<Run | null>(null);
  const [altRun, setAltRun] = useState<Run | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([
    { role: "assistant", content: "Describe a system to simulate — e.g. 'A clinic has 4 rooms, patients arrive every 10 minutes, each consult takes 15 minutes.'" },
  ]);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [pendingQuestions, setPendingQuestions] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const pendingRef = useRef<{ description: string; answers: string[] } | null>(null);
  const messagesRef = useRef<ChatMessage[]>([]);
  const workspaceRef = useRef<Workspace | null>(null);

  useEffect(() => { workspaceRef.current = workspace; }, [workspace]);

  const pushMsg = useCallback((m: ChatMessage) => {
    const next = [...messagesRef.current, m];
    messagesRef.current = next;
    setMessages(next);
    const ws = workspaceRef.current;
    if (ws) api.updateWorkspaceChat(ws.id, next).catch(() => {});
  }, []);

  const restoreWorkspace = useCallback(async (ws: Workspace, silent = false) => {
    setWorkspace(ws);
    setModel(null); setModelJson(null);
    setBaselineScenario(null); setAltScenario(null);
    setBaselineRun(null); setAltRun(null);
    try {
      const state = await api.getWorkspaceState(ws.id);
      const log = state.workspace.chat_log;
      const restored = log && log.length
        ? log
        : [{ role: "assistant" as const, content: "Describe a system to simulate — e.g. 'A clinic has 4 rooms, patients arrive every 10 minutes, each consult takes 15 minutes.'" }];
      messagesRef.current = restored;
      setMessages(restored);
      const latest = state.models[0];
      if (!latest) {
        if (!silent) pushMsg({ role: "assistant", content: `Workspace "${ws.name}" is empty — describe a system to begin.` });
        return;
      }
      setModel(latest); setModelJson(latest.model_json);
      // scenarios may be attached to an older model version — use the
      // scenarios of the newest model record that actually has any
      const scenModel = state.models.find((m) => state.scenarios.some((s) => s.model === m.id)) ?? latest;
      const mScen = state.scenarios.filter((s) => s.model === scenModel.id);
      const base = mScen.find((s) => s.name === "baseline")
        ?? mScen.find((s) => Object.keys(s.overrides_json).length === 0)
        ?? mScen[0];
      const alt = mScen.find((s) => s.id !== base?.id && Object.keys(s.overrides_json).length > 0);
      if (base) { setBaselineScenario(base); setBaselineRun(base.runs[0] ?? null); }
      if (alt) { setAltScenario(alt); setAltRun(alt.runs[0] ?? null); }
      if (!silent) {
        pushMsg({ role: "assistant", content: `Resumed "${latest.model_json.name}" (v${latest.model_version}) with ${mScen.length} scenario(s).` });
      }
    } catch {
      if (!silent) pushMsg({ role: "assistant", content: "Couldn't restore workspace state." });
    }
  }, [pushMsg]);

  useEffect(() => {
    (async () => {
      try {
        let list = await api.listWorkspaces();
        setWorkspaces(list);
        if (list.length === 0) {
          const ws = await api.createWorkspace("Untitled simulation");
          list = [ws, ...list];
          setWorkspaces(list);
          setWorkspace(ws);
        } else {
          // resume the most recently updated workspace
          const ws = [...list].sort((a, b) => b.updated_at.localeCompare(a.updated_at))[0];
          await restoreWorkspace(ws);
        }
      } catch (e) {
        setError(`Backend unreachable: ${e instanceof Error ? e.message : e}. Start Django on :8000.`);
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const switchWorkspace = useCallback(async (id: string) => {
    if (id === "__new__") {
      const ws = await api.createWorkspace(`Simulation ${new Date().toLocaleDateString()}`);
      setWorkspaces((prev) => [ws, ...prev]);
      setMessages([{ role: "assistant", content: "New workspace. Describe a system to simulate." }]);
      await restoreWorkspace(ws, true);
      return;
    }
    const ws = workspaces.find((w) => w.id === id);
    if (ws) {
      setMessages([{ role: "assistant", content: `Switching to "${ws.name}"…` }]);
      await restoreWorkspace(ws);
    }
  }, [workspaces, restoreWorkspace]);

  const deleteWorkspace = useCallback(async () => {
    if (!workspace) return;
    if (!confirm(`Delete workspace "${workspace.name}" and all its models, scenarios and runs?`)) return;
    try {
      await api.deleteWorkspace(workspace.id);
      const rest = workspaces.filter((w) => w.id !== workspace.id);
      setWorkspaces(rest);
      if (rest.length === 0) {
        const ws = await api.createWorkspace("Untitled simulation");
        setWorkspaces([ws]);
        setMessages([{ role: "assistant", content: "Previous workspace deleted. New workspace ready." }]);
        await restoreWorkspace(ws, true);
      } else {
        setMessages([{ role: "assistant", content: `Deleted "${workspace.name}".` }]);
        await restoreWorkspace(rest[0]);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "delete failed");
    }
  }, [workspace, workspaces, restoreWorkspace]);

  const ensureWorkspace = useCallback(async () => {
    if (workspace) return workspace;
    const ws = await api.createWorkspace("Untitled simulation");
    setWorkspace(ws);
    return ws;
  }, [workspace]);

  const handleGenerate = useCallback(async (description: string, answers: string[] = []) => {
    if (!description.trim()) return;
    setBusy(true); setError(null);
    pushMsg({ role: "user", content: description });
    try {
      const ws = await ensureWorkspace();
      const res = await api.generateModel(ws.id, description, answers);
      if (res.workspace && res.workspace.name !== ws.name) {
        setWorkspace(res.workspace);
        setWorkspaces((prev) => prev.map((w) => (w.id === ws.id ? res.workspace : w)));
      }
      setModel(res.model);
      setModelJson(res.model.model_json);
      setBaselineScenario(null); setAltScenario(null);
      setBaselineRun(null); setAltRun(null);
      setPendingQuestions(res.questions ?? []);
      pushMsg({
        role: "assistant",
        content: res.valid
          ? `Built model "${res.model.model_json.name}" (v${res.model.model_version}). Review it on the canvas, then run the baseline.`
          : `Model generated but failed validation: ${(res.issues as Array<{ message?: string }>).map(i => i.message).join("; ")}`,
      });
    } catch (e) {
      setError(e instanceof Error ? e.message : "generation failed");
      pushMsg({ role: "assistant", content: `Generation failed: ${e instanceof Error ? e.message : e}` });
    } finally {
      setBusy(false);
    }
  }, [ensureWorkspace, pushMsg]);

  const handleRun = useCallback(async (overrides: Record<string, unknown>, name: string, which: "baseline" | "alt") => {
    const m = model;
    if (!m) return;
    setBusy(true); setError(null);
    try {
      // create or reuse scenario
      const existing = which === "baseline" ? baselineScenario : altScenario;
      const scenario = existing ?? await api.createScenario(m.id, name, overrides);
      if (which === "baseline") setBaselineScenario(scenario); else setAltScenario(scenario);
      const run = await api.createRun(scenario.id, 42);
      if (which === "baseline") setBaselineRun(run); else setAltRun(run);
      const ignored = run.results.ignored_overrides ?? [];
      pushMsg({
        role: ignored.length ? "system" : "assistant",
        content: ignored.length
          ? `Run complete (${name}), but these overrides matched nothing: ${ignored.join(", ")}. Use exact ids like "consultation_room.capacity" or a variable id.`
          : `Run complete (${name}): ${JSON.stringify(run.results.metrics)}`,
      });
    } catch (e) {
      setError(e instanceof Error ? e.message : "run failed");
    } finally {
      setBusy(false);
    }
  }, [model, baselineScenario, altScenario, pushMsg]);

  const handleSend = useCallback(async (text: string) => {
    if (pendingQuestions.length > 0) {
      // treat as clarification answer, regenerate with full context
      const answers = [...(pendingRef.current?.answers ?? []), text];
      const desc = pendingRef.current?.description ?? "";
      pendingRef.current = { description: desc, answers };
      setPendingQuestions([]);
      pushMsg({ role: "user", content: text });
      // re-ask generate with answers
      setBusy(true); setError(null);
      try {
        const ws = await ensureWorkspace();
        const res = await api.generateModel(ws.id, desc, answers);
        setModel(res.model); setModelJson(res.model.model_json);
        setPendingQuestions(res.questions ?? []);
        pushMsg({ role: "assistant", content: res.valid ? `Updated model "${res.model.model_json.name}".` : "Still invalid — see issues." });
      } catch (e) {
        setError(e instanceof Error ? e.message : "failed");
      } finally {
        setBusy(false);
      }
      return;
    }
    if (modelJson && model) {
      const lower = text.toLowerCase();
      const latestRun = altRun ?? baselineRun;

      // intent: explain the latest run
      if (/\b(explain|why|what happened|summar|interpret|walk me through|breakdown|results?)\b/.test(lower)) {
        if (!latestRun) {
          pushMsg({ role: "assistant", content: "No run yet — run the baseline first." });
          return;
        }
        pushMsg({ role: "user", content: text });
        setBusy(true);
        try {
          const res = await api.explain(latestRun.id);
          pushMsg({ role: "assistant", content: res.explanation });
        } catch {
          pushMsg({ role: "assistant", content: "Explanation unavailable." });
        } finally {
          setBusy(false);
        }
        return;
      }

      // intent: run a simulation
      if (/\b(run|simulate|execute)\b/.test(lower)) {
        pushMsg({ role: "user", content: text });
        const target = /scenario|alternative|what if/i.test(lower) && altScenario ? altScenario : baselineScenario;
        const which = target && target === altScenario ? "alt" : "baseline";
        await handleRun(target?.overrides_json ?? {}, target?.name ?? "baseline", which);
        return;
      }

      // otherwise: interpret as a modification instruction
      const currentModel = model;
      const instr = selectedId
        ? `${text} (target model element id: ${selectedId})`
        : text;
      setBusy(true); setError(null);
      pushMsg({ role: "user", content: text });
      try {
        const res = await api.interpret(currentModel.id, instr, "text");
        if (res.valid && res.patched_model) {
          // persist the exact validated proposal as a new model version —
          // no second Gemini call
          const patched = await api.createModelRecord(
            currentModel.workspace, res.patched_model,
            `patch of v${currentModel.model_version}: ${text}`);
          setModel(patched); setModelJson(patched.model_json);
          pushMsg({ role: "assistant", content: `Applied change → model v${patched.model_version}.` });
        } else {
          const detail = (res.issues as Array<{ message?: string }> | undefined)
            ?.map((i) => i.message).filter(Boolean).join("; ");
          pushMsg({ role: "assistant", content: `That change couldn't be applied as a valid model patch.${detail ? ` ${detail}` : ""}` });
        }
      } catch (e) {
        setError(e instanceof Error ? e.message : "interpret failed");
        pushMsg({ role: "assistant", content: `Couldn't interpret: ${e instanceof Error ? e.message : e}` });
      } finally {
        setBusy(false);
      }
      return;
    }
    pendingRef.current = { description: text, answers: [] };
    await handleGenerate(text);
  }, [pendingQuestions, modelJson, model, ensureWorkspace, pushMsg, handleGenerate,
      handleRun, altRun, baselineRun, altScenario, baselineScenario, selectedId]);

  const handleExplain = useCallback(async (run: Run) => {
    try {
      const res = await api.explain(run.id);
      pushMsg({ role: "assistant", content: res.explanation });
    } catch {
      pushMsg({ role: "assistant", content: "Explanation unavailable." });
    }
  }, [pushMsg]);

  const handleInspectorApply = useCallback(async (instruction: string) => {
    if (!model) return;
    setBusy(true); setError(null);
    pushMsg({ role: "user", content: instruction });
    try {
      const patched = await api.patchModel(model.id, instruction);
      setModel(patched); setModelJson(patched.model_json);
      pushMsg({ role: "assistant", content: `Applied → model v${patched.model_version}.` });
    } catch (e) {
      setError(e instanceof Error ? e.message : "patch failed");
      pushMsg({ role: "assistant", content: `Couldn't apply: ${e instanceof Error ? e.message : e}` });
    } finally {
      setBusy(false);
    }
  }, [model, pushMsg]);

  const gestureCursorRef = useRef<HTMLDivElement | null>(null);
  const canvasAreaRef = useRef<HTMLDivElement | null>(null);
  const lastGestureNode = useRef<string | null>(null);
  const lastGestureKind = useRef<string>("none");

  const handleGesture = useCallback((g: string, norm?: { x: number; y: number }) => {
    const cursor = gestureCursorRef.current;
    const area = canvasAreaRef.current;
    if (!cursor || !area) return;
    if (g === "none" || !norm) {
      cursor.style.display = "none";
      lastGestureNode.current = null;
      lastGestureKind.current = "none";
      return;
    }
    // map normalized fingertip coords onto the canvas area
    const r = area.getBoundingClientRect();
    const cx = r.left + norm.x * r.width;
    const cy = r.top + norm.y * r.height;
    cursor.style.display = "block";
    cursor.style.transform = `translate(${cx}px, ${cy}px)`;

    if (g === "point" || g === "open_palm") {
      const hit = document.elementFromPoint(cx, cy);
      const nodeId = hit?.closest?.(".react-flow__node[data-id]")?.getAttribute("data-id") ?? null;
      if (nodeId && nodeId !== lastGestureNode.current) {
        lastGestureNode.current = nodeId;
        setSelectedId(nodeId);
        pushMsg({ role: "system", content: `Gesture target: "${nodeId}". Now say or type the change, e.g. "double its capacity".` });
      }
    }
    if (g !== lastGestureKind.current && g !== "none") {
      lastGestureKind.current = g;
      if (g === "pinch") {
        pushMsg({ role: "system", content: "Pinch detected — combine with an instruction, e.g. pinch + \"halve the arrival rate\"." });
      }
    }
  }, [pushMsg]);

  const selectedTarget = useMemo<InspectorTarget | null>(() => {
    if (!modelJson || !selectedId) return null;
    const pools: Array<[InspectorTarget["kind"], Array<Record<string, unknown>>]> = [
      ["entity", modelJson.entities as unknown as Array<Record<string, unknown>>],
      ["resource", modelJson.resources as unknown as Array<Record<string, unknown>>],
      ["variable", modelJson.variables as unknown as Array<Record<string, unknown>>],
    ];
    for (const [kind, arr] of pools) {
      const item = arr.find((x) => x.id === selectedId);
      if (item) return { kind, id: selectedId, item };
    }
    return null;
  }, [modelJson, selectedId]);

  const metricsKeys = useMemo(() => {
    const keys = new Set<string>();
    [baselineRun, altRun].forEach((r) => {
      Object.keys(r?.results.metrics ?? {}).forEach((k) => keys.add(k));
    });
    return [...keys];
  }, [baselineRun, altRun]);

  return (
    <div className="flex h-screen flex-col bg-zinc-950 text-zinc-100">
      <header className="flex items-center justify-between border-b border-zinc-800 px-4 py-2">
        <div>
          <h1 className="text-lg font-semibold">Simulacra</h1>
          <p className="text-xs text-zinc-500">Describe a system. Explore what happens.</p>
        </div>
        <div className="flex items-center gap-2 text-xs text-zinc-400">
          <select
            value={workspace?.id ?? ""}
            onChange={(e) => switchWorkspace(e.target.value)}
            className="max-w-56 rounded border border-zinc-700 bg-zinc-900 px-2 py-1 text-zinc-200"
          >
            {workspaces.map((w) => (
              <option key={w.id} value={w.id}>{w.name}</option>
            ))}
            <option value="__new__">+ New workspace…</option>
          </select>
          <button
            onClick={deleteWorkspace}
            className="rounded border border-zinc-700 px-2 py-1 text-zinc-400 hover:border-red-700 hover:text-red-400"
            title="Delete current workspace"
          >
            Delete
          </button>
          {modelJson && <span className="text-zinc-500">· model v{model?.model_version}</span>}
        </div>
      </header>

      {error && (
        <div className="border-b border-red-900 bg-red-950/50 px-4 py-2 text-sm text-red-300">{error}</div>
      )}

      <div className="flex min-h-0 flex-1">
        <ConversationPanel
          messages={messages}
          pendingQuestions={pendingQuestions}
          busy={busy}
          onSend={handleSend}
          extraControls={
            <>
              <VoiceButton onTranscript={(t) => handleSend(t)} disabled={busy} />
              <GestureButton onGesture={handleGesture} disabled={busy} />
            </>
          }
        />

        <div className="flex min-w-0 flex-1 flex-col">
          <div className="flex min-h-0 flex-1">
            <div ref={canvasAreaRef} className="relative min-w-0 flex-1">
              {modelJson ? (
                <ModelCanvas model={modelJson} selectedId={selectedId} onSelect={setSelectedId} />
              ) : (
                <div className="flex h-full items-center justify-center text-zinc-600">
                  <p className="max-w-sm text-center text-sm">
                    Your generated model will appear here as an editable graph.
                  </p>
                </div>
              )}
            </div>
            {selectedTarget && (
              <InspectorPanel
                target={selectedTarget}
                busy={busy}
                onApplyToModel={(instr) => handleSend(instr)}
                onRunScenario={(overrides, name) => handleRun(overrides, name, "alt")}
              />
            )}
          </div>
          <ExperimentPanel
            metricsKeys={metricsKeys}
            baselineRun={baselineRun}
            altRun={altRun}
            busy={busy}
            onRunBaseline={() => handleRun({}, "baseline", "baseline")}
            onRunAlt={(overrides, name) => handleRun(overrides, name || "scenario", "alt")}
            onExplain={handleExplain}
          />
        </div>
      </div>

      {/* gesture cursor overlay */}
      <div
        ref={gestureCursorRef}
        className="pointer-events-none fixed left-0 top-0 z-50 hidden h-4 w-4 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-purple-400 bg-purple-400/30"
      />
    </div>
  );
}
