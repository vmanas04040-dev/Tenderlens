import React, { useRef, useState } from "react";
import { motion } from "framer-motion";
import {
  FileText,
  FileSpreadsheet,
  Image as ImageIcon,
  Archive,
  KeyRound,
  ChevronDown,
  X,
  ArrowRight,
  ShieldCheck,
  GitCompareArrows,
  Scale,
} from "lucide-react";
import { TenderLensMark } from "./Logo.jsx";

const FILE_BADGE = (name) => {
  const lower = name.toLowerCase();
  if (lower.endsWith(".zip")) return { icon: Archive, color: "bg-amber-50 text-amber-800 border-amber-200", label: "ZIP" };
  if (lower.endsWith(".pdf")) return { icon: FileText, color: "bg-rose-50 text-rose-700 border-rose-200", label: "PDF" };
  if (lower.endsWith(".xlsx") || lower.endsWith(".xlsm")) return { icon: FileSpreadsheet, color: "bg-emerald-50 text-emerald-700 border-emerald-200", label: "XLSX" };
  return { icon: ImageIcon, color: "bg-sky-50 text-sky-700 border-sky-200", label: "IMG" };
};

const formatBytes = (bytes) => {
  if (!bytes) return "";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
};

const CAPABILITIES = [
  {
    icon: GitCompareArrows,
    title: "Corrigendum Precedence",
    desc: "Applies amendments over NIT/BOQ specs chronologically and logs every 'was -> now' diff.",
  },
  {
    icon: ShieldCheck,
    title: "Quote-Locked & Zero Guess",
    desc: "Missing data sheets stay explicitly 'Not Stated'; every metric is verified against source text.",
  },
  {
    icon: Scale,
    title: "SI & Physics Validation",
    desc: "Normalizes LPS/LPM/LPH to m³/h, checks hydraulic shaft power, and quarantines draft sheets.",
  },
];

export default function UploadZone({ onAnalyze, isSubmitting }) {
  const inputRef = useRef(null);
  const [files, setFiles] = useState([]);
  const [isDragging, setIsDragging] = useState(false);
  const [showKeyBox, setShowKeyBox] = useState(false);
  const [apiKey, setApiKey] = useState("");

  const addFiles = (incoming) => {
    const arr = Array.from(incoming || []);
    setFiles((prev) => {
      const existing = new Set(prev.map((f) => f.name + f.size));
      return [...prev, ...arr.filter((f) => !existing.has(f.name + f.size))];
    });
  };

  const removeFile = (idx) => setFiles((prev) => prev.filter((_, i) => i !== idx));

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    addFiles(e.dataTransfer.files);
  };

  return (
    <div className="mx-auto max-w-5xl space-y-8 py-4">
      {/* Hero Banner */}
      <div className="text-center">
        <div className="inline-flex items-center gap-2 rounded-full border border-teal-200 bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-800">
          <span className="h-1.5 w-1.5 rounded-full bg-teal-600" />
          Pump Sales Engineering Workbench
        </div>
        <h1 className="mt-4 text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">
          Turn Messy Tender Packs into Selection-Ready Specs
        </h1>
        <p className="mx-auto mt-2.5 max-w-2xl text-sm leading-relaxed text-slate-600">
          Drop your NIT documents, Corrigendums, BOQ Excel workbooks, Water Quality annexures, and CAD schematics.
          TenderLens extracts every pump duty point, commercial disqualifier, and conflict with verbatim citations.
        </p>
      </div>

      {/* Main Drop Card */}
      <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm">
        <motion.div
          onDragOver={(e) => { e.preventDefault(); setIsDragging(true); }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
          whileHover={{ scale: 1.003 }}
          onClick={() => inputRef.current?.click()}
          className={`bg-eng-grid cursor-pointer rounded-xl border-2 border-dashed px-6 py-12 text-center transition-all ${
            isDragging
              ? "border-teal-500 bg-teal-50/60"
              : "border-slate-300 bg-slate-50/50 hover:border-slate-400 hover:bg-slate-50"
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            multiple
            accept=".pdf,.xlsx,.xlsm,.png,.jpg,.jpeg,.webp,.zip"
            className="hidden"
            onChange={(e) => addFiles(e.target.files)}
          />
          <div className="mx-auto mb-4 flex justify-center">
            <TenderLensMark className="h-14 w-14 rounded-2xl shadow-md ring-1 ring-teal-500/30" />
          </div>
          <p className="text-base font-semibold text-slate-900">
            Drag & drop tender files here, or <span className="text-teal-700 underline decoration-teal-300 underline-offset-4">browse files</span>
          </p>
          <p className="mt-1.5 text-xs text-slate-500">
            Supports multi-file packs (5–15 files) or a single <code className="rounded bg-slate-200/70 px-1 py-0.5 text-slate-700">.zip</code> archive
          </p>
          <div className="mt-5 flex flex-wrap justify-center gap-2 text-[11px] font-medium text-slate-600">
            <span className="rounded-md border border-slate-200 bg-white px-2.5 py-1">Digital & Scanned PDF</span>
            <span className="rounded-md border border-slate-200 bg-white px-2.5 py-1">Multi-Sheet Excel (.xlsx)</span>
            <span className="rounded-md border border-slate-200 bg-white px-2.5 py-1">Drawings (.png / .jpg)</span>
            <span className="rounded-md border border-slate-200 bg-white px-2.5 py-1">ZIP Packs</span>
          </div>
        </motion.div>

        {/* Staged Files */}
        {files.length > 0 && (
          <div className="mt-5 rounded-xl border border-slate-200 bg-slate-50/60 p-4">
            <div className="mb-3 flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Staged Tender Pack ({files.length} file{files.length > 1 ? "s" : ""})
              </span>
              <button
                type="button"
                onClick={() => setFiles([])}
                className="text-xs font-medium text-slate-500 hover:text-rose-600"
              >
                Clear all
              </button>
            </div>
            <div className="grid gap-2 sm:grid-cols-2">
              {files.map((f, idx) => {
                const badge = FILE_BADGE(f.name);
                const Icon = badge.icon;
                return (
                  <div
                    key={f.name + idx}
                    className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs"
                  >
                    <div className="flex min-w-0 items-center gap-2">
                      <span className={`inline-flex shrink-0 items-center gap-1 rounded border px-1.5 py-0.5 text-[10px] font-bold ${badge.color}`}>
                        <Icon className="h-3 w-3" />
                        {badge.label}
                      </span>
                      <span className="truncate font-medium text-slate-800">{f.name}</span>
                    </div>
                    <div className="flex shrink-0 items-center gap-2">
                      <span className="text-[11px] text-slate-400">{formatBytes(f.size)}</span>
                      <button
                        type="button"
                        onClick={() => removeFile(idx)}
                        className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                      >
                        <X className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Controls Footer */}
        <div className="mt-5 flex flex-col gap-4 border-t border-slate-100 pt-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex-1">
            <button
              type="button"
              onClick={() => setShowKeyBox((v) => !v)}
              className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-slate-900"
            >
              <KeyRound className="h-3.5 w-3.5 text-slate-400" />
              Optional: Use personal Gemini API key
              <ChevronDown className={`h-3.5 w-3.5 transition-transform ${showKeyBox ? "rotate-180" : ""}`} />
            </button>
            {showKeyBox && (
              <input
                type="password"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder="AIza... (optional — overrides server key)"
                className="mt-2.5 w-full max-w-md rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-800 focus:border-teal-600 focus:outline-none"
              />
            )}
          </div>

          <button
            type="button"
            disabled={files.length === 0 || isSubmitting}
            onClick={() => onAnalyze(files, apiKey)}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-slate-900 px-6 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-teal-700 disabled:cursor-not-allowed disabled:opacity-40"
          >
            {isSubmitting ? "Launching Pipeline..." : "Analyze Tender Pack"}
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Capability Strip */}
      <div className="grid gap-4 sm:grid-cols-3">
        {CAPABILITIES.map((cap) => {
          const Icon = cap.icon;
          return (
            <div key={cap.title} className="rounded-xl border border-slate-200/80 bg-white p-4">
              <div className="flex items-center gap-2.5">
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-100 text-teal-700">
                  <Icon className="h-4 w-4" />
                </div>
                <h3 className="text-xs font-bold uppercase tracking-wide text-slate-800">{cap.title}</h3>
              </div>
              <p className="mt-2 text-xs leading-relaxed text-slate-500">{cap.desc}</p>
            </div>
          );
        })}
      </div>
    </div>
  );
}
