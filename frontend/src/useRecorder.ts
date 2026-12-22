import { useCallback, useEffect, useRef, useState } from "react";

const LIMIT_S = 170;

/** Records one clip at a time. `target` says what the clip is for: a whole question or a single field. */
export function useRecorder<T extends string>(onClip: (clip: Blob, target: T, startedAt: number) => void, onError: (m: string) => void) {
  const [target, setTarget] = useState<T | null>(null);
  const [seconds, setSeconds] = useState(0);
  const [level, setLevel] = useState(0);
  const session = useRef<{ rec: MediaRecorder; cleanup: () => void; keep: boolean } | null>(null);
  const starting = useRef(false);
  const alive = useRef(true);
  const cb = useRef({ onClip, onError });
  cb.current = { onClip, onError };

  const stop = useCallback((keep = true) => {
    const s = session.current;
    if (!s) return;
    s.keep = keep;
    if (s.rec.state !== "inactive") s.rec.stop();
  }, []);

  const start = useCallback(async (t: T) => {
    if (session.current || starting.current) return;
    if (!navigator.mediaDevices || !window.MediaRecorder) {
      cb.current.onError(window.isSecureContext ? "This browser can't record audio. Use a recent Chrome, Safari or Firefox." : "The microphone only works on a secure address (https). Ask your administrator for the https link.");
      return;
    }
    starting.current = true;
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
    } catch (e) {
      cb.current.onError((e as DOMException).name === "NotFoundError" ? "No microphone was found. Plug one in, or type the question." : "The microphone is blocked. Allow it in your browser's site settings, then try again.");
      return;
    } finally {
      starting.current = false;
    }
    if (!alive.current) return stream.getTracks().forEach((x) => x.stop());

    const rec = new MediaRecorder(stream), parts: Blob[] = [], startedAt = Date.now();
    const ctx = new AudioContext(), meter = ctx.createAnalyser(), buf = new Uint8Array(256);
    meter.fftSize = 256;
    ctx.createMediaStreamSource(stream).connect(meter);
    const timer = setInterval(() => {
      meter.getByteTimeDomainData(buf);
      setLevel(Math.min(1, Math.max(...buf.map((v) => Math.abs(v - 128))) / 60));
      const s = (Date.now() - startedAt) / 1000;
      setSeconds(s);
      if (s >= LIMIT_S) stop();
    }, 100);
    const s = { rec, keep: true, cleanup: () => { clearInterval(timer); stream.getTracks().forEach((x) => x.stop()); void ctx.close(); } };
    rec.ondataavailable = (e) => e.data.size && parts.push(e.data);
    rec.onstop = () => {
      s.cleanup();
      session.current = null;
      if (!alive.current) return;
      setTarget(null); setSeconds(0); setLevel(0);
      if (s.keep) cb.current.onClip(new Blob(parts, { type: rec.mimeType }), t, startedAt);
    };
    session.current = s;
    rec.start();
    setTarget(t);
  }, [stop]);

  useEffect(() => { alive.current = true; return () => { alive.current = false; stop(false); }; }, [stop]);
  return { target, seconds, level, start, stop };
}
