import { ImageResponse } from "next/og";

export const size = { width: 1200, height: 630 };
export const contentType = "image/png";
export const alt = "FindIntern — Find internships you can actually get, free and open source";

export default function OpenGraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          padding: "64px 72px",
          background: "linear-gradient(135deg, #09090b 0%, #111827 55%, #1e1b4b 100%)",
          color: "#ffffff",
          fontFamily: "sans-serif",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "18px" }}>
          <div
            style={{
              width: "56px",
              height: "56px",
              borderRadius: "16px",
              background: "#4f46e5",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              fontSize: "24px",
              fontWeight: 800,
              letterSpacing: "-0.03em",
            }}
          >
            FI
          </div>
          <span style={{ fontSize: "30px", fontWeight: 700, letterSpacing: "-0.02em" }}>
            FindIntern
          </span>
          <span
            style={{
              marginLeft: "auto",
              borderRadius: "999px",
              border: "1px solid rgba(255,255,255,0.18)",
              background: "rgba(255,255,255,0.08)",
              padding: "8px 18px",
              fontSize: "20px",
              color: "#c7d2fe",
            }}
          >
            Free &amp; Open Source
          </span>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: "20px", maxWidth: "960px" }}>
          <div
            style={{
              fontSize: "64px",
              fontWeight: 800,
              lineHeight: 1.08,
              letterSpacing: "-0.03em",
            }}
          >
            Find internships you can actually get.
          </div>
          <div style={{ fontSize: "28px", lineHeight: 1.38, color: "#a1a1aa" }}>
            Checks Internshala &amp; company career boards, flags scams, tailors your resume from
            confirmed facts only, and tracks every application.
          </div>
        </div>

        <div style={{ display: "flex", gap: "14px", fontSize: "20px", color: "#e4e4e7" }}>
          {[
            "No fake resume claims",
            "Duplicates merged",
            "Scam flags",
            "You stay in control",
          ].map((label) => (
            <div
              key={label}
              style={{
                borderRadius: "999px",
                border: "1px solid rgba(255,255,255,0.16)",
                background: "rgba(255,255,255,0.06)",
                padding: "10px 20px",
                display: "flex",
              }}
            >
              {label}
            </div>
          ))}
        </div>
      </div>
    ),
    { ...size },
  );
}
