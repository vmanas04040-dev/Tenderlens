import React, { useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Layers } from "lucide-react";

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
    const timer = setInterval(async () => {
      try {
        const res = await fetch(`/api/status/${jobId}`);
        if (!res.ok) return;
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
        // retry next tick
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
        { id: "pumps", label: `Pumps (${result.pumps.length})` },
        { id: "conditions", label: `Conditions (${result.conditions.length})` },
        { id: "issues", label: `Issues & Conflicts (${result.issues.length})` },
        { id: "other", label: `Other & Existing (${result.other_equipment.length + result.existing_equipment.length})` },
      ]
    : [];

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-3.5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-white">
              <Layers className="h-4 w-4" />
            </div>
            <div>
              <span className="text-sm font-bold tracking-tight text-slate-900">TenderLens</span>
              <span className="ml-2 text-xs text-slate-400">Pump Tender Extractor</span>
            </div>
          </div>
          <span className="text-xs text-slate-400">Citation-Verified • SI Normalized</span>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-6 py-8">
        {error && (
          <div className="mb-6 rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-800">
            {error}
          </div>
        )}

        {!jobId && <UploadZone onAnalyze={handleAnalyze} isSubmitting={isSubmitting} />}

        {jobId && !result && jobStatus?.status !== "failed" && (
          <PipelineStepper stage={jobStatus?.stage || 1} message={jobStatus?.message} />
        )}

        {result && (
          <div className="space-y-6">
            <SummaryHeader data={result} jobId={jobId} onReset={resetAll} />

            <div className="flex flex-wrap gap-1 border-b border-slate-200">
              {tabs.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setActiveTab(t.id)}
                  className={`border-b-2 px-4 py-2.5 text-xs font-semibold transition ${
                    activeTab === t.id
                      ? "border-slate-900 text-slate-900"
                      : "border-transparent text-slate-500 hover:text-slate-800"
                  }`}
                >
                  {t.label}
                </button>
              ))}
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
