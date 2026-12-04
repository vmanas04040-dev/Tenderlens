import React from "react";
import {
  FileJson,
  FileSpreadsheet,
  AlertTriangle,
  ShieldAlert,
  GitCommitHorizontal,
  Gauge,
  CalendarClock,
  RotateCcw,
} from "lucide-react";

export default function SummaryHeader({ data, jobId, onReset, onJumpTab }) {
  const totalUnits = data.pumps.reduce((acc, p) => acc + (p.qty?.total || 0), 0);
  const criticalCount = data.conditions.filter((c) => c.severity === "CRITICAL").length;
  const amendmentCount = data.amendments.length;
  const highIssues = data.issues.filter((i) => i.severity === "HIGH").length;

  const timelineEvents = data.conditions
    .filter((c) => c.category === "deadline" || c.deadline_iso)
    .slice(0, 6);

  const kpis = [
    {
      label: "New Pumps / Units",
      value: `${data.pumps.length} / ${totalUnits}`,
      sub: "Isolated from non-pumps",
      icon: Gauge,
      accent: "border-l-teal-600",
      iconCls: "bg-teal-50 text-teal-700",
      tab: "pumps",
    },
    {
      label: "Critical Disqualifiers",
      value: criticalCount,
      sub: "Consequence-verified clauses",
      icon: ShieldAlert,
      accent: "border-l-rose-600",
      iconCls: "bg-rose-50 text-rose-700",
      tab: "conditions",
    },
    {
      label: "Corrigendum Patches",
      value: amendmentCount,
      sub: "Audit history preserved",
      icon: GitCommitHorizontal,
      accent: "border-l-amber-500",
      iconCls: "bg-amber-50 text-amber-700",
      tab: "pumps",
    },
    {
      label: "Issues & Warnings",
      value: data.issues.length,
      sub: `${highIssues} high-severity flag(s)`,
      icon: AlertTriangle,
      accent: "border-l-amber-600",
      iconCls: "bg-amber-50 text-amber-800",
      tab: "issues",
    },
  ];

  return (
    <div className="space-y-4">
      {/* Top Action Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white px-5 py-4 shadow-2xs">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-lg font-bold tracking-tight text-slate-900">Tender Analysis Report</h1>
            <span className="rounded-md border border-slate-200 bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-medium text-slate-700">
              ID: {data.tender_id}
            </span>
            <span className="rounded-md border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">
              Engine: {data.provider_used}
            </span>
          </div>
          <p className="mt-1 truncate text-xs text-slate-500">
            {data.files.length} source files • Precedence: {data.precedence_order.slice(0, 5).join(" → ")}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <a
            href={`/api/export/${jobId}/json`}
            download="tenderlens_output.json"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50"
          >
            <FileJson className="h-3.5 w-3.5 text-teal-700" />
            Master JSON
          </a>
          <a
            href={`/api/export/${jobId}/excel`}
            download="tenderlens_report.xlsx"
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-teal-700"
          >
            <FileSpreadsheet className="h-3.5 w-3.5 text-emerald-400" />
            Excel Report
          </a>
          <button
            type="button"
            onClick={onReset}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-600 transition hover:bg-slate-100"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            New Pack
          </button>
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {kpis.map((k) => {
          const Icon = k.icon;
          return (
            <button
              key={k.label}
              type="button"
              onClick={() => onJumpTab(k.tab)}
              className={`rounded-xl border border-slate-200 border-l-4 ${k.accent} bg-white p-4 text-left shadow-2xs transition hover:border-slate-300 hover:shadow-xs`}
            >
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">{k.label}</span>
                <span className={`rounded-lg p-1.5 ${k.iconCls}`}>
                  <Icon className="h-4 w-4" />
                </span>
              </div>
              <div className="mt-2 font-mono text-2xl font-bold text-slate-900">{k.value}</div>
              <div className="mt-0.5 text-[11px] text-slate-500">{k.sub}</div>
            </button>
          );
        })}
      </div>

      {/* Bid Timeline Strip */}
      {timelineEvents.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white px-5 py-3.5 shadow-2xs">
          <div className="mb-2.5 flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-slate-600">
            <CalendarClock className="h-3.5 w-3.5 text-teal-600" />
            Bid Timeline & Key Milestones
          </div>
          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
            {timelineEvents.map((ev) => (
              <div
                key={ev.id}
                className={`flex items-start justify-between gap-2 rounded-lg border px-3 py-2 text-xs ${
                  ev.status === "amended" ? "border-amber-200 bg-amber-50/40" : "border-slate-100 bg-slate-50/70"
                }`}
              >
                <div className="min-w-0">
                  <div className="truncate font-semibold text-slate-800">{ev.title}</div>
                  <div className="mt-0.5 truncate font-mono text-[11px] text-slate-600">
                    {ev.deadline_iso ? ev.deadline_iso.slice(0, 16).replace("T", " ") : ev.detail}
                  </div>
                </div>
                {ev.status === "amended" && (
                  <span className="shrink-0 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold text-amber-800">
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
