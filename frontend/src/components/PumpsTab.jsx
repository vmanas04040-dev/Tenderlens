import React, { useMemo, useState } from "react";
import { motion } from "framer-motion";
import { FileSearch, Sparkles, Copy, Check, Search, AlertCircle } from "lucide-react";

const STATUS_BADGE = {
  amended: "bg-amber-50 text-amber-800 border-amber-300",
  derived: "bg-indigo-50 text-indigo-700 border-indigo-200",
  vision_only: "bg-sky-50 text-sky-700 border-sky-200",
  conflict: "bg-rose-50 text-rose-700 border-rose-300",
  not_stated: "bg-slate-100 text-slate-500 border-slate-200",
};

const CATEGORY_ORDER = ["hydraulic", "liquid", "moc", "driver", "installation", "site", "compliance", "other"];
const CATEGORY_TITLES = {
  hydraulic: "Hydraulic Duty & Performance",
  liquid: "Fluid & Water Quality",
  moc: "Materials of Construction (MOC)",
  driver: "Motor & Electrical Driver",
  installation: "Installation & Piping",
  site: "Site Conditions",
  compliance: "Standards & Testing",
  other: "Additional Parameters",
};

const formatParamName = (key) =>
  (key || "").replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());

const shortFile = (name) => (name && name.length > 18 ? name.slice(0, 16) + "…" : name);

const pickMetric = (pump, keys, useSI) => {
  for (const k of keys) {
    const found = (pump.parameters || []).find((p) => p.key.toLowerCase() === k);
    if (found && found.status !== "not_stated" && found.value !== "NOT STATED IN TENDER") {
      if (useSI && found.value_si != null) return `${found.value_si} ${found.unit_si || ""}`.trim();
      return `${found.value} ${found.unit_original || ""}`.trim();
    }
  }
  return "Not stated";
};

export default function PumpsTab({ pumps, onSelectEvidence }) {
  const [useSI, setUseSI] = useState(true);
  const [selectedId, setSelectedId] = useState(() => pumps[0]?.pump_id || null);
  const [paramQuery, setParamQuery] = useState("");
  const [copiedId, setCopiedId] = useState(null);

  const selectedPump = useMemo(
    () => pumps.find((p) => p.pump_id === selectedId) || pumps[0] || null,
    [pumps, selectedId]
  );

  const groupedParams = useMemo(() => {
    if (!selectedPump) return [];
    const q = paramQuery.trim().toLowerCase();
    const groups = {};
    for (const pr of selectedPump.parameters || []) {
      if (q && !pr.key.toLowerCase().includes(q) && !String(pr.value).toLowerCase().includes(q)) {
        continue;
      }
      const cat = pr.category || "other";
      (groups[cat] = groups[cat] || []).push(pr);
    }
    return CATEGORY_ORDER.filter((c) => groups[c]?.length).map((c) => ({
      category: c,
      title: CATEGORY_TITLES[c] || c,
      items: groups[c],
    }));
  }, [selectedPump, paramQuery]);

  const copySpecs = (pump) => {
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
      <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
        No new pumps were extracted from this tender pack.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Top Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-xs text-slate-500">
          Select a pump from the fleet rail on the left to inspect its full selection sheet and verified source quotes.
        </p>
        <div className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5 text-xs font-semibold shadow-2xs">
          <button
            type="button"
            onClick={() => setUseSI(true)}
            className={`rounded-md px-3 py-1.5 transition ${useSI ? "bg-slate-900 text-white" : "text-slate-600 hover:text-slate-900"}`}
          >
            SI Units (m³/h, m, kW, bar)
          </button>
          <button
            type="button"
            onClick={() => setUseSI(false)}
            className={`rounded-md px-3 py-1.5 transition ${!useSI ? "bg-slate-900 text-white" : "text-slate-600 hover:text-slate-900"}`}
          >
            Original Tender Units
          </button>
        </div>
      </div>

      {/* Master-Detail Engineering Workbench */}
      <div className="grid gap-5 lg:grid-cols-12">
        {/* Left Fleet Selector */}
        <div className="space-y-2 lg:col-span-4">
          {pumps.map((p) => {
            const isSelected = selectedPump?.pump_id === p.pump_id;
            const hasAmended = (p.parameters || []).some((pr) => pr.status === "amended");
            const hasVision = (p.parameters || []).some((pr) => pr.status === "vision_only");
            const statedHyd = (p.parameters || []).some(
              (pr) => pr.category === "hydraulic" && pr.status !== "not_stated" && pr.value !== "NOT STATED IN TENDER"
            );

            return (
              <button
                key={p.pump_id}
                type="button"
                onClick={() => setSelectedId(p.pump_id)}
                className={`w-full rounded-xl border p-3.5 text-left transition ${
                  isSelected
                    ? "border-teal-600 bg-slate-900 text-white shadow-sm"
                    : "border-slate-200 bg-white text-slate-900 hover:border-slate-300 hover:bg-slate-50/70"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span
                    className={`rounded px-2 py-0.5 font-mono text-[11px] font-bold ${
                      isSelected ? "bg-teal-500 text-slate-950" : "bg-slate-100 text-slate-800"
                    }`}
                  >
                    {p.pump_id}
                  </span>
                  <div className="flex items-center gap-1">
                    {hasAmended && (
                      <span className="rounded bg-amber-400/20 px-1.5 py-0.5 text-[10px] font-bold text-amber-400">
                        AMENDED
                      </span>
                    )}
                    {hasVision && (
                      <span className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${isSelected ? "bg-sky-400/20 text-sky-300" : "bg-sky-50 text-sky-700"}`}>
                        VISION
                      </span>
                    )}
                    {!statedHyd && (
                      <span className="rounded bg-rose-500/20 px-1.5 py-0.5 text-[10px] font-bold text-rose-400">
                        NO DS
                      </span>
                    )}
                  </div>
                </div>

                <div className="mt-2 truncate text-xs font-semibold">{p.name}</div>
                <div className={`mt-1 flex items-center justify-between text-[11px] ${isSelected ? "text-slate-300" : "text-slate-500"}`}>
                  <span>
                    Qty: <strong className={isSelected ? "text-white" : "text-slate-800"}>{p.qty?.total ?? "—"}</strong>
                    {p.qty?.working != null ? ` (${p.qty.working}W+${p.qty.standby ?? 0}S)` : ""}
                  </span>
                  <span className="font-mono">
                    {pickMetric(p, ["rated_flow", "flow", "flow_capacity", "capacity", "rated_capacity"], useSI)}
                  </span>
                </div>
              </button>
            );
          })}
        </div>

        {/* Right Selected Pump Specification Sheet */}
        {selectedPump && (
          <motion.div
            key={selectedPump.pump_id}
            initial={{ opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.15 }}
            className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs lg:col-span-8"
          >
            {/* Sheet Header */}
            <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-md bg-slate-900 px-2.5 py-0.5 font-mono text-xs font-bold text-teal-400">
                    {selectedPump.pump_id}
                  </span>
                  <h2 className="text-base font-bold text-slate-900">{selectedPump.name}</h2>
                  {selectedPump.family && (
                    <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
                      {selectedPump.family}
                    </span>
                  )}
                </div>
                <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
                  <span>
                    Quantity: <strong className="text-slate-800">{selectedPump.qty?.total ?? "Not stated"}</strong>
                    {selectedPump.qty?.working != null && ` (${selectedPump.qty.working} Working + ${selectedPump.qty.standby ?? 0} Standby)`}
                  </span>
                  {selectedPump.tags?.length > 0 && (
                    <span className="font-mono text-[11px] text-slate-600">
                      Tags: {selectedPump.tags.join(", ")}
                    </span>
                  )}
                  {selectedPump.location && <span>• {selectedPump.location}</span>}
                </div>
              </div>

              <button
                type="button"
                onClick={() => copySpecs(selectedPump)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100"
              >
                {copiedId === selectedPump.pump_id ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-emerald-600" />
                    Copied!
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5" />
                    Copy for Selection Software
                  </>
                )}
              </button>
            </div>

            {/* 4 Hero Duty Cards */}
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3">
                <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Flow / Capacity</div>
                <div className="mt-1 font-mono text-sm font-bold text-slate-900">
                  {pickMetric(selectedPump, ["rated_flow", "flow", "flow_capacity", "capacity", "rated_capacity"], useSI)}
                </div>
              </div>
              <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3">
                <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Head / Pressure</div>
                <div className="mt-1 font-mono text-sm font-bold text-slate-900">
                  {pickMetric(selectedPump, ["rated_head", "head", "total_head", "discharge_pressure"], useSI)}
                </div>
              </div>
              <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3">
                <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Motor Power</div>
                <div className="mt-1 font-mono text-sm font-bold text-slate-900">
                  {pickMetric(selectedPump, ["motor_power", "power"], useSI)}
                </div>
              </div>
              <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3">
                <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Efficiency / Voltage</div>
                <div className="mt-1 font-mono text-sm font-bold text-slate-900">
                  {pickMetric(selectedPump, ["efficiency", "pump_efficiency", "motor_voltage"], useSI)}
                </div>
              </div>
            </div>

            {/* Parameter Filter */}
            {selectedPump.parameters?.length > 0 && (
              <div className="relative">
                <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
                <input
                  type="text"
                  value={paramQuery}
                  onChange={(e) => setParamQuery(e.target.value)}
                  placeholder={`Filter ${selectedPump.parameters.length} extracted parameters...`}
                  className="w-full rounded-lg border border-slate-200 bg-slate-50/50 pl-9 pr-3 py-2 text-xs text-slate-800 focus:border-teal-600 focus:bg-white focus:outline-none"
                />
              </div>
            )}

            {/* Categorized Parameter Tables */}
            {groupedParams.length > 0 ? (
              <div className="space-y-4">
                {groupedParams.map((grp) => (
                  <div key={grp.category} className="overflow-hidden rounded-xl border border-slate-200">
                    <div className="border-b border-slate-200 bg-slate-50 px-4 py-2 text-[11px] font-bold uppercase tracking-wider text-slate-600">
                      {grp.title}
                    </div>
                    <div className="divide-y divide-slate-100">
                      {grp.items.map((param, idx) => {
                        const displayVal =
                          useSI && param.value_si != null
                            ? `${param.value_si} ${param.unit_si || ""}`
                            : `${param.value} ${param.unit_original || ""}`;
                        const badgeCls = STATUS_BADGE[param.status] || "";
                        const ev = param.evidence?.[0];
                        return (
                          <div
                            key={idx}
                            className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-xs hover:bg-slate-50/60"
                          >
                            <div className="min-w-[160px] font-medium text-slate-700">
                              {formatParamName(param.key)}
                            </div>
                            <div className="flex flex-1 flex-wrap items-center gap-2 font-mono text-slate-900">
                              <span className="font-semibold">{displayVal.trim()}</span>
                              {param.was && (
                                <span className="rounded bg-amber-100 px-1.5 py-0.5 font-sans text-[10px] font-semibold text-amber-800">
                                  was {param.was}
                                </span>
                              )}
                              {param.status !== "stated" && (
                                <span className={`rounded-full border px-2 py-0.5 font-sans text-[10px] font-bold uppercase ${badgeCls}`}>
                                  {param.status}
                                </span>
                              )}
                            </div>
                            <div>
                              {ev ? (
                                <button
                                  type="button"
                                  onClick={() =>
                                    onSelectEvidence({
                                      label: `${selectedPump.pump_id} — ${formatParamName(param.key)}`,
                                      evidence: param.evidence,
                                    })
                                  }
                                  className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-1 text-[11px] font-medium text-teal-700 hover:border-teal-300 hover:bg-teal-50"
                                >
                                  <FileSearch className="h-3 w-3" />
                                  {shortFile(ev.file)} · {ev.page_or_sheet}
                                </button>
                              ) : (
                                <span className="text-slate-300">—</span>
                              )}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-800">
                <AlertCircle className="h-4 w-4 shrink-0" />
                Data sheet missing or no matching parameters stated in tender.
              </div>
            )}

            {/* Special Technical Requirements */}
            {selectedPump.special_requirements?.length > 0 && (
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                <div className="mb-2 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-slate-700">
                  <Sparkles className="h-3.5 w-3.5 text-teal-600" />
                  Special Technical Requirements
                </div>
                <ul className="list-disc space-y-1 pl-4 text-xs leading-relaxed text-slate-600">
                  {selectedPump.special_requirements.map((sr, i) => (
                    <li key={i}>{sr}</li>
                  ))}
                </ul>
              </div>
            )}
          </motion.div>
        )}
      </div>
    </div>
  );
}
