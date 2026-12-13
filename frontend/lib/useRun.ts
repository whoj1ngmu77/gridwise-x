"use client";

// Connects to the backend WebSocket and keeps the latest streamed state.
// Nothing here invents data: every value shown comes from a "meta", "frame" or "done" message.

import { useCallback, useEffect, useRef, useState } from "react";

import type { Done, EVSpec, Estimate, Frame, LogEntry, Meta, RunParams } from "./types";

const WS_URL = process.env.NEXT_PUBLIC_API_WS ?? "ws://localhost:8000/ws/run";

export type Status = "idle" | "connecting" | "running" | "done" | "error";

export function useRun() {
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState<string | null>(null);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [evs, setEvs] = useState<EVSpec[]>([]);
  const [prediction, setPrediction] = useState<Record<string, Estimate> | null>(null);
  const [frame, setFrame] = useState<Frame | null>(null);
  const [log, setLog] = useState<LogEntry[]>([]);
  const [done, setDone] = useState<Done | null>(null);
  const wsRef = useRef<WebSocket | null>(null);

  const stop = useCallback(() => {
    wsRef.current?.close();
    wsRef.current = null;
  }, []);

  const start = useCallback(
    (params: RunParams) => {
      stop();
      setStatus("connecting");
      setError(null);
      setMeta(null);
      setPrediction(null);
      setFrame(null);
      setLog([]);
      setDone(null);
      const ws = new WebSocket(WS_URL);
      wsRef.current = ws;
      ws.onopen = () => ws.send(JSON.stringify(params));
      ws.onmessage = (event) => {
        if (wsRef.current !== ws) return; // a newer run replaced this one
        const msg = JSON.parse(event.data);
        if (msg.type === "meta") {
          setMeta(msg.meta);
          setEvs(msg.evs);
          setPrediction(msg.prediction);
          setStatus("running");
        } else if (msg.type === "frame") {
          setFrame(msg as Frame);
          if (msg.log.length) setLog((old) => [...old, ...msg.log].slice(-300));
        } else if (msg.type === "done") {
          setDone(msg as Done);
          setStatus("done");
        } else if (msg.type === "error") {
          setError(msg.detail);
          setStatus("error");
        }
      };
      ws.onerror = () => {
        if (wsRef.current !== ws) return;
        setError(`Cannot reach ${WS_URL}. Is the backend running (uvicorn app.main:app)?`);
        setStatus("error");
      };
    },
    [stop],
  );

  useEffect(() => stop, [stop]);

  return { status, error, meta, evs, prediction, frame, log, done, start, stop };
}
