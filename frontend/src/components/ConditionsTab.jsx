import React, { useState } from "react";
import { ShieldAlert, FileSearch, Search, Landmark, CalendarClock } from "lucide-react";

const SEVERITY_ACCENT = {
  CRITICAL: "border-l-4 border-l-rose-600 border-rose-200 bg-rose-50/40",
  IMPORTANT: "border-l-4 border-l-amber-500 border-amber-200 bg-amber-50/20",
  ROUTINE: "border-l-4 border-l-slate-300 border-slate-200 bg-white",
};

const formatINR = (amount) =>
  typeof amount === "number" ? `₹${amount.toLocaleString("en-IN")}` : null;

export default function ConditionsTab({ conditions, onSelectEvidence }) {
  const [category, setCategory] = useState("all");
  const [severityFilter, setSeverityFilter] = useState("all");
  const [query, setQuery] = useState("");

  const critical = conditions.filter((c) => c.severity === "CRITICAL");
  const deposits = conditions.filter((c) => c.category === "deposit_emd" || c.amount_inr != null);
  const deadlines = conditions.filter((c) => c.category === "deadline" || c.deadline_iso != null);
  const categories = ["all", ...Array.from(new Set(conditions.map((c) => c.category)))];

  const filtered = conditions.filter((c) => {
    if (category !== "all" && c.category !== category) return false;
    if (severityFilter === "CRITICAL" && c.severity !== "CRITICAL") return false;
    if (severityFilter === "AMENDED" && c.status !== "amended") return false;
    if (query.trim()) {
      const q = query.toLowerCase();
      return c.title.toLowerCase().includes(q) || c.detail.toLowerCase().includes(q);
    }
    return true;
  });

  return (
    <div className="space-y-5">
      {critical.length > 0 && (
        <div className="rounded-2xl border border-rose-300 bg-rose-50 p-5 shadow-2xs">
          <div className="flex items-center gap-2 text-sm font-bold text-rose-900">
            <ShieldAlert className="h-4 w-4 text-rose-600" />
            {critical.length} Critical Disqualifying Condition(s) — Consequence-Verified
          </div>
          <p className="mt-0.5 text-xs text-rose-700">
            Missing any item below carries an explicit rejection, forfeiture, or blacklisting penalty in the tender text.
          </p>
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            {critical.map((c) => (
              <div key={c.id} className="flex items-start justify-between gap-2 rounded-lg border border-rose-200 bg-white px-3 py-2 text-xs text-rose-950">
                <span>
                  <strong className="font-semibold">{c.title}:</strong> {c.detail}
                </span>
                {c.evidence?.length > 0 && (
                  <button
                    type="button"
                    onClick={() => onSelectEvidence({ label: c.title, evidence: c.evidence })}
                    className="shrink-0 font-semibold text-rose-700 underline hover:text-rose-950"
                  >
                    Cite
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {(deposits.length > 0 || deadlines.length > 0) && (
        <div className="grid gap-4 md:grid-cols-2">
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
            <div className="mb-3 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-700">
              <Landmark className="h-4 w-4 text-teal-600" />
              Deposits, Fees & Guarantees ({deposits.length})
            </div>
            <div className="space-y-2">
              {deposits.map((d) => (
                <div key={d.id} className="flex items-start justify-between gap-2 rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-xs">
                  <div>
                    <div className="font-semibold text-slate-800">{d.title}</div>
                    <div className="text-[11px] text-slate-600">{d.detail}</div>
                  </div>
                  {d.amount_inr != null && (
                    <span className="shrink-0 rounded-md bg-teal-50 px-2 py-0.5 font-mono text-[11px] font-bold text-teal-800">
                      {formatINR(d.amount_inr)}
                    </span>
                  )}
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
            <div className="mb-3 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-700">
              <CalendarClock className="h-4 w-4 text-amber-600" />
              Deadlines & Milestones ({deadlines.length})
            </div>
            <div className="space-y-2">
              {deadlines.map((dl) => (
                <div key={dl.id} className="flex items-start justify-between gap-2 rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-xs">
                  <div>
                    <div className="font-semibold text-slate-800">{dl.title}</div>
                    <div className="text-[11px] text-slate-600">{dl.detail}</div>
                  </div>
                  {dl.deadline_iso && (
                    <span className="shrink-0 rounded-md bg-amber-50 px-2 py-0.5 font-mono text-[11px] font-bold text-amber-800">
                      {dl.deadline_iso.slice(0, 16).replace("T", " ")}
                    </span>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-3">
        <div className="flex flex-wrap items-center gap-1.5">
          {["all", "CRITICAL", "AMENDED"].map((sv) => (
            <button
              key={sv}
              type="button"
              onClick={() => setSeverityFilter(sv)}
              className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition ${
                severityFilter === sv ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"
              }`}
            >
              {sv === "all" ? "All Severities" : sv}
            </button>
          ))}
          <span className="mx-1 h-4 w-px bg-slate-200" />
          {categories.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setCategory(cat)}
              className={`rounded-lg px-2.5 py-1 text-xs font-medium capitalize transition ${
                category === cat ? "bg-teal-700 text-white" : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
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
            placeholder="Search clauses..."
            className="rounded-lg border border-slate-200 bg-slate-50 pl-8 pr-3 py-1.5 text-xs focus:border-teal-600 focus:bg-white focus:outline-none"
          />
        </div>
      </div>

      {/* Condition Cards */}
      <div className="space-y-2.5">
        {filtered.map((c) => (
          <div key={c.id} className={`rounded-xl border p-4 shadow-2xs ${SEVERITY_ACCENT[c.severity] || SEVERITY_ACCENT.ROUTINE}`}>
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className={`rounded px-2 py-0.5 text-[10px] font-bold uppercase ${
                  c.severity === "CRITICAL" ? "bg-rose-600 text-white" : c.severity === "IMPORTANT" ? "bg-amber-500 text-white" : "bg-slate-200 text-slate-700"
                }`}>
                  {c.severity}
                </span>
                <span className="font-mono text-[11px] font-semibold uppercase tracking-wide text-slate-500">{c.category}</span>
                <h4 className="text-sm font-bold text-slate-900">{c.title}</h4>
                {c.status === "amended" && (
                  <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold text-amber-800">
                    AMENDED {c.was ? `(was ${c.was})` : ""}
                  </span>
                )}
              </div>
              {c.evidence?.length > 0 && (
                <button
                  type="button"
                  onClick={() => onSelectEvidence({ label: c.title, evidence: c.evidence })}
                  className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-teal-700 hover:border-teal-300 hover:bg-teal-50"
                >
                  <FileSearch className="h-3 w-3" />
                  {c.evidence[0].file} · {c.evidence[0].page_or_sheet}
                </button>
              )}
            </div>
            <p className="mt-1.5 text-xs leading-relaxed text-slate-700">{c.detail}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
