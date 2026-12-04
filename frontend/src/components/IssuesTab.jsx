import React, { useMemo, useState } from "react";
import { AlertTriangle, ChevronDown, CheckCircle2, FileCheck2 } from "lucide-react";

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
  const [showCoverage, setShowCoverage] = useState(true);

  const order = { HIGH: 0, MEDIUM: 1, LOW: 2 };
  const sorted = [...issues].sort((a, b) => (order[a.severity] ?? 3) - (order[b.severity] ?? 3));

  const groupedCoverage = useMemo(() => {
    const groups = {};
    for (const [loc, st] of Object.entries(coverageMap)) {
      const [file, page] = loc.split("::");
      (groups[file] = groups[file] || []).push({ page: page || loc, status: st });
    }
    return Object.entries(groups);
  }, [coverageMap]);

  return (
    <div className="space-y-5">
      {!sorted.length ? (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-6 text-center text-sm font-medium text-emerald-800">
          No conflicts, quarantined sheets, or missing data sheets detected.
        </div>
      ) : (
        <div className="space-y-2.5">
          {sorted.map((iss, idx) => (
            <div
              key={idx}
              className={`flex items-start gap-3 rounded-xl border border-l-4 bg-white p-4 shadow-2xs ${
                iss.severity === "HIGH" ? "border-slate-200 border-l-rose-600" : "border-slate-200 border-l-amber-500"
              }`}
            >
              <AlertTriangle className={`mt-0.5 h-4 w-4 shrink-0 ${iss.severity === "HIGH" ? "text-rose-600" : "text-amber-500"}`} />
              <div className="flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className={`rounded px-2 py-0.5 text-[10px] font-bold uppercase ${BADGE[iss.severity] || BADGE.MEDIUM}`}>
                    {iss.severity}
                  </span>
                  <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-semibold text-slate-700">
                    {iss.type}
                  </span>
                  {iss.source_file && <span className="text-xs text-slate-500">File: {iss.source_file}</span>}
                  {iss.related_id && <span className="font-mono text-xs font-semibold text-teal-700">{iss.related_id}</span>}
                </div>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-700">{iss.message}</p>
              </div>
            </div>
          ))}
        </div>
      )}

      {groupedCoverage.length > 0 && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs">
          <button
            type="button"
            onClick={() => setShowCoverage((v) => !v)}
            className="flex w-full items-center justify-between text-xs font-bold uppercase tracking-wider text-slate-700"
          >
            <span className="inline-flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 text-emerald-600" />
              Per-File Page & Sheet Coverage Audit ({Object.keys(coverageMap).length} items)
            </span>
            <ChevronDown className={`h-4 w-4 transition-transform ${showCoverage ? "rotate-180" : ""}`} />
          </button>

          {showCoverage && (
            <div className="mt-4 space-y-3">
              {groupedCoverage.map(([file, items]) => (
                <div key={file} className="rounded-xl border border-slate-100 bg-slate-50/70 p-3">
                  <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-slate-800">
                    <FileCheck2 className="h-3.5 w-3.5 text-teal-600" />
                    {file}
                    <span className="text-[11px] font-normal text-slate-500">({items.length} pages/sheets)</span>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {items.map((it, idx) => (
                      <span
                        key={idx}
                        className={`rounded-md border px-2 py-0.5 font-mono text-[10px] font-semibold ${COV_STYLE[it.status] || "bg-slate-100 text-slate-600"}`}
                      >
                        {it.page}: {it.status.replace("_", " ")}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
