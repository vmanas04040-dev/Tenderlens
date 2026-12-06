import React, { useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";

import { TenderLensMark } from "./components/Logo.jsx";

import UploadZone from "./components/UploadZone.jsx";
import PipelineStepper from "./components/PipelineStepper.jsx";
import SummaryHeader from "./components/SummaryHeader.jsx";
import PumpsTab from "./components/PumpsTab.jsx";
import ConditionsTab from "./components/ConditionsTab.jsx";
import IssuesTab from "./components/IssuesTab.jsx";
import OtherEquipTab from "./components/OtherEquipTab.jsx";
import EvidenceDrawer from "./components/EvidenceDrawer.jsx";

export default function App() {
  const [jobId, setJobId] = useState(null);
  const [jobStatus, setJobStatus] = useState(null);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [activeTab, setActiveTab] = useState("pumps");
  const [evidenceItem, setEvidenceItem] = useState(null);

  const handleAnalyze = async (files, apiKey) => {
    setError("");
    setIsSubmitting(true);
    try {
      const form = new FormData();
      files.forEach((f) => form.append("files", f));
      const headers = {};
      if (apiKey && apiKey.trim()) headers["X-Gemini-API-Key"] = apiKey.trim();

      const res = await fetch("/api/analyze", { method: "POST", headers, body: form });
      if (!res.ok) throw new Error(await res.text());
      const data = await res.json();
      setJobId(data.job_id);
      setJobStatus({ status: "running", stage: 1, message: "Starting pipeline..." });
    } catch (err) {
      setError(err.message || "Failed to start analysis.");
    } finally {
      setIsSubmitting(false);
    }
  };

  useEffect(() => {
    if (!jobId || result) return;
    let consecutiveFailures = 0;
    const timer = setInterval(async () => {
      try {
        const res = await fetch(`/api/status/${jobId}`);
        if (res.status === 404) {
          setError("Previous analysis job was cleared (server restarted). Please upload your tender pack again.");
          setJobId(null);
          setJobStatus(null);
          clearInterval(timer);
          return;
        }
        if (!res.ok) {
          consecutiveFailures += 1;
          if (consecutiveFailures >= 10) {
            setError("Server returned repeated errors while checking job status. Please try again.");
            clearInterval(timer);
          }
          return;
        }
        consecutiveFailures = 0;
        const data = await res.json();
        setJobStatus(data);
        if (data.status === "completed" && data.result) {
          setResult(data.result);
          clearInterval(timer);
        } else if (data.status === "failed") {
          setError(data.error || "Analysis failed.");
          clearInterval(timer);
        }
      } catch {
        consecutiveFailures += 1;
        if (consecutiveFailures >= 10) {
          setError("Lost connection to TenderLens server. Please check that the server is running and retry.");
          clearInterval(timer);
        }
      }
    }, 1200);
    return () => clearInterval(timer);
  }, [jobId, result]);

  const resetAll = () => {
    setJobId(null);
    setJobStatus(null);
    setResult(null);
    setError("");
    setEvidenceItem(null);
    setActiveTab("pumps");
  };

  const tabs = result
    ? [
        { id: "pumps", label: "Pump Workbench", count: result.pumps.length },
        { id: "conditions", label: "Bid Conditions & Risks", count: result.conditions.length },
        { id: "issues", label: "Conflicts & Coverage", count: result.issues.length },
        { id: "other", label: "Isolated Equipment", count: result.other_equipment.length + result.existing_equipment.length },
      ]
    : [];

  return (
    <div className="min-h-screen bg-[#F4F6F9]">
      {/* Architectural Top Bar */}
      <header className="sticky top-0 z-30 border-b border-slate-800 bg-slate-950 text-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-3">
          <div className="flex items-center gap-3">
            <TenderLensMark className="h-9 w-9 shrink-0 rounded-lg shadow-xs ring-1 ring-teal-500/30" />
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-bold tracking-tight text-white">TenderLens</span>
                <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] text-teal-400">v1.0</span>
              </div>
              <span className="hidden text-[11px] text-slate-400 sm:block">
                Industrial Pump Tender Intelligence
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3 text-[11px] text-slate-300">
            <span className="hidden rounded-full border border-slate-800 bg-slate-900 px-3 py-1 sm:inline-flex">
              Quote-Verified • SI Normalized • DB-Ready
            </span>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-6 py-7">
        {error && (
          <div className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-800">
            <span>{error}</span>
            <button
              type="button"
              onClick={resetAll}
              className="shrink-0 rounded-lg border border-rose-300 bg-white px-3 py-1.5 text-xs font-semibold text-rose-800 transition hover:bg-rose-100"
            >
              Try Another Pack
            </button>
          </div>
        )}

        {!jobId && <UploadZone onAnalyze={handleAnalyze} isSubmitting={isSubmitting} />}

        {jobId && !result && jobStatus?.status !== "failed" && (
          <PipelineStepper stage={jobStatus?.stage || 1} message={jobStatus?.message} />
        )}

        {result && (
          <div className="space-y-6">
            <SummaryHeader data={result} jobId={jobId} onReset={resetAll} onJumpTab={setActiveTab} />

            {/* Pill Tab Bar */}
            <div className="flex flex-wrap gap-1.5 rounded-xl border border-slate-200 bg-white p-1.5 shadow-2xs">
              {tabs.map((t) => {
                const active = activeTab === t.id;
                return (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setActiveTab(t.id)}
                    className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-semibold transition ${
                      active ? "bg-slate-900 text-white shadow-2xs" : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                    }`}
                  >
                    <span>{t.label}</span>
                    <span
                      className={`rounded-full px-1.5 py-0.5 font-mono text-[10px] ${
                        active ? "bg-teal-500 text-slate-950" : "bg-slate-200/80 text-slate-700"
                      }`}
                    >
                      {t.count}
                    </span>
                  </button>
                );
              })}
            </div>

            <AnimatePresence mode="wait">
              <motion.div
                key={activeTab}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                transition={{ duration: 0.15 }}
              >
                {activeTab === "pumps" && <PumpsTab pumps={result.pumps} onSelectEvidence={setEvidenceItem} />}
                {activeTab === "conditions" && <ConditionsTab conditions={result.conditions} onSelectEvidence={setEvidenceItem} />}
                {activeTab === "issues" && <IssuesTab issues={result.issues} coverageMap={result.coverage_map} />}
                {activeTab === "other" && (
                  <OtherEquipTab
                    otherEquipment={result.other_equipment}
                    existingEquipment={result.existing_equipment}
                  />
                )}
              </motion.div>
            </AnimatePresence>
          </div>
        )}
      </main>

      <EvidenceDrawer evidenceItem={evidenceItem} onClose={() => setEvidenceItem(null)} />
    </div>
  );
}
