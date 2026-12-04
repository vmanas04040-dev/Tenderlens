import React from "react";
import { motion } from "framer-motion";
import { CheckCircle2, Loader2, Circle } from "lucide-react";

const STAGES = [
  { id: 1, label: "Universal Ingestion & Scan Vision" },
  { id: 2, label: "Role Classification & Cross-Refs" },
  { id: 3, label: "Pump & Condition Extraction" },
  { id: 4, label: "Corrigendum Precedence Engine" },
  { id: 5, label: "Deterministic Validation & Physics" },
  { id: 6, label: "Finalizing JSON & Excel Report" },
];

export default function PipelineStepper({ stage, message }) {
  return (
    <div className="mx-auto max-w-2xl rounded-2xl border border-slate-200 bg-white p-8 shadow-xs">
      <h2 className="text-lg font-semibold text-slate-900">Analyzing Tender Pack...</h2>
      <p className="mt-1 text-sm text-slate-500">{message || "Processing documents..."}</p>

      <div className="mt-6 space-y-3">
        {STAGES.map((s) => {
          const isDone = stage > s.id;
          const isActive = stage === s.id;
          return (
            <motion.div
              key={s.id}
              initial={{ opacity: 0.5, x: -4 }}
              animate={{ opacity: isDone || isActive ? 1 : 0.45, x: 0 }}
              className={`flex items-center gap-3 rounded-xl border px-4 py-3 ${
                isActive
                  ? "border-indigo-200 bg-indigo-50/60"
                  : isDone
                  ? "border-emerald-200 bg-emerald-50/40"
                  : "border-slate-100 bg-slate-50/50"
              }`}
            >
              {isDone ? (
                <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-600" />
              ) : isActive ? (
                <Loader2 className="h-5 w-5 shrink-0 animate-spin text-indigo-600" />
              ) : (
                <Circle className="h-5 w-5 shrink-0 text-slate-300" />
              )}
              <span className={`text-sm font-medium ${isActive ? "text-indigo-950" : isDone ? "text-emerald-950" : "text-slate-500"}`}>
                Stage {s.id}: {s.label}
              </span>
            </motion.div>
          );
        })}
      </div>
    </div>
  );
}
