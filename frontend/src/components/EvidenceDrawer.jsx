import React from "react";
import { AnimatePresence, motion } from "framer-motion";
import { X, CheckCircle2, AlertCircle, FileText } from "lucide-react";

export default function EvidenceDrawer({ evidenceItem, onClose }) {
  return (
    <AnimatePresence>
      {evidenceItem && (
        <>
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 z-40 bg-slate-900/30 backdrop-blur-[1px]"
          />
          <motion.aside
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", damping: 28, stiffness: 280 }}
            className="fixed right-0 top-0 z-50 flex h-full w-full max-w-md flex-col border-l border-slate-200 bg-white shadow-2xl"
          >
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
              <div>
                <h3 className="text-sm font-semibold text-slate-900">Source Evidence</h3>
                <p className="text-xs text-slate-500">{evidenceItem.label || "Extracted Citation"}</p>
              </div>
              <button onClick={onClose} className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100">
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="flex-1 space-y-4 overflow-y-auto p-5">
              {(evidenceItem.evidence || []).map((ev, idx) => (
                <div key={idx} className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                  <div className="flex items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-800">
                      <FileText className="h-3.5 w-3.5 text-indigo-600" />
                      {ev.file}
                    </span>
                    {ev.verified ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
                        <CheckCircle2 className="h-3 w-3" /> Verified
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 border border-amber-200 px-2 py-0.5 text-[11px] font-medium text-amber-700">
                        <AlertCircle className="h-3 w-3" /> Unverified / Vision
                      </span>
                    )}
                  </div>
                  <div className="mt-1 text-xs text-slate-500">
                    Location: <span className="font-medium text-slate-700">{ev.page_or_sheet}</span>
                    {ev.clause_or_cell ? ` • ${ev.clause_or_cell}` : ""}
                  </div>
                  <blockquote className="mt-3 rounded-lg border-l-4 border-indigo-500 bg-white p-3 text-xs leading-relaxed text-slate-700">
                    “{ev.quote || "No verbatim quote captured."}”
                  </blockquote>
                </div>
              ))}
            </div>
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  );
}
