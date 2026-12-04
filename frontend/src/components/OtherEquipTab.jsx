import React from "react";

export default function OtherEquipTab({ otherEquipment, existingEquipment }) {
  return (
    <div className="grid gap-6 md:grid-cols-2">
      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <h3 className="text-sm font-semibold text-slate-900">
          Other Non-Pump Equipment ({otherEquipment.length})
        </h3>
        <p className="mt-0.5 text-xs text-slate-500">
          Valves, blowers, cranes, and panels isolated so they never mix with pump selection.
        </p>
        <div className="mt-4 space-y-2">
          {otherEquipment.length ? otherEquipment.map((item, i) => (
            <div key={i} className="rounded-lg border border-slate-100 bg-slate-50 p-3 text-xs">
              <div className="font-semibold text-slate-800">{item.name} {item.qty ? `(${item.qty})` : ""}</div>
              <div className="mt-0.5 text-slate-500">{item.reason} • {item.source_file}</div>
            </div>
          )) : <p className="text-xs italic text-slate-400">None detected.</p>}
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <h3 className="text-sm font-semibold text-slate-900">
          Existing Site Pumps ({existingEquipment.length})
        </h3>
        <p className="mt-0.5 text-xs text-slate-500">
          Reference-only existing installations excluded from new pump supply counts.
        </p>
        <div className="mt-4 space-y-2">
          {existingEquipment.length ? existingEquipment.map((item, i) => (
            <div key={i} className="rounded-lg border border-slate-100 bg-slate-50 p-3 text-xs">
              <div className="font-semibold text-slate-800">{item.name} {item.qty ? `(${item.qty})` : ""}</div>
              <div className="mt-0.5 text-slate-500">{item.reason} • {item.source_file}</div>
            </div>
          )) : <p className="text-xs italic text-slate-400">None detected.</p>}
        </div>
      </div>
    </div>
  );
}
