import React from "react";
import { FileJson, FileSpreadsheet, AlertTriangle, ShieldAlert, GitCommitHorizontal, Gauge, CalendarClock } from "lucide-react";

export default function SummaryHeader({ data, jobId, onReset }) {
  const totalUnits = data.pumps.reduce((acc, p) => acc + (p.qty?.total || 0), 0);
  const criticalCount = data.conditions.filter((c) => c.severity === "CRITICAL").length;
  const amendmentCount = data.amendments.length;
  const issueCount = data.issues.length;

  const timelineEvents = data.conditions
    .filter((c) => c.category === "deadline" || c.deadline_iso)
    .slice(0, 6);

  const kpis = [
    { label: "Pump Groups / Units", value: `${data.pumps.length} / ${totalUnits}`, icon: Gauge, tone: "text-slate-900 bg-slate-100" },
    { label: "Critical Disqualifiers", value: criticalCount, icon: ShieldAlert, tone: "text-rose-700 bg-rose-50" },
    { label: "Corrigendum Overrides", value: amendmentCount, icon: GitCommitHorizontal, tone: "text-amber-700 bg-amber-50" },
    { label: "Issues & Conflicts", value: issueCount, icon: AlertTriangle, tone: "text-amber-800 bg-amber-50" },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-bold text-slate-900">Tender Analysis Report</h1>
            <span className="rounded-md bg-slate-200 px-2 py-0.5 text-xs font-mono text-slate-700">
              {data.tender_id}
            </span>
            <span className="rounded-md border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700">
              AI: {data.provider_used}
            </span>
          </div>
          <p className="mt-0.5 text-xs text-slate-500">
            {data.files.length} files processed • Precedence: {data.precedence_order.slice(0, 5).join(" → ")}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <a
            href={`/api/export/${jobId}/json`}
            download="tenderlens_output.json"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <FileJson className="h-4 w-4 text-indigo-600" />
            Export JSON
          </a>
          <a
            href={`/api/export/${jobId}/excel`}
            download="tenderlens_report.xlsx"
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-2 text-xs font-medium text-white hover:bg-slate-800"
          >
            <FileSpreadsheet className="h-4 w-4 text-emerald-400" />
            Export Excel
          </a>
          <button
            type="button"
            onClick={onReset}
            className="rounded-lg border border-slate-200 bg-slate-100 px-3 py-2 text-xs font-medium text-slate-600 hover:bg-slate-200"
          >
            New Tender
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {kpis.map((k) => {
          const Icon = k.icon;
          return (
            <div key={k.label} className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500">{k.label}</span>
                <span className={`rounded-lg p-1.5 ${k.tone}`}>
                  <Icon className="h-4 w-4" />
                </span>
              </div>
              <div className="mt-2 text-2xl font-bold text-slate-900">{k.value}</div>
            </div>
          );
        })}
      </div>

      {timelineEvents.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-2xs">
          <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-slate-700">
            <CalendarClock className="h-3.5 w-3.5 text-indigo-600" />
            Bid Timeline & Key Dates
          </div>
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {timelineEvents.map((ev) => (
              <div key={ev.id} className="flex items-start justify-between gap-2 rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-xs">
                <div className="min-w-0">
                  <div className="truncate font-semibold text-slate-800">{ev.title}</div>
                  <div className="truncate text-[11px] text-slate-500">{ev.deadline_iso || ev.detail}</div>
                </div>
                {ev.status === "amended" && (
                  <span className="shrink-0 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
                    AMENDED
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
