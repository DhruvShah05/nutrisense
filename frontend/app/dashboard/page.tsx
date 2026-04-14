"use client";

import { useEffect, useState } from "react";
import { authClient } from "@/lib/auth-client";
import { useRouter } from "next/navigation";
import AppLayout from "@/components/AppLayout";
import { Camera, ChefHat, ShoppingCart, MessageCircle } from "lucide-react";

export default function Dashboard() {
  const router = useRouter();
  const { data: session, isPending } = authClient.useSession();
  const [insight, setInsight] = useState("Loading your morning insight...");

  useEffect(() => {
    if (!isPending && !session) {
      router.push("/");
    } else if (session) {
      // Fetch the "Yesterday Effect" insight from our Python backend
      fetch(`http://localhost:8000/api/insight/yesterday/${session.user.id}`)
        .then(res => res.json())
        .then(data => setInsight(data.insight))
        .catch(() => setInsight("Good morning! Ready to make some great choices today?"));
    }
  }, [isPending, session, router]);

  if (isPending || !session) return <div>Loading...</div>;

  return (
    <AppLayout>
      <div style={{ padding: "2rem", fontFamily: "sans-serif", maxWidth: "800px", margin: "0 auto" }}>
        
        {/* Daily Snapshot Card */}
        <div style={{ background: "linear-gradient(135deg, #eff6ff 0%, #dbeafe 100%)", padding: "1.5rem", borderRadius: "15px", marginBottom: "2rem", boxShadow: "0 2px 10px rgba(0,0,0,0.05)" }}>
          <h2 style={{ margin: "0 0 10px 0", color: "#1e3a8a" }}>Good morning, {session.user.name.split(' ')[0]} 👋</h2>
          <p style={{ color: "#3b82f6", margin: 0, lineHeight: "1.5" }}>
            {insight}
          </p>
        </div>

        {/* Four Quick Action Cards */}
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
          
          <div onClick={() => router.push("/dashboard/analyzer")} style={{ background: "white", border: "1px solid #e5e7eb", padding: "1.5rem", borderRadius: "15px", cursor: "pointer", display: "flex", flexDirection: "column", gap: "10px", boxShadow: "0 1px 3px rgba(0,0,0,0.05)" }}>
            <div style={{ background: "#f3f4f6", width: "40px", height: "40px", borderRadius: "50%", display: "flex", alignItems: "center", justifyContent: "center", color: "#4b5563" }}><Camera size={20}/></div>
            <h3 style={{ margin: 0, fontSize: "1.1rem" }}>Analyze Food</h3>
            <p style={{ margin: 0, fontSize: "0.8rem", color: "gray" }}>Scan any meal or label</p>
          </div>

          <div onClick={() => router.push("/dashboard/cook")} style={{ background: "white", border: "1px solid #e5e7eb", padding: "1.5rem", borderRadius: "15px", cursor: "pointer", display: "flex", flexDirection: "column", gap: "10px", boxShadow: "0 1px 3px rgba(0,0,0,0.05)" }}>
            <div style={{ background: "#fef3c7", width: "40px", height: "40px", borderRadius: "50%", display: "flex", alignItems: "center", justifyContent: "center", color: "#d97706" }}><ChefHat size={20}/></div>
            <h3 style={{ margin: 0, fontSize: "1.1rem" }}>Cook with AI</h3>
            <p style={{ margin: 0, fontSize: "0.8rem", color: "gray" }}>Live cooking coach</p>
          </div>

          <div onClick={() => router.push("/dashboard/shopping")} style={{ background: "white", border: "1px solid #e5e7eb", padding: "1.5rem", borderRadius: "15px", cursor: "pointer", display: "flex", flexDirection: "column", gap: "10px", boxShadow: "0 1px 3px rgba(0,0,0,0.05)" }}>
            <div style={{ background: "#d1fae5", width: "40px", height: "40px", borderRadius: "50%", display: "flex", alignItems: "center", justifyContent: "center", color: "#059669" }}><ShoppingCart size={20}/></div>
            <h3 style={{ margin: 0, fontSize: "1.1rem" }}>Shop Smart</h3>
            <p style={{ margin: 0, fontSize: "0.8rem", color: "gray" }}>Scan items in-store</p>
          </div>

          <div onClick={() => router.push("/dashboard/ask")} style={{ background: "white", border: "1px solid #e5e7eb", padding: "1.5rem", borderRadius: "15px", cursor: "pointer", display: "flex", flexDirection: "column", gap: "10px", boxShadow: "0 1px 3px rgba(0,0,0,0.05)" }}>
            <div style={{ background: "#e0e7ff", width: "40px", height: "40px", borderRadius: "50%", display: "flex", alignItems: "center", justifyContent: "center", color: "#4f46e5" }}><MessageCircle size={20}/></div>
            <h3 style={{ margin: 0, fontSize: "1.1rem" }}>Ask Anything</h3>
            <p style={{ margin: 0, fontSize: "0.8rem", color: "gray" }}>Global nutrition chat</p>
          </div>

        </div>
      </div>
    </AppLayout>
  );
}
