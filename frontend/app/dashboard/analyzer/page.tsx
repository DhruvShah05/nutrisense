// frontend/app/dashboard/analyzer/page.tsx
"use client";

import { useEffect, useRef, useState } from "react";
import { authClient } from "@/lib/auth-client";
import { useLiveAPI } from "@/hooks/useLiveAPI";
import { useRouter } from "next/navigation";
import { ArrowLeft, Camera, CheckCircle, ChevronUp, ChevronDown, Zap } from "lucide-react";

export default function FoodAnalyzerPage() {
  const router = useRouter();
  const { data: session, isPending } = authClient.useSession();
  const videoRef = useRef<HTMLVideoElement>(null);
  const transcriptRef = useRef<HTMLDivElement>(null);

  // Pass the session token to the hook for authenticated WebSocket connection
  const sessionToken = (session as any)?.session?.token || "";
  const { start, stop, sendText, isConnected, transcript, error, lastToolResult } = useLiveAPI(sessionToken);

  const [drawerExpanded, setDrawerExpanded] = useState(false);
  const [showLoggedToast, setShowLoggedToast] = useState(false);
  const [isEnding, setIsEnding] = useState(false);

  // Protect the route: redirect to login if not authenticated
  useEffect(() => {
    if (!isPending && !session) router.push("/");
  }, [isPending, session, router]);

  // Auto-scroll transcript to bottom
  useEffect(() => {
    if (transcriptRef.current) {
      transcriptRef.current.scrollTop = transcriptRef.current.scrollHeight;
    }
  }, [transcript]);

  // Listen for tool call results (food logged!)
  useEffect(() => {
    if (lastToolResult?.toolName === "log_food_entry" && lastToolResult.result.success) {
      setShowLoggedToast(true);
      setTimeout(() => {
        stop();
        router.push("/dashboard");
      }, 2500);
    }
  }, [lastToolResult, stop, router]);

  const handleEndSession = () => {
    setIsEnding(true);
    // Ask Gemini to finalize and log via the tool
    sendText("Please finalize the analysis. Summarize ALL food items you identified during this session with total macros, and call the log_food_entry tool to save it.");
  };

  if (isPending || !session) {
    return (
      <div style={{
        display: "flex", alignItems: "center", justifyContent: "center",
        height: "100vh", background: "#0a0a0a", color: "#e5e7eb",
        fontFamily: "'Inter', system-ui, -apple-system, sans-serif"
      }}>
        <div style={{ textAlign: "center" }}>
          <div style={{
            width: "40px", height: "40px", border: "3px solid #333",
            borderTopColor: "#3b82f6", borderRadius: "50%",
            animation: "spin 0.8s linear infinite", margin: "0 auto 1rem"
          }}/>
          <p style={{ color: "#9ca3af" }}>Loading...</p>
        </div>
        <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
      </div>
    );
  }

  return (
    <div style={{
      display: "flex", flexDirection: "column", height: "100vh",
      background: "#0a0a0a", color: "white",
      fontFamily: "'Inter', system-ui, -apple-system, sans-serif"
    }}>

      {/* ── Top Bar ── */}
      <div style={{
        padding: "0.75rem 1.25rem",
        display: "flex", justifyContent: "space-between", alignItems: "center",
        zIndex: 10,
        background: "rgba(10, 10, 10, 0.85)",
        backdropFilter: "blur(12px)",
        borderBottom: "1px solid rgba(255,255,255,0.06)"
      }}>
        <button
          onClick={() => { stop(); router.push("/dashboard"); }}
          style={{
            padding: "8px 16px", borderRadius: "8px",
            background: "rgba(255,255,255,0.06)", color: "#e5e7eb",
            border: "1px solid rgba(255,255,255,0.1)",
            cursor: "pointer", fontSize: "0.875rem",
            display: "flex", alignItems: "center", gap: "6px",
            transition: "all 0.2s ease"
          }}
        >
          <ArrowLeft size={16} /> Dashboard
        </button>

        <h3 style={{
          margin: 0, fontSize: "1rem", fontWeight: 600,
          display: "flex", alignItems: "center", gap: "8px",
          background: "linear-gradient(135deg, #60a5fa, #a78bfa)",
          WebkitBackgroundClip: "text", WebkitTextFillColor: "transparent"
        }}>
          <Camera size={18} style={{ color: "#60a5fa" }} />
          AI Food Analyzer
        </h3>

        <div style={{ display: "flex", alignItems: "center", gap: "8px", fontSize: "0.85rem" }}>
          <div style={{
            width: "8px", height: "8px", borderRadius: "50%",
            background: isConnected ? "#22c55e" : "#ef4444",
            boxShadow: isConnected ? "0 0 8px rgba(34,197,94,0.5)" : "0 0 8px rgba(239,68,68,0.4)",
            transition: "all 0.3s ease"
          }}/>
          <span style={{ color: isConnected ? "#86efac" : "#fca5a5" }}>
            {isConnected ? "Live" : "Offline"}
          </span>
        </div>
      </div>

      {/* ── Error Banner ── */}
      {error && (
        <div style={{
          padding: "12px 20px", background: "rgba(239,68,68,0.15)",
          borderBottom: "1px solid rgba(239,68,68,0.3)",
          color: "#fca5a5", fontSize: "0.875rem", textAlign: "center"
        }}>
          ⚠️ {error}
        </div>
      )}

      {/* ── Logged Toast ── */}
      {showLoggedToast && (
        <div style={{
          position: "fixed", top: "50%", left: "50%",
          transform: "translate(-50%, -50%)", zIndex: 100,
          background: "rgba(16, 185, 129, 0.95)", backdropFilter: "blur(20px)",
          borderRadius: "20px", padding: "2rem 3rem",
          display: "flex", flexDirection: "column", alignItems: "center", gap: "12px",
          boxShadow: "0 20px 60px rgba(0,0,0,0.5)",
          animation: "fadeIn 0.3s ease"
        }}>
          <CheckCircle size={48} color="white" />
          <p style={{ margin: 0, fontSize: "1.2rem", fontWeight: 600, color: "white" }}>
            Food Logged!
          </p>
          <p style={{ margin: 0, fontSize: "0.85rem", color: "rgba(255,255,255,0.8)" }}>
            {lastToolResult?.result?.food || "Nutritional data saved"}
          </p>
        </div>
      )}

      {/* ── Full Screen Camera View ── */}
      <div style={{ flex: 1, position: "relative", overflow: "hidden" }}>
        <video
          ref={videoRef}
          autoPlay
          playsInline
          muted
          style={{
            width: "100%", height: "100%", objectFit: "cover",
            filter: isConnected ? "none" : "brightness(0.5)"
          }}
        />

        {/* Subtle scan line overlay when connected */}
        {isConnected && (
          <div style={{
            position: "absolute", inset: 0, pointerEvents: "none",
            background: "repeating-linear-gradient(0deg, transparent, transparent 3px, rgba(59,130,246,0.03) 3px, rgba(59,130,246,0.03) 4px)",
          }}/>
        )}

        {/* Scanning indicator */}
        {isConnected && (
          <div style={{
            position: "absolute", top: "16px", left: "50%", transform: "translateX(-50%)",
            display: "flex", alignItems: "center", gap: "8px",
            background: "rgba(0,0,0,0.6)", backdropFilter: "blur(8px)",
            padding: "8px 16px", borderRadius: "20px",
            border: "1px solid rgba(59,130,246,0.3)"
          }}>
            <Zap size={14} style={{ color: "#60a5fa", animation: "pulse-icon 1.5s ease-in-out infinite" }} />
            <span style={{ fontSize: "0.8rem", color: "#93c5fd" }}>Analyzing your food...</span>
          </div>
        )}

        {/* ── Start / Stop Controls Overlay ── */}
        <div style={{
          position: "absolute",
          bottom: drawerExpanded ? "360px" : "160px",
          left: "50%", transform: "translateX(-50%)", zIndex: 5,
          transition: "bottom 0.3s ease"
        }}>
          {!isConnected ? (
            <button
              onClick={() => videoRef.current && start(videoRef.current, { mode: "analyzer" })}
              style={{
                padding: "16px 36px", fontSize: "1.05rem",
                borderRadius: "50px",
                background: "linear-gradient(135deg, #3b82f6, #6366f1)",
                color: "white", border: "none", cursor: "pointer",
                fontWeight: 600, letterSpacing: "0.02em",
                boxShadow: "0 4px 24px rgba(59,130,246,0.4), 0 0 40px rgba(99,102,241,0.15)",
                transition: "all 0.3s ease"
              }}
            >
              ▶ Start Analysis Session
            </button>
          ) : (
            <button
              onClick={handleEndSession}
              disabled={isEnding}
              style={{
                padding: "16px 36px", fontSize: "1.05rem",
                borderRadius: "50px",
                background: isEnding
                  ? "linear-gradient(135deg, #f59e0b, #d97706)"
                  : "linear-gradient(135deg, #ef4444, #dc2626)",
                color: "white", border: "none", cursor: isEnding ? "wait" : "pointer",
                fontWeight: 600, letterSpacing: "0.02em",
                boxShadow: "0 4px 24px rgba(239,68,68,0.4)",
                transition: "all 0.3s ease",
                animation: isEnding ? "none" : "pulse-red 2s ease-in-out infinite"
              }}
            >
              {isEnding ? "⏳ Logging..." : "⏹ End & Log Food"}
            </button>
          )}
        </div>

        {/* ── Expandable Sliding Text Drawer for Transcripts ── */}
        <div style={{
          position: "absolute", bottom: 0, width: "100%",
          height: drawerExpanded ? "340px" : "130px",
          background: "linear-gradient(to top, rgba(0,0,0,0.95) 0%, rgba(0,0,0,0.85) 70%, transparent 100%)",
          backdropFilter: "blur(16px)",
          transition: "height 0.3s ease",
          display: "flex", flexDirection: "column",
        }}>
          {/* Drawer Handle */}
          <button
            onClick={() => setDrawerExpanded(!drawerExpanded)}
            style={{
              background: "transparent", border: "none", cursor: "pointer",
              padding: "12px", display: "flex", justifyContent: "center",
              alignItems: "center", color: "#6b7280"
            }}
          >
            {drawerExpanded ? <ChevronDown size={20} /> : <ChevronUp size={20} />}
          </button>

          {/* Transcript Content */}
          <div
            ref={transcriptRef}
            style={{
              flex: 1, overflowY: "auto",
              padding: "0 1.25rem 1rem",
            }}
          >
            <p style={{
              color: "#6b7280", margin: "0 0 4px 0",
              fontSize: "0.7rem", textTransform: "uppercase",
              letterSpacing: "0.08em", fontWeight: 600
            }}>
              live transcript
            </p>
            <p style={{
              fontSize: "0.95rem", lineHeight: "1.6",
              color: "#e5e7eb", margin: 0,
              whiteSpace: "pre-wrap"
            }}>
              {transcript || (
                <span style={{ color: "#4b5563", fontStyle: "italic" }}>
                  {isConnected ? "Listening... speak or show food to the camera." : "Press Start to begin your food analysis session."}
                </span>
              )}
            </p>
          </div>
        </div>
      </div>

      {/* Animations */}
      <style>{`
        @keyframes pulse-red {
          0%, 100% { box-shadow: 0 4px 24px rgba(239,68,68,0.4); }
          50% { box-shadow: 0 4px 32px rgba(239,68,68,0.6), 0 0 20px rgba(239,68,68,0.2); }
        }
        @keyframes pulse-icon {
          0%, 100% { opacity: 1; }
          50% { opacity: 0.4; }
        }
        @keyframes fadeIn {
          from { opacity: 0; transform: translate(-50%, -50%) scale(0.8); }
          to { opacity: 1; transform: translate(-50%, -50%) scale(1); }
        }
      `}</style>
    </div>
  );
}
