import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { CheckCircle2, Loader2, Circle, Clock } from "lucide-react";

const STAGES = [
  { id: 1, title: "Universal Ingestion & Scan Vision", desc: "Reading digital PDFs, expanding Excel cells, quarantining drafts, and transcribing scans" },
  { id: 2, title: "Role Classification & Cross-Refs", desc: "Detecting document roles, precedence order, and missing annexure links" },
  { id: 3, title: "Map-Reduce Pump & Condition Sweep", desc: "Extracting pump specs across every clause, isolating non-pumps & existing units" },
  { id: 4, title: "Corrigendum Precedence Engine", desc: "Applying chronological amendments and preserving audit history" },
  { id: 5, title: "Deterministic Validation & Physics", desc: "Verifying quotes, converting SI units, checking shaft power & critical floor" },
  { id: 6, title: "Building Report & Exports", desc: "Compiling Master JSON and multi-sheet Excel workbook" },
];

export default function PipelineStepper({ stage, message }) {
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    const id = setInterval(() => setElapsed((t) => t + 1), 1000);
    return () => clearInterval(id);
  }, []);

  const pct = Math.min(100, Math.round((stage / STAGES.length) * 100));

  return (
    <div className="mx-auto max-w-2xl rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
      <div className="flex items-start justify-between gap-4">
        <div>
          <span className="text-[11px] font-bold uppercase tracking-wider text-teal-700">Pipeline Active</span>
          <h2 className="mt-1 text-xl font-bold text-slate-900">Analyzing Tender Pack</h2>
          <p className="mt-1 text-xs text-slate-500">{message || "Initializing stages..."}</p>
        </div>
        <div className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 font-mono text-xs text-slate-600">
          <Clock className="h-3.5 w-3.5 text-slate-400" />
          {elapsed}s
        </div>
      </div>

      {/* Progress Bar */}
      <div className="mt-5 h-2 w-full overflow-hidden rounded-full bg-slate-100">
        <motion.div
          className="h-full rounded-full bg-teal-600"
          initial={{ width: "8%" }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.4 }}
        />
      </div>

      <div className="mt-6 space-y-2.5">
        {STAGES.map((s) => {
          const isDone = stage > s.id;
          const isActive = stage === s.id;
          return (
            <motion.div
              key={s.id}
              initial={{ opacity: 0.6 }}
              animate={{ opacity: isDone || isActive ? 1 : 0.45 }}
              className={`flex items-start gap-3 rounded-xl border px-4 py-3 ${
                isActive
                  ? "border-teal-300 bg-teal-50/50"
                  : isDone
                  ? "border-emerald-200 bg-emerald-50/30"
                  : "border-slate-100 bg-slate-50/40"
              }`}
            >
              {isDone ? (
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
              ) : isActive ? (
                <Loader2 className="mt-0.5 h-4 w-4 shrink-0 animate-spin text-teal-600" />
              ) : (
                <Circle className="mt-0.5 h-4 w-4 shrink-0 text-slate-300" />
              )}
              <div>
                <div className={`text-xs font-semibold ${isActive ? "text-slate-900" : isDone ? "text-emerald-950" : "text-slate-500"}`}>
                  {s.id}. {s.title}
                </div>
                <div className="mt-0.5 text-[11px] text-slate-500">{s.desc}</div>
              </div>
            </motion.div>
          );
        })}
      </div>
    </div>
  );
}
