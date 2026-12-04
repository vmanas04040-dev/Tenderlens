import React, { useState } from "react";
import { AlertTriangle, ChevronDown, CheckCircle2 } from "lucide-react";

const BADGE = {
  HIGH: "bg-rose-600 text-white",
  MEDIUM: "bg-amber-500 text-white",
  LOW: "bg-slate-500 text-white",
};

const COV_STYLE = {
  digital_extracted: "bg-emerald-50 text-emerald-700 border-emerald-200",
  vision_transcribed: "bg-sky-50 text-sky-700 border-sky-200",
  quarantined: "bg-amber-50 text-amber-800 border-amber-200",
  not_read: "bg-rose-50 text-rose-700 border-rose-200",
};

export default function IssuesTab({ issues, coverageMap = {} }) {
  const [showCoverage, setShowCoverage] = useState(false);

  const order = { HIGH: 0, MEDIUM: 1, LOW: 2 };
  const sorted = [...issues].sort((a, b) => (order[a.severity] ?? 3) - (order[b.severity] ?? 3));
  const covEntries = Object.entries(coverageMap);

  return (
    <div className="space-y-4">
      {!sorted.length ? (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-6 text-center text-sm font-medium text-emerald-800">
          No conflicts, quarantined sheets, or missing data sheets detected.
        </div>
      ) : (
        <div className="space-y-2.5">
          {sorted.map((iss, idx) => (
            <div key={idx} className="flex items-start gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
              <AlertTriangle className={`mt-0.5 h-4 w-4 shrink-0 ${iss.severity === "HIGH" ? "text-rose-600" : "text-amber-500"}`} />
              <div className="flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className={`rounded px-2 py-0.5 text-[10px] font-bold uppercase ${BADGE[iss.severity] || BADGE.MEDIUM}`}>
                    {iss.severity}
                  </span>
                  <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] text-slate-700">
                    {iss.type}
                  </span>
                  {iss.source_file && <span className="text-xs text-slate-500">File: {iss.source_file}</span>}
                  {iss.related_id && <span className="text-xs font-medium text-indigo-700">ID: {iss.related_id}</span>}
                </div>
                <p className="mt-1.5 text-xs text-slate-700">{iss.message}</p>
              </div>
            </div>
          ))}
        </div>
      )}

      {covEntries.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <button
            type="button"
            onClick={() => setShowCoverage((v) => !v)}
            className="flex w-full items-center justify-between text-xs font-semibold text-slate-700"
          >
            <span className="inline-flex items-center gap-1.5">
              <CheckCircle2 className="h-4 w-4 text-emerald-600" />
              Per-Page & Sheet Coverage Map ({covEntries.length} items verified)
            </span>
            <ChevronDown className={`h-4 w-4 transition-transform ${showCoverage ? "rotate-180" : ""}`} />
          </button>
          {showCoverage && (
            <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {covEntries.map(([loc, st]) => (
                <div key={loc} className="flex items-center justify-between gap-2 rounded-lg border border-slate-100 bg-slate-50 px-2.5 py-1.5 text-[11px]">
                  <span className="truncate font-mono text-slate-700" title={loc}>{loc}</span>
                  <span className={`shrink-0 rounded border px-1.5 py-0.5 text-[10px] font-semibold ${COV_STYLE[st] || "bg-slate-100 text-slate-600"}`}>
                    {st}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
