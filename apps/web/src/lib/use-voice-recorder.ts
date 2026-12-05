"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export interface VoiceClip {
  blob: Blob;
  durationMs: number;
}

export type RecorderStatus = "unknown" | "unsupported" | "idle" | "starting" | "recording";

/* Opus in WebM for Chrome and Firefox, AAC in MP4 for Safari. The first one the browser can write wins. */
const MIME_CANDIDATES = [
  "audio/webm;codecs=opus",
  "audio/webm",
  "audio/mp4",
  "audio/ogg;codecs=opus",
];

function pickMimeType(): string | undefined {
  return MIME_CANDIDATES.find((type) => MediaRecorder.isTypeSupported(type));
}

function stopTracks(stream: MediaStream | null) {
  stream?.getTracks().forEach((track) => track.stop());
}

/**
 * Records one voice note at a time from the microphone. Recording stops by
 * itself after `maxSeconds`, so a forgotten recording cannot run forever.
 */
export function useVoiceRecorder(onClip: (clip: VoiceClip) => void, maxSeconds = 60) {
  const [status, setStatus] = useState<RecorderStatus>("unknown");
  const [seconds, setSeconds] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const timerRef = useRef<number | null>(null);
  const cancelledRef = useRef(false);
  const onClipRef = useRef(onClip);

  useEffect(() => {
    onClipRef.current = onClip;
  }, [onClip]);

  useEffect(() => {
    const supported =
      typeof MediaRecorder !== "undefined" && Boolean(navigator.mediaDevices?.getUserMedia);
    setStatus(supported ? "idle" : "unsupported");
    return () => {
      if (timerRef.current !== null) window.clearInterval(timerRef.current);
      cancelledRef.current = true;
      if (recorderRef.current?.state === "recording") recorderRef.current.stop();
      stopTracks(streamRef.current);
    };
  }, []);

  const clearTimer = () => {
    if (timerRef.current !== null) window.clearInterval(timerRef.current);
    timerRef.current = null;
  };

  const stop = useCallback(() => {
    clearTimer();
    if (recorderRef.current?.state === "recording") recorderRef.current.stop();
  }, []);

  const cancel = useCallback(() => {
    cancelledRef.current = true;
    stop();
  }, [stop]);

  const start = useCallback(async () => {
    if (status !== "idle") return;
    setError(null);
    setStatus("starting");

    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (err) {
      const denied = err instanceof DOMException && err.name === "NotAllowedError";
      setError(
        denied
          ? "Microphone access was blocked. Allow it in the browser to record a voice note."
          : "No microphone was found on this device.",
      );
      setStatus("idle");
      return;
    }

    const mimeType = pickMimeType();
    const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
    const chunks: Blob[] = [];
    const startedAt = performance.now();
    streamRef.current = stream;
    recorderRef.current = recorder;
    cancelledRef.current = false;

    recorder.ondataavailable = (event) => {
      if (event.data.size > 0) chunks.push(event.data);
    };
    recorder.onstop = () => {
      stopTracks(stream);
      streamRef.current = null;
      recorderRef.current = null;
      setStatus("idle");
      setSeconds(0);
      if (cancelledRef.current || chunks.length === 0) return;
      const blob = new Blob(chunks, { type: recorder.mimeType || mimeType || "audio/webm" });
      onClipRef.current({ blob, durationMs: performance.now() - startedAt });
    };

    recorder.start();
    setSeconds(0);
    setStatus("recording");
    timerRef.current = window.setInterval(() => {
      const elapsed = Math.floor((performance.now() - startedAt) / 1000);
      setSeconds(elapsed);
      if (elapsed >= maxSeconds) stop();
    }, 250);
  }, [maxSeconds, status, stop]);

  return { status, seconds, error, start, stop, cancel, clearError: () => setError(null) };
}
