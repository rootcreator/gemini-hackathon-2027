"use client";

import { useEffect, useRef, useState } from "react";

type Gesture = "point" | "pinch" | "open_palm" | "none";

function dist(a: { x: number; y: number }, b: { x: number; y: number }) {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

function classify(lm: Array<{ x: number; y: number }>): Gesture {
  // lm: 21 hand landmarks. Tips: thumb4, index8, middle12, ring16, pinky20.
  const wrist = lm[0];
  const tips = [8, 12, 16, 20];
  const pips = [6, 10, 14, 18];
  const extended = tips.filter((t, i) => dist(lm[t], wrist) > dist(lm[pips[i]], wrist) * 1.02);
  const pinch = dist(lm[4], lm[8]) < 0.08;
  if (pinch) return "pinch";
  if (extended.length >= 3) return "open_palm";
  if (extended.length === 1 && extended[0] === 8) return "point";
  if (extended.length === 2 && extended.includes(8)) return "point";
  return "none";
}

export default function GestureButton({
  onGesture,
  disabled,
}: {
  onGesture: (g: Gesture) => void;
  disabled?: boolean;
}) {
  const [active, setActive] = useState(false);
  const [gesture, setGesture] = useState<Gesture>("none");
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const landmarkerRef = useRef<{ close: () => void } | null>(null);
  const rafRef = useRef<number>(0);
  const lastSent = useRef(0);
  const startingRef = useRef(false);

  const stop = () => {
    cancelAnimationFrame(rafRef.current);
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    landmarkerRef.current?.close();
    landmarkerRef.current = null;
    if (videoRef.current) videoRef.current.srcObject = null;
    setActive(false);
    setGesture("none");
  };

  useEffect(() => () => stop(), []); // eslint-disable-line react-hooks/exhaustive-deps

  const start = async () => {
    if (active || startingRef.current) return;
    startingRef.current = true;
    try {
      const { FilesetResolver, HandLandmarker } = await import("@mediapipe/tasks-vision");
      const vision = await FilesetResolver.forVisionTasks(
        "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/wasm"
      );
      const landmarker = await HandLandmarker.createFromOptions(vision, {
        baseOptions: {
          modelAssetPath:
            "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task",
          delegate: "GPU",
        },
        runningMode: "VIDEO",
        numHands: 1,
      });

      landmarkerRef.current = landmarker;
      const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 320 } });
      streamRef.current = stream;
      const video = videoRef.current;
      if (!video) return;
      video.srcObject = stream;
      await video.play();
      setActive(true);

      const loop = () => {
        if (!videoRef.current || videoRef.current.readyState < 2) {
          rafRef.current = requestAnimationFrame(loop);
          return;
        }
        const res = landmarker.detectForVideo(videoRef.current, performance.now());
        const lm = res.landmarks?.[0];
        const g = lm ? classify(lm as Array<{ x: number; y: number }>) : "none";
        setGesture(g);
        const now = Date.now();
        if (g !== "none" && now - lastSent.current > 1500) {
          lastSent.current = now;
          onGesture(g);
        }
        rafRef.current = requestAnimationFrame(loop);
      };
      loop();
    } catch (e) {
      console.error("gesture init failed", e);
      stop();
    } finally {
      startingRef.current = false;
    }
  };

  return (
    <div className="flex items-center gap-2">
      <button
        onClick={() => (active ? stop() : start())}
        disabled={disabled}
        className={`rounded-md px-3 py-1.5 text-xs font-medium ${
          active ? "bg-purple-700 text-white" : "border border-zinc-600 hover:bg-zinc-800"
        } disabled:opacity-40`}
      >
        {active ? "■ Gesture cam on" : "✋ Gesture"}
      </button>
      {active && (
        <>
          <video ref={videoRef} className="h-12 rounded border border-zinc-700" muted playsInline />
          <span className="text-xs text-zinc-400">{gesture}</span>
        </>
      )}
    </div>
  );
}
