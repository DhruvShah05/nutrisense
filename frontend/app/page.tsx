"use client";

import { useState } from "react";
import { authClient } from "@/lib/auth-client";
import { useRouter } from "next/navigation";

export default function Home() {
  const router = useRouter();
  const { data: session, isPending } = authClient.useSession();
  
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  // If the user is already logged in, send them to the dashboard
  if (session) {
    router.push("/dashboard");
    return null;
  }

  if (isPending) return <div style={{ padding: "2rem" }}>Loading NutriSense...</div>;

  const handleSignUp = async () => {
    await authClient.signUp.email({
      email,
      password,
      name,
    }, {
      onRequest: () => {
        setLoading(true);
        setError("");
      },
      onSuccess: () => {
        router.push("/onboarding");
      },
      onError: (ctx) => {
        setLoading(false);
        setError(ctx.error.message); // Displays the actual error from Better Auth
      },
    });
  };

  const handleSignIn = async () => {
    await authClient.signIn.email({
      email,
      password,
    }, {
      onRequest: () => {
        setLoading(true);
        setError("");
      },
      onSuccess: () => {
        router.push("/dashboard");
      },
      onError: (ctx) => {
        setLoading(false);
        setError(ctx.error.message);
      },
    });
  };

  return (
    <div style={{ padding: "2rem", maxWidth: "400px", margin: "0 auto", fontFamily: "sans-serif" }}>
      <h1>NutriSense</h1>
      <p style={{ color: "gray", marginBottom: "2rem" }}>Your AI nutritionist, always on camera.</p>
      
      {error && (
        <div style={{ background: "#fee2e2", color: "#991b1b", padding: "10px", borderRadius: "5px", marginBottom: "15px" }}>
          {error}
        </div>
      )}

      <div style={{ display: "flex", flexDirection: "column", gap: "15px" }}>
        <input 
          placeholder="Name (only for signup)" 
          value={name} 
          onChange={(e) => setName(e.target.value)} 
          style={{ padding: "10px", borderRadius: "5px", border: "1px solid #ccc" }}
        />
        <input 
          placeholder="Email" 
          type="email" 
          value={email} 
          onChange={(e) => setEmail(e.target.value)} 
          style={{ padding: "10px", borderRadius: "5px", border: "1px solid #ccc" }}
        />
        <input 
          placeholder="Password" 
          type="password" 
          value={password} 
          onChange={(e) => setPassword(e.target.value)} 
          style={{ padding: "10px", borderRadius: "5px", border: "1px solid #ccc" }}
        />
        
        <div style={{ display: "flex", gap: "10px" }}>
          <button 
            onClick={handleSignUp} 
            disabled={loading}
            style={{ flex: 1, padding: "10px", cursor: "pointer" }}
          >
            {loading ? "Processing..." : "Sign Up"}
          </button>
          <button 
            onClick={handleSignIn} 
            disabled={loading}
            style={{ flex: 1, padding: "10px", cursor: "pointer" }}
          >
            {loading ? "Processing..." : "Sign In"}
          </button>
        </div>
      </div>

      <hr style={{ margin: "20px 0" }} />

      <button 
        disabled={loading}
        onClick={() => authClient.signIn.social({ provider: "google", callbackURL: "/dashboard" })}
        style={{ width: "100%", padding: "10px", cursor: "pointer", background: "black", color: "white", border: "none", borderRadius: "5px" }}
      >
        Sign in with Google
      </button>
    </div>
  );
}
