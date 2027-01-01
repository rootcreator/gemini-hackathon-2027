"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/lib/api";
import type { ChatMessage, ModelRecord, Run, Scenario, SimModel, Workspace } from "@/lib/types";
import ConversationPanel from "@/components/ConversationPanel";
import ModelCanvas from "@/components/ModelCanvas";
import ExperimentPanel from "@/components/ExperimentPanel";
import VoiceButton from "@/components/VoiceButton";
import GestureButton from "@/components/GestureButton";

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
  const [pendingQuestions, setPendingQuestions] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const pendingRef = useRef<{ description: string; answers: string[] } | null>(null);

  useEffect(() => {
    (async () => {
      try {
        const ws = await api.createWorkspace("Untitled simulation");
        setWorkspace(ws);
      } catch (e) {
        setError(`Backend unreachable: ${e instanceof Error ? e.message : e}. Start Django on :8000.`);
      }
    })();
  }, []);

  const pushMsg = useCallback((m: ChatMessage) =>
    setMessages((prev) => [...prev, m]), []);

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
      if (/\b(explain|why|what happened|summar|interpret|walk me through|breakdown)\b/.test(lower)) {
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
      setBusy(true); setError(null);
      pushMsg({ role: "user", content: text });
      try {
        const res = await api.interpret(currentModel.id, text, "text");
        if (res.valid && res.patched_model) {
          // persist as new model version via patch endpoint for canonical storage
          const patched = await api.patchModel(currentModel.id, text);
          setModel(patched); setModelJson(patched.model_json);
          pushMsg({ role: "assistant", content: `Applied change → model v${patched.model_version}.` });
        } else {
          pushMsg({ role: "assistant", content: "That change couldn't be applied as a valid model patch." });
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
      handleRun, altRun, baselineRun, altScenario, baselineScenario]);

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

  const handleExplain = useCallback(async (run: Run) => {
    try {
      const res = await api.explain(run.id);
      pushMsg({ role: "assistant", content: res.explanation });
    } catch {
      pushMsg({ role: "assistant", content: "Explanation unavailable." });
    }
  }, [pushMsg]);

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
        <div className="text-xs text-zinc-500">
          {workspace ? `workspace ${workspace.id.slice(0, 8)}` : "connecting…"}
          {modelJson ? ` · model v${model?.model_version}` : ""}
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
              <GestureButton
                disabled={busy}
                onGesture={(g) =>
                  pushMsg({ role: "system", content: `Gesture detected: ${g}. Combine with a spoken instruction, e.g. point + "reduce vehicle capacity to 2".` })
                }
              />
            </>
          }
        />

        <div className="flex min-w-0 flex-1 flex-col">
          <div className="min-h-0 flex-1">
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
    </div>
  );
}
