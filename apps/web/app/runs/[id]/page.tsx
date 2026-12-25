"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { getRun, getClaims } from "@/lib/api";
import { ReportView } from "@/components/report/ReportView";
import { QualityBreakdown } from "@/components/report/QualityBreakdown";
import { TrustPanel } from "@/components/report/TrustPanel";
import { ClaimsTable } from "@/components/report/ClaimsTable";
import { SourceList, type ReportSource } from "@/components/report/SourceList";
import { DownloadBar } from "@/components/report/DownloadBar";
import type { Citation, QualityBreakdown as QB, Trust, Claim } from "@/lib/types";

export default function RunPage() {
  const params = useParams<{ id: string }>();
  const runId = params?.id;
  const [topic, setTopic] = useState("");
  const [status, setStatus] = useState<string>("");
  const [report, setReport] = useState<string | null>(null);
  const [sources, setSources] = useState<ReportSource[]>([]);
  const [citations, setCitations] = useState<Citation[]>([]);
  const [breakdown, setBreakdown] = useState<QB | null>(null);
  const [flagged, setFlagged] = useState<string[]>([]);
  const [trust, setTrust] = useState<Trust | null>(null);
  const [claims, setClaims] = useState<Claim[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!runId) return;
    let cancelled = false;
    (async () => {
      try {
        const d = await getRun(runId);
        if (cancelled) return;
        setTopic(d?.run?.topic || "");
        setStatus(d?.run?.status || "");
        setReport(d?.report ?? null);
        setSources(d?.sources ?? []);
        setCitations(d?.citations ?? []);
        setBreakdown(d?.quality_breakdown ?? null);
        setFlagged(d?.flagged ?? []);
        setTrust(d?.trust ?? null);
        setError(null);
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : "Couldn't load this run.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => { cancelled = true; };
  }, [runId]);

  useEffect(() => {
    if (!runId || !report) return;
    getClaims(runId).then((d) => setClaims(d.claims ?? [])).catch(() => {});
  }, [runId, report]);

  return (
    <div className="flex flex-col gap-6">
      <header>
        <p className="page-sub" style={{ marginBottom: 8 }}>
          <Link href="/history">← History</Link>
        </p>
        <h1 className="page-title">{topic || "Research run"}</h1>
        <p className="page-sub">{status ? `Status: ${status}` : "Saved research report"}</p>
      </header>

      {loading && <div className="card" style={{ color: "var(--muted)" }}>Loading report…</div>}

      {error && (
        <div className="card" role="alert" style={{ borderColor: "var(--bad)", color: "var(--bad)" }}>
          ⚠ {error}
        </div>
      )}

      {!loading && !error && !report && (
        <div className="card" role="alert" style={{ color: "var(--muted)" }}>
          {status === "running"
            ? "This run is still in progress. Open New Research to watch a live run."
            : "No report was saved for this run."}
        </div>
      )}

      {report && runId && (
        <section className="flex flex-col gap-5">
          <div className="flex items-center justify-between flex-wrap gap-3">
            <h2 className="page-title" style={{ fontSize: 22 }}>Report</h2>
            <DownloadBar runId={runId} />
          </div>
          <ReportView markdown={report} citations={citations} />
          {breakdown && <QualityBreakdown breakdown={breakdown} />}
          <TrustPanel flagged={flagged} trust={trust ?? undefined} />
          <ClaimsTable claims={claims} />
          <SourceList sources={sources} urlStatus={trust?.url_status ?? {}} />
        </section>
      )}
    </div>
  );
}
