import React from "react";
import { Wrench, History } from "lucide-react";

export default function OtherEquipTab({ otherEquipment, existingEquipment }) {
  return (
    <div className="grid gap-5 md:grid-cols-2">
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-100 text-slate-700">
            <Wrench className="h-4 w-4" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-slate-900">
              Non-Pump Balance of Plant ({otherEquipment.length})
            </h3>
            <p className="text-xs text-slate-500">
              Valves, blowers, cranes, and electrical panels isolated from pump selection.
            </p>
          </div>
        </div>
        <div className="mt-4 space-y-2">
          {otherEquipment.length ? (
            otherEquipment.map((item, i) => (
              <div key={i} className="rounded-xl border border-slate-100 bg-slate-50/70 p-3 text-xs">
                <div className="font-semibold text-slate-800">
                  {item.name} {item.qty ? `(${item.qty})` : ""}
                </div>
                <div className="mt-0.5 text-[11px] text-slate-500">
                  {item.reason} • <span className="font-mono">{item.source_file}</span>
                </div>
              </div>
            ))
          ) : (
            <p className="text-xs italic text-slate-400">No non-pump equipment listed.</p>
          )}
        </div>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-amber-50 text-amber-700">
            <History className="h-4 w-4" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-slate-900">
              Existing Site Pumps ({existingEquipment.length})
            </h3>
            <p className="text-xs text-slate-500">
              Reference-only site installations excluded from new pump supply quantities.
            </p>
          </div>
        </div>
        <div className="mt-4 space-y-2">
          {existingEquipment.length ? (
            existingEquipment.map((item, i) => (
              <div key={i} className="rounded-xl border border-slate-100 bg-slate-50/70 p-3 text-xs">
                <div className="font-semibold text-slate-800">
                  {item.name} {item.qty ? `(${item.qty})` : ""}
                </div>
                <div className="mt-0.5 text-[11px] text-slate-500">
                  {item.reason} • <span className="font-mono">{item.source_file}</span>
                </div>
              </div>
            ))
          ) : (
            <p className="text-xs italic text-slate-400">No existing site pumps listed.</p>
          )}
        </div>
      </div>
    </div>
  );
}
