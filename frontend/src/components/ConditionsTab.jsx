import React, { useState } from "react";
import { ShieldAlert, FileSearch, Search, Landmark, CalendarClock } from "lucide-react";

const SEVERITY_STYLE = {
  CRITICAL: "border-rose-300 bg-rose-50/70 text-rose-950",
  IMPORTANT: "border-amber-200 bg-amber-50/40 text-amber-950",
  ROUTINE: "border-slate-200 bg-white text-slate-800",
};

const formatINR = (amount) =>
  typeof amount === "number" ? `₹${amount.toLocaleString("en-IN")}` : null;

export default function ConditionsTab({ conditions, onSelectEvidence }) {
  const [category, setCategory] = useState("all");
  const [query, setQuery] = useState("");

  const critical = conditions.filter((c) => c.severity === "CRITICAL");
  const deposits = conditions.filter((c) => c.category === "deposit_emd" || c.amount_inr != null);
  const deadlines = conditions.filter((c) => c.category === "deadline" || c.deadline_iso != null);
  const categories = ["all", ...Array.from(new Set(conditions.map((c) => c.category)))];

  const filtered = conditions.filter((c) => {
    if (category !== "all" && c.category !== category) return false;
    if (query.trim()) {
      const q = query.toLowerCase();
      return c.title.toLowerCase().includes(q) || c.detail.toLowerCase().includes(q);
    }
    return true;
  });

  return (
    <div className="space-y-5">
      {critical.length > 0 && (
        <div className="rounded-xl border border-rose-300 bg-rose-50 p-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-rose-900">
            <ShieldAlert className="h-4 w-4 text-rose-600" />
            {critical.length} Critical Disqualifying Condition(s) — Consequence-Verified
          </div>
          <ul className="mt-2 space-y-1.5 text-xs text-rose-800">
            {critical.map((c) => (
              <li key={c.id} className="flex items-start justify-between gap-3">
                <span>• <strong>{c.title}:</strong> {c.detail}</span>
                {c.evidence?.length > 0 && (
                  <button
                    type="button"
                    onClick={() => onSelectEvidence({ label: c.title, evidence: c.evidence })}
                    className="shrink-0 text-[11px] font-medium underline hover:text-rose-950"
                  >
                    Source
                  </button>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}

      {(deposits.length > 0 || deadlines.length > 0) && (
        <div className="grid gap-4 md:grid-cols-2">
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
            <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-slate-800">
              <Landmark className="h-4 w-4 text-indigo-600" />
              Deposits, Fees & Guarantees ({deposits.length})
            </div>
            <div className="space-y-2">
              {deposits.map((d) => (
                <div key={d.id} className="flex items-start justify-between gap-2 rounded-lg bg-slate-50 px-3 py-2 text-xs">
                  <div>
                    <div className="font-semibold text-slate-800">{d.title}</div>
                    <div className="text-[11px] text-slate-600">{d.detail}</div>
                  </div>
                  {d.amount_inr != null && (
                    <span className="shrink-0 rounded-md bg-indigo-50 px-2 py-0.5 font-mono text-[11px] font-semibold text-indigo-800">
                      {formatINR(d.amount_inr)}
                    </span>
                  )}
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
            <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-slate-800">
              <CalendarClock className="h-4 w-4 text-amber-600" />
              Deadlines & Milestones ({deadlines.length})
            </div>
            <div className="space-y-2">
              {deadlines.map((dl) => (
                <div key={dl.id} className="flex items-start justify-between gap-2 rounded-lg bg-slate-50 px-3 py-2 text-xs">
                  <div>
                    <div className="font-semibold text-slate-800">{dl.title}</div>
                    <div className="text-[11px] text-slate-600">{dl.detail}</div>
                  </div>
                  {dl.deadline_iso && (
                    <span className="shrink-0 rounded-md bg-amber-50 px-2 py-0.5 font-mono text-[11px] font-semibold text-amber-800">
                      {dl.deadline_iso.slice(0, 16).replace("T", " ")}
                    </span>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1.5">
          {categories.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setCategory(cat)}
              className={`rounded-lg px-2.5 py-1 text-xs font-medium capitalize transition ${
                category === cat ? "bg-slate-900 text-white" : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
              }`}
            >
              {cat.replace("_", " ")}
            </button>
          ))}
        </div>
        <div className="relative">
          <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search conditions..."
            className="rounded-lg border border-slate-200 bg-white pl-8 pr-3 py-1.5 text-xs focus:border-indigo-500 focus:outline-none"
          />
        </div>
      </div>

      <div className="space-y-2.5">
        {filtered.map((c) => (
          <div key={c.id} className={`rounded-xl border p-4 ${SEVERITY_STYLE[c.severity] || SEVERITY_STYLE.ROUTINE}`}>
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className={`rounded px-2 py-0.5 text-[10px] font-bold uppercase ${
                  c.severity === "CRITICAL" ? "bg-rose-600 text-white" : c.severity === "IMPORTANT" ? "bg-amber-500 text-white" : "bg-slate-200 text-slate-700"
                }`}>
                  {c.severity}
                </span>
                <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">{c.category}</span>
                <h4 className="text-sm font-semibold">{c.title}</h4>
                {c.status === "amended" && (
                  <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
                    AMENDED {c.was ? `(was ${c.was})` : ""}
                  </span>
                )}
              </div>
              {c.evidence?.length > 0 && (
                <button
                  type="button"
                  onClick={() => onSelectEvidence({ label: c.title, evidence: c.evidence })}
                  className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-1 text-[11px] font-medium text-indigo-700 hover:bg-indigo-50"
                >
                  <FileSearch className="h-3 w-3" />
                  {c.evidence[0].file} ({c.evidence[0].page_or_sheet})
                </button>
              )}
            </div>
            <p className="mt-1.5 text-xs leading-relaxed opacity-90">{c.detail}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
