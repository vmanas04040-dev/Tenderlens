import React, { useRef, useState } from "react";
import { motion } from "framer-motion";
import { UploadCloud, FileText, FileSpreadsheet, Image as ImageIcon, KeyRound, ChevronDown, X, Sparkles } from "lucide-react";

const FILE_BADGE = (name) => {
  const lower = name.toLowerCase();
  if (lower.endsWith(".pdf")) return { icon: FileText, color: "bg-rose-50 text-rose-700 border-rose-200", label: "PDF" };
  if (lower.endsWith(".xlsx") || lower.endsWith(".xlsm")) return { icon: FileSpreadsheet, color: "bg-emerald-50 text-emerald-700 border-emerald-200", label: "XLSX" };
  return { icon: ImageIcon, color: "bg-sky-50 text-sky-700 border-sky-200", label: "IMG" };
};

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
    <div className="mx-auto max-w-3xl">
      <motion.div
        onDragOver={(e) => { e.preventDefault(); setIsDragging(true); }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        whileHover={{ scale: 1.005 }}
        onClick={() => inputRef.current?.click()}
        className={`cursor-pointer rounded-2xl border-2 border-dashed p-10 text-center transition-colors ${
          isDragging ? "border-indigo-500 bg-indigo-50/70" : "border-slate-300 bg-white hover:border-slate-400"
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          multiple
          accept=".pdf,.xlsx,.xlsm,.png,.jpg,.jpeg,.webp"
          className="hidden"
          onChange={(e) => addFiles(e.target.files)}
        />
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-xl bg-slate-900 text-white shadow-sm">
          <UploadCloud className="h-7 w-7" />
        </div>
        <h2 className="text-lg font-semibold text-slate-900">Drop your tender pack here</h2>
        <p className="mt-1 text-sm text-slate-500">
          Upload 5–15 files together: Main NIT PDF, Corrigendums, BOQ Excel sheets, Annexures, and Drawings (.png/.jpg)
        </p>
        <div className="mt-4 inline-flex items-center gap-2 rounded-lg bg-slate-100 px-3 py-1.5 text-xs font-medium text-slate-600">
          <span>Supports Digital PDFs</span>
          <span>•</span>
          <span>Scanned Pages (Vision AI)</span>
          <span>•</span>
          <span>Multi-Sheet Excel</span>
        </div>
      </motion.div>

      {files.length > 0 && (
        <div className="mt-5 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="mb-3 flex items-center justify-between">
            <span className="text-sm font-medium text-slate-700">{files.length} file(s) staged</span>
            <button onClick={() => setFiles([])} className="text-xs text-slate-500 hover:text-slate-800">
              Clear all
            </button>
          </div>
          <div className="flex flex-wrap gap-2">
            {files.map((f, idx) => {
              const badge = FILE_BADGE(f.name);
              const Icon = badge.icon;
              return (
                <div key={f.name + idx} className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-medium ${badge.color}`}>
                  <Icon className="h-3.5 w-3.5" />
                  <span className="max-w-[200px] truncate">{f.name}</span>
                  <button
                    type="button"
                    onClick={(e) => { e.stopPropagation(); removeFile(idx); }}
                    className="ml-1 rounded hover:bg-black/10 p-0.5"
                  >
                    <X className="h-3 w-3" />
                  </button>
                </div>
              );
            })}
          </div>
        </div>
      )}

      <div className="mt-4 rounded-xl border border-slate-200 bg-white px-4 py-3">
        <button
          type="button"
          onClick={() => setShowKeyBox((v) => !v)}
          className="flex w-full items-center justify-between text-xs font-medium text-slate-600 hover:text-slate-900"
        >
          <span className="inline-flex items-center gap-1.5">
            <KeyRound className="h-3.5 w-3.5" />
            Optional: Custom Gemini API Key (overrides server key)
          </span>
          <ChevronDown className={`h-4 w-4 transition-transform ${showKeyBox ? "rotate-180" : ""}`} />
        </button>
        {showKeyBox && (
          <div className="mt-3">
            <input
              type="password"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              placeholder="AIza... (optional — leave blank to use server key or regex baseline)"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-800 focus:border-indigo-500 focus:outline-none"
            />
          </div>
        )}
      </div>

      <div className="mt-6 flex justify-end">
        <button
          type="button"
          disabled={files.length === 0 || isSubmitting}
          onClick={() => onAnalyze(files, apiKey)}
          className="inline-flex items-center gap-2 rounded-xl bg-slate-900 px-6 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-40"
        >
          <Sparkles className="h-4 w-4" />
          {isSubmitting ? "Starting Analysis..." : "Extract Tender Requirements"}
        </button>
      </div>
    </div>
  );
}
