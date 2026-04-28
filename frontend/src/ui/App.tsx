import { useEffect, useMemo, useState } from "react";

type JobStatus = {
  job_id: string;
  status: string;
  counts?: Record<string, number>;
};

const apiBase = (import.meta as any).env?.VITE_API_BASE ?? "http://localhost:8000";

export function App() {
  const [jobId, setJobId] = useState<string>("");
  const [data, setData] = useState<JobStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [jobs, setJobs] = useState<Array<{ job_id: string; created_at: string; counts?: Record<string, number> }>>(
    []
  );

  const statusUrl = useMemo(
    () => (jobId ? `${apiBase}/ingest/${encodeURIComponent(jobId)}` : null),
    [jobId]
  );

  useEffect(() => {
    let cancelled = false;
    const tickJobs = async () => {
      try {
        const res = await fetch(`${apiBase}/ingest`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const json = (await res.json()) as { jobs: Array<{ job_id: string; created_at: string }> };
        if (!cancelled) {
          setJobs(json.jobs ?? []);
          if (!jobId && json.jobs?.length) setJobId(json.jobs[0].job_id);
          setError(null);
        }
      } catch (e: any) {
        if (!cancelled) setError(e?.message ?? "Failed");
      }
    };
    tickJobs();
    const t = setInterval(tickJobs, 3000);
    return () => {
      cancelled = true;
      clearInterval(t);
    };
  }, [apiBase, jobId]);

  useEffect(() => {
    if (!statusUrl) return;
    let cancelled = false;
    const tickStatus = async () => {
      try {
        const res = await fetch(statusUrl);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const json = (await res.json()) as JobStatus;
        if (!cancelled) setData(json);
      } catch (e: any) {
        if (!cancelled) setError(e?.message ?? "Failed");
      }
    };
    tickStatus();
    const t = setInterval(tickStatus, 2000);
    return () => {
      cancelled = true;
      clearInterval(t);
    };
  }, [statusUrl]);

  return (
    <div style={{ fontFamily: "ui-sans-serif, system-ui", padding: 24, maxWidth: 1100, margin: "0 auto" }}>
      <h2 style={{ margin: 0 }}>InsightForge</h2>
      <p style={{ marginTop: 8, opacity: 0.8 }}>Day 1 progress dashboard (polling).</p>

      <div style={{ display: "grid", gridTemplateColumns: "340px 1fr", gap: 16, marginTop: 16 }}>
        <div style={{ border: "1px solid #eee", borderRadius: 12, padding: 12 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
            <div style={{ fontWeight: 700 }}>Ingestion jobs</div>
            <div style={{ fontSize: 12, opacity: 0.7 }}>API: {apiBase}</div>
          </div>
          <div style={{ marginTop: 10, display: "flex", flexDirection: "column", gap: 8, maxHeight: 420, overflow: "auto" }}>
            {jobs.length === 0 ? (
              <div style={{ fontSize: 12, opacity: 0.7 }}>No jobs yet.</div>
            ) : (
              jobs.map((j) => {
                const selected = j.job_id === jobId;
                const failed = j.counts?.failed ?? 0;
                const completed = j.counts?.completed ?? 0;
                return (
                  <button
                    key={j.job_id}
                    onClick={() => setJobId(j.job_id)}
                    style={{
                      textAlign: "left",
                      padding: 10,
                      borderRadius: 10,
                      border: selected ? "1px solid #4f46e5" : "1px solid #eee",
                      background: selected ? "#eef2ff" : "white",
                      cursor: "pointer"
                    }}
                  >
                    <div style={{ fontSize: 12, opacity: 0.7 }}>{new Date(j.created_at).toLocaleString()}</div>
                    <div style={{ display: "flex", gap: 8, alignItems: "center", marginTop: 2 }}>
                      <div style={{ fontFamily: "ui-monospace, SFMono-Regular", fontSize: 12, flex: 1 }}>
                        {j.job_id}
                      </div>
                      {failed > 0 ? (
                        <span style={{ fontSize: 12, color: "crimson" }}>failed:{failed}</span>
                      ) : (
                        <span style={{ fontSize: 12, opacity: 0.7 }}>done:{completed}</span>
                      )}
                    </div>
                  </button>
                );
              })
            )}
          </div>

          <div style={{ marginTop: 12 }}>
            <label style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              <span style={{ fontSize: 12, opacity: 0.7 }}>Jump to job ID</span>
              <input
                value={jobId}
                onChange={(e) => setJobId(e.target.value)}
                placeholder="paste job UUID"
                style={{ padding: "10px 12px", borderRadius: 8, border: "1px solid #ddd" }}
              />
            </label>
          </div>
        </div>

        <div style={{ border: "1px solid #eee", borderRadius: 12, padding: 12 }}>
          <div style={{ fontWeight: 700 }}>Selected job</div>

          {error ? (
            <div style={{ marginTop: 12, color: "crimson" }}>Error: {error}</div>
          ) : (
            <pre style={{ marginTop: 12, padding: 16, background: "#0b1020", color: "#e7eaf3", borderRadius: 12 }}>
              {JSON.stringify(data, null, 2)}
            </pre>
          )}
        </div>
      </div>
    </div>
  );
}

