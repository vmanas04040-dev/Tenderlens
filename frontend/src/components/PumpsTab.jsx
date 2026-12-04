import React, { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { ChevronDown, FileSearch, Sparkles, Copy, Check, ChevronsUpDown } from "lucide-react";

const STATUS_BADGE = {
  amended: "bg-amber-50 text-amber-800 border-amber-300",
  derived: "bg-indigo-50 text-indigo-700 border-indigo-200",
  vision_only: "bg-sky-50 text-sky-700 border-sky-200",
  conflict: "bg-rose-50 text-rose-700 border-rose-300",
  not_stated: "bg-slate-100 text-slate-500 border-slate-200",
};

const formatParamName = (key) =>
  (key || "")
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());

const shortFile = (name) => (name && name.length > 18 ? name.slice(0, 16) + "…" : name);

export default function PumpsTab({ pumps, onSelectEvidence }) {
  const [useSI, setUseSI] = useState(true);
  const [openIds, setOpenIds] = useState(() => new Set(pumps.slice(0, 2).map((p) => p.pump_id)));
  const [copiedId, setCopiedId] = useState(null);

  const toggle = (id) => {
    setOpenIds((prev) => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });
  };

  const toggleAll = () => {
    if (openIds.size === pumps.length) {
      setOpenIds(new Set());
    } else {
      setOpenIds(new Set(pumps.map((p) => p.pump_id)));
    }
  };

  const copySpecs = (e, pump) => {
    e.stopPropagation();
    const lines = [
      `${pump.pump_id}: ${pump.name}`,
      `Qty: ${pump.qty?.total ?? "N/A"} (${pump.qty?.working ?? "?"}W + ${pump.qty?.standby ?? "?"}S)`,
      ...(pump.parameters || []).map((p) => {
        const v = useSI && p.value_si != null ? `${p.value_si} ${p.unit_si || ""}` : `${p.value} ${p.unit_original || ""}`;
        return `- ${formatParamName(p.key)}: ${v.trim()}`;
      }),
    ];
    navigator.clipboard.writeText(lines.join("\n"));
    setCopiedId(pump.pump_id);
    setTimeout(() => setCopiedId(null), 1800);
  };

  if (!pumps.length) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
        No new pumps were extracted from this tender pack.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs text-slate-500">
          Click any citation pill to inspect the exact source quote, or copy specs for pump selection software.
        </p>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={toggleAll}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50"
          >
            <ChevronsUpDown className="h-3.5 w-3.5" />
            {openIds.size === pumps.length ? "Collapse All" : "Expand All"}
          </button>
          <div className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5 text-xs font-medium">
            <button
              type="button"
              onClick={() => setUseSI(true)}
              className={`rounded-md px-3 py-1 transition ${useSI ? "bg-slate-900 text-white" : "text-slate-600"}`}
            >
              SI Units
            </button>
            <button
              type="button"
              onClick={() => setUseSI(false)}
              className={`rounded-md px-3 py-1 transition ${!useSI ? "bg-slate-900 text-white" : "text-slate-600"}`}
            >
              Original Units
            </button>
          </div>
        </div>
      </div>

      {pumps.map((pump) => {
        const isOpen = openIds.has(pump.pump_id);
        const isCopied = copiedId === pump.pump_id;
        return (
          <div key={pump.pump_id} className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-2xs">
            <div
              onClick={() => toggle(pump.pump_id)}
              className="flex cursor-pointer items-center justify-between px-5 py-4 text-left hover:bg-slate-50/70"
            >
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-md bg-slate-900 px-2 py-0.5 text-xs font-mono font-semibold text-white">
                    {pump.pump_id}
                  </span>
                  <h3 className="text-sm font-semibold text-slate-900">{pump.name}</h3>
                  {pump.family && (
                    <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
                      {pump.family}
                    </span>
                  )}
                </div>
                <div className="mt-1 text-xs text-slate-500">
                  Qty: <span className="font-medium text-slate-800">{pump.qty?.total ?? "Not stated"}</span>
                  {pump.qty?.working != null && ` (${pump.qty.working}W + ${pump.qty.standby ?? 0}S)`}
                  {pump.tags?.length > 0 && ` • Tags: ${pump.tags.join(", ")}`}
                  {pump.location && ` • ${pump.location}`}
                </div>
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={(e) => copySpecs(e, pump)}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-600 hover:bg-slate-100"
                >
                  {isCopied ? <Check className="h-3 w-3 text-emerald-600" /> : <Copy className="h-3 w-3" />}
                  {isCopied ? "Copied" : "Copy Specs"}
                </button>
                <ChevronDown className={`h-4 w-4 text-slate-400 transition-transform ${isOpen ? "rotate-180" : ""}`} />
              </div>
            </div>

            <AnimatePresence initial={false}>
              {isOpen && (
                <motion.div
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: "auto", opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  transition={{ duration: 0.2 }}
                  className="border-t border-slate-100 px-5 py-4"
                >
                  {pump.parameters?.length > 0 ? (
                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-xs">
                        <thead>
                          <tr className="border-b border-slate-200 text-slate-500">
                            <th className="pb-2 font-medium">Category</th>
                            <th className="pb-2 font-medium">Parameter</th>
                            <th className="pb-2 font-medium">Value</th>
                            <th className="pb-2 font-medium">Status</th>
                            <th className="pb-2 font-medium text-right">Evidence</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {pump.parameters.map((param, idx) => {
                            const displayVal =
                              useSI && param.value_si != null
                                ? `${param.value_si} ${param.unit_si || ""}`
                                : `${param.value} ${param.unit_original || ""}`;
                            const badgeCls = STATUS_BADGE[param.status] || "";
                            const ev = param.evidence?.[0];
                            return (
                              <tr key={idx} className="hover:bg-slate-50/70">
                                <td className="py-2.5 pr-3 uppercase tracking-wider text-[10px] font-semibold text-slate-400">
                                  {param.category}
                                </td>
                                <td className="py-2.5 pr-3 font-medium text-slate-800">
                                  {formatParamName(param.key)}
                                </td>
                                <td className="py-2.5 pr-3 font-mono text-slate-900">
                                  {displayVal.trim()}
                                  {param.was && (
                                    <span className="ml-2 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] text-amber-800">
                                      was {param.was}
                                    </span>
                                  )}
                                </td>
                                <td className="py-2.5 pr-3">
                                  {param.status !== "stated" ? (
                                    <span className={`inline-block rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase ${badgeCls}`}>
                                      {param.status}
                                    </span>
                                  ) : (
                                    <span className="text-slate-400">stated</span>
                                  )}
                                </td>
                                <td className="py-2.5 text-right">
                                  {ev ? (
                                    <button
                                      type="button"
                                      onClick={() => onSelectEvidence({ label: `${pump.pump_id} — ${formatParamName(param.key)}`, evidence: param.evidence })}
                                      className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-1 text-[11px] font-medium text-indigo-700 hover:bg-indigo-50"
                                    >
                                      <FileSearch className="h-3 w-3" />
                                      {shortFile(ev.file)} · {ev.page_or_sheet}
                                    </button>
                                  ) : (
                                    <span className="text-slate-300">—</span>
                                  )}
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <p className="text-xs italic text-slate-500">
                      Data sheet missing — no detailed parameters stated in tender.
                    </p>
                  )}

                  {pump.special_requirements?.length > 0 && (
                    <div className="mt-4 rounded-lg bg-slate-50 p-3">
                      <div className="mb-1 flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                        <Sparkles className="h-3.5 w-3.5 text-indigo-600" />
                        Special Requirements
                      </div>
                      <ul className="list-disc space-y-1 pl-4 text-xs text-slate-600">
                        {pump.special_requirements.map((sr, i) => (
                          <li key={i}>{sr}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        );
      })}
    </div>
  );
}
