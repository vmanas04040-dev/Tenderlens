import React, { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { X, CheckCircle2, AlertCircle, FileText, Maximize2 } from "lucide-react";

export default function EvidenceDrawer({ evidenceItem, onClose }) {
  const [zoomedImg, setZoomedImg] = useState(null);

  return (
    <AnimatePresence>
      {evidenceItem && (
        <>
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 z-40 bg-slate-950/40 backdrop-blur-[2px]"
          />
          <motion.aside
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", damping: 30, stiffness: 320 }}
            className="fixed right-0 top-0 z-50 flex h-full w-full max-w-lg flex-col border-l border-slate-200 bg-white shadow-2xl"
          >
            <div className="flex items-center justify-between border-b border-slate-200 bg-slate-950 px-5 py-4 text-white">
              <div className="min-w-0 pr-3">
                <div className="text-[10px] font-bold uppercase tracking-wider text-teal-400">
                  Source Provenance Inspector
                </div>
                <h3 className="truncate text-sm font-semibold text-white">
                  {evidenceItem.label || "Extracted Citation"}
                </h3>
              </div>
              <button
                type="button"
                onClick={onClose}
                className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-800 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="flex-1 space-y-4 overflow-y-auto bg-slate-50 p-5">
              {(evidenceItem.evidence || []).map((ev, idx) => (
                <div key={idx} className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="inline-flex min-w-0 items-center gap-1.5 text-xs font-semibold text-slate-900">
                      <FileText className="h-3.5 w-3.5 shrink-0 text-teal-600" />
                      <span className="truncate">{ev.file}</span>
                    </span>
                    {ev.verified ? (
                      <span className="inline-flex shrink-0 items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">
                        <CheckCircle2 className="h-3 w-3" /> Quote Verified
                      </span>
                    ) : (
                      <span className="inline-flex shrink-0 items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-700">
                        <AlertCircle className="h-3 w-3" /> Vision / Unmatched
                      </span>
                    )}
                  </div>

                  <div className="mt-1.5 flex flex-wrap gap-1.5 text-[11px]">
                    <span className="rounded bg-slate-100 px-2 py-0.5 font-medium text-slate-700">
                      {ev.page_or_sheet}
                    </span>
                    {ev.clause_or_cell && (
                      <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-slate-600">
                        {ev.clause_or_cell}
                      </span>
                    )}
                  </div>

                  <blockquote className="mt-3 rounded-lg border-l-4 border-teal-500 bg-slate-50 p-3 font-mono text-xs leading-relaxed text-slate-800">
                    “{ev.quote || "No verbatim quote captured."}”
                  </blockquote>

                  {ev.image_url && (
                    <div className="mt-4 border-t border-slate-100 pt-3">
                      <div className="mb-2 flex items-center justify-between text-[11px] font-semibold text-slate-600">
                        <span>Rendered Scanned Page / CAD Drawing</span>
                        <button
                          type="button"
                          onClick={() => setZoomedImg(ev.image_url)}
                          className="inline-flex items-center gap-1 text-teal-700 hover:underline"
                        >
                          <Maximize2 className="h-3 w-3" /> Fullscreen
                        </button>
                      </div>
                      <img
                        src={ev.image_url}
                        alt={`${ev.file} ${ev.page_or_sheet}`}
                        onClick={() => setZoomedImg(ev.image_url)}
                        className="max-h-72 w-full cursor-zoom-in rounded-lg border border-slate-200 bg-white object-contain p-1"
                      />
                    </div>
                  )}
                </div>
              ))}
            </div>
          </motion.aside>

          {zoomedImg && (
            <div
              onClick={() => setZoomedImg(null)}
              className="fixed inset-0 z-[60] flex cursor-zoom-out items-center justify-center bg-slate-950/85 p-6"
            >
              <img src={zoomedImg} alt="Zoomed source page" className="max-h-full max-w-full rounded-lg bg-white shadow-2xl" />
            </div>
          )}
        </>
      )}
    </AnimatePresence>
  );
}
