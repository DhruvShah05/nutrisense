"use client";

import { Home, ChefHat, Camera, Clock, User, Mic } from "lucide-react";
import { useRouter, usePathname } from "next/navigation";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();

  const navItems = [
    { icon: <Home size={24} />, label: "Home", path: "/dashboard" },
    { icon: <ChefHat size={24} />, label: "Cook", path: "/dashboard/cook" },
    { icon: <Camera size={24} />, label: "Analyze", path: "/dashboard/analyzer" },
    { icon: <Clock size={24} />, label: "History", path: "/dashboard/history" },
    { icon: <User size={24} />, label: "Profile", path: "/dashboard/profile" },
  ];

  return (
    <div style={{ paddingBottom: "80px", minHeight: "100vh", position: "relative" }}>
      {/* Main Content */}
      <main>{children}</main>

      {/* Global Floating Mic Button (Ask Anything) */}
      <button 
        onClick={() => router.push("/dashboard/ask")}
        style={{
          position: "fixed", bottom: "90px", right: "20px", width: "60px", height: "60px",
          borderRadius: "50%", background: "#3b82f6", color: "white", border: "none",
          boxShadow: "0 4px 10px rgba(0,0,0,0.3)", display: "flex", justifyContent: "center",
          alignItems: "center", cursor: "pointer", zIndex: 50
        }}
      >
        <Mic size={28} />
      </button>

      {/* Persistent Bottom Navigation */}
      <nav style={{
        position: "fixed", bottom: 0, width: "100%", height: "70px", background: "white",
        borderTop: "1px solid #e5e7eb", display: "flex", justifyContent: "space-around",
        alignItems: "center", zIndex: 40
      }}>
        {navItems.map((item) => (
          <div 
            key={item.label}
            onClick={() => router.push(item.path)}
            style={{ 
              display: "flex", flexDirection: "column", alignItems: "center", cursor: "pointer",
              color: pathname === item.path ? "#3b82f6" : "#6b7280"
            }}
          >
            {item.icon}
            <span style={{ fontSize: "10px", marginTop: "4px" }}>{item.label}</span>
          </div>
        ))}
      </nav>
    </div>
  );
}
