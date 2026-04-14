"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { authClient } from "@/lib/auth-client";

export default function Onboarding() {
  const router = useRouter();
  const { data: session } = authClient.useSession();
  
  const [step, setStep] = useState(1);
  const [profile, setProfile] = useState({
    goals: [] as string[],
    dietary_restrictions: [] as string[],
    cooking_skill: "beginner",
    age: "", weight: "", height: ""
  });

  const saveAndComplete = async () => {
    if (!session) return;
    
    // Hit our Python Backend to save the Shared Brain Context
    await fetch(`http://localhost:8000/api/profile/${session.user.id}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        ...profile,
        age: profile.age ? parseInt(profile.age) : null,
        weight: profile.weight ? parseFloat(profile.weight) : null,
        height: profile.height ? parseFloat(profile.height) : null,
      })
    });
    
    router.push("/dashboard");
  };

  return (
    <div style={{ padding: "2rem", maxWidth: "500px", margin: "0 auto", fontFamily: "sans-serif" }}>
      <div style={{ marginBottom: "2rem", background: "#e5e7eb", height: "8px", borderRadius: "4px" }}>
        <div style={{ width: `${(step / 4) * 100}%`, background: "#3b82f6", height: "100%", borderRadius: "4px", transition: "width 0.3s" }} />
      </div>

      {step === 1 && (
        <div>
          <h2>What is your primary goal?</h2>
          <div style={{ display: "flex", flexDirection: "column", gap: "10px", marginTop: "20px" }}>
            {["Lose Weight", "Build Muscle", "Eat Healthier", "Manage a Condition"].map(g => (
              <button 
                key={g} 
                onClick={() => setProfile({...profile, goals: [g]})}
                style={{ padding: "15px", border: "1px solid #ccc", borderRadius: "8px", background: profile.goals.includes(g) ? "#dbeafe" : "white", cursor: "pointer", textAlign: "left" }}
              >{g}</button>
            ))}
          </div>
        </div>
      )}

      {step === 2 && (
        <div>
          <h2>Any dietary restrictions?</h2>
          <p style={{ color: "gray" }}>Select all that apply.</p>
          <div style={{ display: "flex", flexWrap: "wrap", gap: "10px", marginTop: "20px" }}>
            {["Vegetarian", "Vegan", "Gluten-Free", "Dairy-Free", "Nut Allergy", "Low Sodium"].map(r => (
              <button 
                key={r} 
                onClick={() => {
                  const res = profile.dietary_restrictions.includes(r) 
                    ? profile.dietary_restrictions.filter(x => x !== r) 
                    : [...profile.dietary_restrictions, r];
                  setProfile({...profile, dietary_restrictions: res});
                }}
                style={{ padding: "10px 15px", border: "1px solid #ccc", borderRadius: "30px", background: profile.dietary_restrictions.includes(r) ? "#dbeafe" : "white", cursor: "pointer" }}
              >{r}</button>
            ))}
          </div>
        </div>
      )}

      {step === 3 && (
        <div>
          <h2>How are your cooking skills?</h2>
          <div style={{ display: "flex", flexDirection: "column", gap: "10px", marginTop: "20px" }}>
            {[
              { id: "beginner", text: "I barely cook" },
              { id: "intermediate", text: "I manage the basics" },
              { id: "regular", text: "I cook regularly" }
            ].map(s => (
              <button 
                key={s.id} 
                onClick={() => setProfile({...profile, cooking_skill: s.id})}
                style={{ padding: "15px", border: "1px solid #ccc", borderRadius: "8px", background: profile.cooking_skill === s.id ? "#dbeafe" : "white", cursor: "pointer", textAlign: "left" }}
              >{s.text}</button>
            ))}
          </div>
        </div>
      )}

      {step === 4 && (
        <div>
          <h2>Physical Stats (Optional)</h2>
          <p style={{ color: "gray" }}>This helps Gemini estimate calories accurately.</p>
          <div style={{ display: "flex", flexDirection: "column", gap: "15px", marginTop: "20px" }}>
            <input placeholder="Age" type="number" value={profile.age} onChange={e => setProfile({...profile, age: e.target.value})} style={{ padding: "10px", borderRadius: "5px", border: "1px solid #ccc" }} />
            <input placeholder="Weight (kg/lbs)" type="number" value={profile.weight} onChange={e => setProfile({...profile, weight: e.target.value})} style={{ padding: "10px", borderRadius: "5px", border: "1px solid #ccc" }} />
            <input placeholder="Height (cm/in)" type="number" value={profile.height} onChange={e => setProfile({...profile, height: e.target.value})} style={{ padding: "10px", borderRadius: "5px", border: "1px solid #ccc" }} />
          </div>
        </div>
      )}

      <div style={{ marginTop: "40px", display: "flex", justifyContent: "space-between" }}>
        {step > 1 ? <button onClick={() => setStep(step - 1)}>Back</button> : <div></div>}
        {step < 4 ? (
          <button onClick={() => setStep(step + 1)} style={{ padding: "10px 20px", background: "black", color: "white", borderRadius: "5px" }}>Next</button>
        ) : (
          <button onClick={saveAndComplete} style={{ padding: "10px 20px", background: "#3b82f6", color: "white", borderRadius: "5px" }}>Finish</button>
        )}
      </div>
    </div>
  );
}
