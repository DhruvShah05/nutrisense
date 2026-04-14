// frontend/hooks/useLiveAPI.ts
/**
 * Custom React hook for the Gemini Live API integration.
 *
 * Handles:
 * - Mic capture: 16kHz mono PCM → Base64 → WebSocket
 * - Camera capture: 1 FPS JPEG → Base64 → WebSocket
 * - Audio playback: 24kHz PCM from Gemini → seamlessly queued AudioBuffer playback
 * - Text transcription: streamed text from Gemini
 * - Mode-aware connections: analyzer, cook, default
 * - Tool call results: log_food_entry, rate_recipe
 * - Auth: passes Better Auth session token as a query parameter
 */
import { useState, useRef, useCallback } from "react";

const WS_BASE_URL = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000";

export interface ToolCallResult {
  toolName: string;
  result: {
    success: boolean;
    message: string;
    [key: string]: any;
  };
}

export function useLiveAPI(token: string) {
  const [isConnected, setIsConnected] = useState(false);
  const [transcript, setTranscript] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [lastToolResult, setLastToolResult] = useState<ToolCallResult | null>(null);
  const [mode, setMode] = useState<string>("default");

  const wsRef = useRef<WebSocket | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const nextPlayTimeRef = useRef<number>(0);
  const frameIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const processorRef = useRef<ScriptProcessorNode | null>(null);
  const sourceNodeRef = useRef<MediaStreamAudioSourceNode | null>(null);

  const start = useCallback(async (
    videoElement: HTMLVideoElement,
    options?: { mode?: string; recipeId?: number }
  ) => {
    if (!token) {
      setError("Not authenticated. Please sign in first.");
      return;
    }

    setError(null);
    setTranscript("");
    setLastToolResult(null);
    videoRef.current = videoElement;

    const connMode = options?.mode || "default";
    setMode(connMode);

    try {
      // 1. Get Camera and Mic permissions
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          sampleRate: 16000,
        },
        video: {
          facingMode: "environment",
        },
      });

      mediaStreamRef.current = stream;
      videoElement.srcObject = stream;

      // 2. Build WebSocket URL with mode + optional recipeId
      let wsUrl = `${WS_BASE_URL}/ws/live-coach?token=${encodeURIComponent(token)}&mode=${connMode}`;
      if (options?.recipeId) {
        wsUrl += `&recipeId=${options.recipeId}`;
      }
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      // 3. Setup Audio Context for capture & playback
      audioContextRef.current = new (window.AudioContext || (window as any).webkitAudioContext)({
        sampleRate: 24000, // Gemini responds in 24kHz
      });

      ws.onopen = () => {
        console.log(`[useLiveAPI] WebSocket connected (mode=${connMode})`);
      };

      ws.onmessage = async (event) => {
        const data = JSON.parse(event.data);

        // Handle connection status
        if (data.status === "connected") {
          setIsConnected(true);
          _startCapturePipelines(ws, stream, videoElement);
          return;
        }

        // Handle errors from backend
        if (data.error) {
          setError(data.error);
          return;
        }

        // Handle Gemini output transcription (what the AI says)
        if (data.text) {
          setTranscript((prev) => prev + data.text);
        }

        // Handle user input transcription (what the user says)
        if (data.inputTranscript) {
          setTranscript((prev) => prev + "\n🎤 " + data.inputTranscript);
        }

        // Handle turn completion marker
        if (data.turnComplete) {
          setTranscript((prev) => prev + "\n\n");
        }

        // Handle barge-in (user interrupted the AI)
        if (data.interrupted) {
          // Clear audio queue for snappy interruption
          nextPlayTimeRef.current = 0;
        }

        // Handle tool call results (log_food_entry, rate_recipe, etc.)
        if (data.toolCallExecuted) {
          setLastToolResult({
            toolName: data.toolCallExecuted,
            result: data.result,
          });
        }

        // Handle incoming audio (playback)
        if (data.audio) {
          _playAudioChunk(data.audio);
        }
      };

      ws.onerror = (e) => {
        console.error("[useLiveAPI] WebSocket error:", e);
        setError("WebSocket connection error");
      };

      ws.onclose = (e) => {
        console.log("[useLiveAPI] WebSocket closed:", e.code, e.reason);
        setIsConnected(false);
      };
    } catch (err: any) {
      console.error("[useLiveAPI] Start error:", err);
      setError(err.message || "Failed to start. Check camera/mic permissions.");
    }
  }, [token]);

  // --- Send Text Command to Gemini ---
  const sendText = useCallback((message: string) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ text: message }));
    }
  }, []);

  // --- Audio Capture Pipeline ---
  const _startCapturePipelines = useCallback((
    ws: WebSocket,
    stream: MediaStream,
    videoElement: HTMLVideoElement
  ) => {
    const audioCtx = audioContextRef.current!;

    // Create a separate AudioContext at 16kHz for capture
    const captureCtx = new (window.AudioContext || (window as any).webkitAudioContext)({
      sampleRate: 16000,
    });

    const source = captureCtx.createMediaStreamSource(stream);
    const processor = captureCtx.createScriptProcessor(4096, 1, 1);

    processor.onaudioprocess = (e) => {
      if (ws.readyState !== WebSocket.OPEN) return;
      const float32Data = e.inputBuffer.getChannelData(0);
      const int16Data = new Int16Array(float32Data.length);

      for (let i = 0; i < float32Data.length; i++) {
        const s = Math.max(-1, Math.min(1, float32Data[i]));
        int16Data[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
      }

      // Convert to Base64
      const uint8Data = new Uint8Array(int16Data.buffer);
      let binary = "";
      for (let i = 0; i < uint8Data.length; i++) {
        binary += String.fromCharCode(uint8Data[i]);
      }

      ws.send(JSON.stringify({ audio: btoa(binary) }));
    };

    source.connect(processor);
    processor.connect(captureCtx.destination);
    sourceNodeRef.current = source as any;
    processorRef.current = processor;

    // --- Video Capture Pipeline (1 FPS) ---
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d");

    frameIntervalRef.current = setInterval(() => {
      if (ws.readyState !== WebSocket.OPEN || !videoRef.current) return;
      canvas.width = videoElement.videoWidth;
      canvas.height = videoElement.videoHeight;
      if (canvas.width === 0 || canvas.height === 0) return;
      ctx?.drawImage(videoElement, 0, 0, canvas.width, canvas.height);

      const base64Jpeg = canvas.toDataURL("image/jpeg", 0.8).split(",")[1];
      ws.send(JSON.stringify({ image: base64Jpeg }));
    }, 1000); // 1 FPS
  }, []);

  // --- Audio Playback ---
  const _playAudioChunk = useCallback((base64Audio: string) => {
    const audioCtx = audioContextRef.current;
    if (!audioCtx) return;

    const binaryString = atob(base64Audio);
    const uint8Array = new Uint8Array(binaryString.length);
    for (let i = 0; i < binaryString.length; i++) {
      uint8Array[i] = binaryString.charCodeAt(i);
    }

    const int16Array = new Int16Array(uint8Array.buffer);
    const float32Array = new Float32Array(int16Array.length);
    for (let i = 0; i < int16Array.length; i++) {
      float32Array[i] = int16Array[i] / 32768.0;
    }

    const audioBuffer = audioCtx.createBuffer(1, float32Array.length, 24000);
    audioBuffer.getChannelData(0).set(float32Array);

    const source = audioCtx.createBufferSource();
    source.buffer = audioBuffer;
    source.connect(audioCtx.destination);

    // Seamless queuing — schedule buffers back-to-back
    const currentTime = audioCtx.currentTime;
    if (nextPlayTimeRef.current < currentTime) {
      nextPlayTimeRef.current = currentTime;
    }
    source.start(nextPlayTimeRef.current);
    nextPlayTimeRef.current += audioBuffer.duration;
  }, []);

  const stop = useCallback(() => {
    // Close WebSocket
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    // Stop all media tracks (camera + mic)
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((track) => track.stop());
      mediaStreamRef.current = null;
    }
    // Clear the video frame capture interval
    if (frameIntervalRef.current) {
      clearInterval(frameIntervalRef.current);
      frameIntervalRef.current = null;
    }
    // Disconnect audio processing nodes
    if (processorRef.current) {
      processorRef.current.disconnect();
      processorRef.current = null;
    }
    if (sourceNodeRef.current) {
      sourceNodeRef.current.disconnect();
      sourceNodeRef.current = null;
    }
    // Close AudioContext
    if (audioContextRef.current) {
      audioContextRef.current.close();
      audioContextRef.current = null;
    }
    setIsConnected(false);
    nextPlayTimeRef.current = 0;
  }, []);

  return { start, stop, sendText, isConnected, transcript, error, lastToolResult, mode };
}
