import { ImageResponse } from "next/og";

export const size = { width: 1200, height: 630 };
export const contentType = "image/png";
export const alt = "FindIntern: your resume in, internships out. Free and open source.";

/** The link preview: the site's own colours, mark and headline. */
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
          padding: "72px 80px",
          background: "#f2f2f7",
          color: "#1d1d1f",
          fontFamily: "sans-serif",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "18px" }}>
          <div
            style={{
              width: "60px",
              height: "60px",
              borderRadius: "16px",
              background: "linear-gradient(180deg, #3d9bff 0%, #0062e6 100%)",
              color: "#fff",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              fontSize: "26px",
              fontWeight: 800,
            }}
          >
            FI
          </div>
          <span style={{ fontSize: "32px", fontWeight: 700, letterSpacing: "-0.02em" }}>FindIntern</span>
        </div>

        <div style={{ display: "flex", flexDirection: "column", fontSize: "96px", fontWeight: 800, lineHeight: 1.02, letterSpacing: "-0.045em" }}>
          <span>Your resume in.</span>
          <span style={{ color: "#007aff" }}>Internships out.</span>
        </div>

        <div style={{ display: "flex", fontSize: "28px", color: "rgba(60,60,67,0.72)" }}>
          Internships and fresher jobs matched to your resume. Free and open source.
        </div>
      </div>
    ),
    { ...size },
  );
}
