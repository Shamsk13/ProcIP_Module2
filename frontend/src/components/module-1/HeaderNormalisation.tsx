import React, { useCallback, useEffect, useMemo, useState } from "react";
import { ArrowRight, Columns3, Loader2, Maximize2, Minimize2, Download, ChevronDown, ChevronRight } from "lucide-react";
import { motion, AnimatePresence } from "motion/react";
import { PrimaryButton, SecondaryButton, SurfaceCard } from "../common/ui";

type Action = "AUTO" | "REVIEW" | "DROP" | "KEEP";

interface ColDecision {
  source_col: string;
  suggested_std_field: string | null;
  confidence: number;
  reason: string;
  action: Action;
  top_alternatives: string[];
  mapped_to?: string | null;
}

interface HeaderNormalisationProps {
  apiKey: string;
  loading: boolean;
  decisions: ColDecision[] | null;
  standardFields: any[];
  columns: string[];
  rows: any[];
  totalRows: number;
  onRunMapping: () => void;
  onApplyMapping: (decisions: ColDecision[]) => void;
}

function normalizeAction(action: unknown): Action {
  const a = String(action || "KEEP").toUpperCase();
  if (a === "AUTO" || a === "REVIEW" || a === "DROP" || a === "KEEP") return a;
  return "KEEP";
}

const ACTION_COLORS: Record<Action, string> = {
  AUTO: "bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800",
  REVIEW: "bg-amber-100 dark:bg-amber-900/40 text-amber-700 dark:text-amber-300 border-amber-200 dark:border-amber-800",
  KEEP: "bg-blue-100 dark:bg-blue-900/40 text-blue-700 dark:text-blue-300 border-blue-200 dark:border-blue-800",
  DROP: "bg-red-100 dark:bg-red-900/40 text-red-700 dark:text-red-300 border-red-200 dark:border-red-800",
};

/* ─── Fullscreen Modal ─── */
function FullscreenModal({ children, onClose }: { children: React.ReactNode; onClose: () => void }) {
  useEffect(() => {
    const handler = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", handler);
    return () => document.removeEventListener("keydown", handler);
  }, [onClose]);

  return (
    <div className="fixed inset-0 z-50 bg-white dark:bg-neutral-950 overflow-auto">
      <div className="sticky top-0 z-10 flex items-center justify-between px-6 py-3 bg-white/90 dark:bg-neutral-950/90 backdrop-blur border-b border-neutral-200 dark:border-neutral-800">
        <span className="text-sm font-bold text-neutral-700 dark:text-neutral-200">Fullscreen View</span>
        <button onClick={onClose} className="p-2 rounded-lg hover:bg-neutral-100 dark:hover:bg-neutral-800 text-neutral-500 transition-colors">
          <Minimize2 className="w-4 h-4" />
        </button>
      </div>
      <div className="p-4">{children}</div>
    </div>
  );
}

/* ─── Excel-like Table with Action + Mapped To rows (ProcIP exact match) ─── */
function NormTable({
  columns,
  rows,
  decisions,
  stdFieldNames,
  onUpdateDecision,
  totalRows,
}: {
  columns: string[];
  rows: any[];
  decisions: ColDecision[];
  stdFieldNames: string[];
  onUpdateDecision: (sourceCol: string, patch: Partial<ColDecision>) => void;
  totalRows: number;
}) {
  const decisionMap = useMemo(() => {
    const m: Record<string, ColDecision> = {};
    for (const d of decisions) m[d.source_col] = d;
    return m;
  }, [decisions]);

  return (
    <div className="border border-neutral-300 dark:border-neutral-700 rounded-lg overflow-hidden">
      <div className="overflow-x-auto max-h-[600px] overflow-y-auto">
        <table className="min-w-full border-collapse text-[11px] font-mono">
          {/* Row 1: Action dropdowns */}
          <thead className="sticky top-0 z-20">
            <tr className="bg-emerald-50 dark:bg-emerald-950/30">
              <th className="sticky left-0 z-30 bg-emerald-50 dark:bg-emerald-950/30 px-2 py-1.5 text-[9px] font-bold text-emerald-600 dark:text-emerald-400 uppercase tracking-wider border-b border-r border-neutral-300 dark:border-neutral-700 whitespace-nowrap min-w-[40px]">
                Action
              </th>
              {columns.map((col) => {
                const d = decisionMap[col];
                return (
                  <th key={`action-${col}`} className="px-1 py-1 border-b border-r border-neutral-300 dark:border-neutral-700 min-w-[140px]">
                    <select
                      value={d?.action || "KEEP"}
                      onChange={(e) => {
                        const action = normalizeAction(e.target.value);
                        onUpdateDecision(col, {
                          action,
                          mapped_to: d?.mapped_to || d?.suggested_std_field || null,
                        });
                      }}
                      className={`w-full px-1.5 py-1 rounded text-[10px] font-bold border cursor-pointer ${ACTION_COLORS[d?.action || "KEEP"]}`}
                    >
                      <option value="AUTO">AUTO</option>
                      <option value="REVIEW">REVIEW</option>
                      <option value="KEEP">KEEP</option>
                      <option value="DROP">DROP</option>
                    </select>
                  </th>
                );
              })}
            </tr>
            {/* Row 2: Standard header mapping dropdowns */}
            <tr className="bg-orange-50 dark:bg-orange-950/20">
              <th className="sticky left-0 z-30 bg-orange-50 dark:bg-orange-950/20 px-2 py-1.5 text-[9px] font-bold text-orange-600 dark:text-orange-400 uppercase tracking-wider border-b border-r border-neutral-300 dark:border-neutral-700 whitespace-nowrap">
                Mapped To
              </th>
              {columns.map((col) => {
                const d = decisionMap[col];
                return (
                  <th key={`target-${col}`} className="px-1 py-1 border-b border-r border-neutral-300 dark:border-neutral-700">
                    <select
                      value={d?.mapped_to || ""}
                      onChange={(e) => onUpdateDecision(col, { mapped_to: e.target.value || null })}
                      className="w-full px-1.5 py-1 rounded text-[10px] font-semibold border border-neutral-200 dark:border-neutral-700 bg-white dark:bg-neutral-900 dark:text-neutral-200"
                    >
                      <option value="">-- Unmapped --</option>
                      {d?.top_alternatives && d.top_alternatives.length > 0 && (
                        <optgroup label="Suggested">
                          {d.top_alternatives.map((f) => (
                            <option key={f} value={f}>{f}</option>
                          ))}
                        </optgroup>
                      )}
                      <optgroup label="All Standard Fields">
                        {stdFieldNames.filter((f) => !(d?.top_alternatives || []).includes(f)).map((f) => (
                          <option key={f} value={f}>{f}</option>
                        ))}
                      </optgroup>
                    </select>
                  </th>
                );
              })}
            </tr>
            {/* Row 3: Original column headers */}
            <tr className="bg-neutral-700 dark:bg-neutral-800">
              <th className="sticky left-0 z-30 bg-neutral-700 dark:bg-neutral-800 px-2 py-2 text-[10px] font-bold text-white uppercase tracking-wider border-b border-r border-neutral-600 dark:border-neutral-700 whitespace-nowrap">
                #
              </th>
              {columns.map((col) => (
                <th key={`header-${col}`} className="px-2 py-2 text-left text-[10px] font-bold text-white tracking-wide border-b border-r border-neutral-600 dark:border-neutral-700 whitespace-nowrap">
                  {col}
                </th>
              ))}
            </tr>
          </thead>
          {/* Data rows */}
          <tbody>
            {rows.map((row, ri) => (
              <tr key={ri} className={ri % 2 === 0 ? "bg-white dark:bg-neutral-950" : "bg-neutral-50 dark:bg-neutral-900"}>
                <td className="sticky left-0 z-10 px-2 py-1.5 text-[10px] text-neutral-400 dark:text-neutral-500 font-bold text-right border-r border-neutral-200 dark:border-neutral-800 bg-inherit whitespace-nowrap">
                  {ri + 1}
                </td>
                {columns.map((col) => {
                  const val = row[col];
                  return (
                    <td
                      key={col}
                      className="px-2 py-1.5 text-neutral-700 dark:text-neutral-300 border-r border-neutral-100 dark:border-neutral-800 whitespace-nowrap max-w-[200px] truncate"
                      title={val != null ? String(val) : ""}
                    >
                      {val != null ? String(val) : <span className="text-neutral-300 dark:text-neutral-600 italic">null</span>}
                    </td>
                  );
                })}
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={columns.length + 1} className="px-4 py-8 text-center text-sm text-neutral-400 italic">
                  No preview data available
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      <div className="px-3 py-1.5 bg-neutral-100 dark:bg-neutral-800 border-t border-neutral-200 dark:border-neutral-700 text-[10px] text-neutral-500 dark:text-neutral-400">
        Showing {rows.length} of {totalRows.toLocaleString()} rows &middot; {columns.length} columns
      </div>
    </div>
  );
}

/* ─── Main HeaderNormalisation Component ─── */
export default function HeaderNormalisation({
  apiKey,
  loading,
  decisions,
  standardFields,
  columns,
  rows,
  totalRows,
  onRunMapping,
  onApplyMapping,
}: HeaderNormalisationProps) {
  const [edited, setEdited] = useState<ColDecision[]>([]);
  const [fullscreen, setFullscreen] = useState(false);
  const [downloading, setDownloading] = useState(false);

  // Sync server decisions into local editable state
  useEffect(() => {
    if (decisions && decisions.length > 0) {
      setEdited(decisions.map((d) => ({
        source_col: String(d.source_col || ""),
        suggested_std_field: d.suggested_std_field || null,
        confidence: Number(d.confidence || 0),
        reason: String(d.reason || ""),
        action: normalizeAction(d.action),
        top_alternatives: Array.isArray(d.top_alternatives) ? d.top_alternatives.map(String) : [],
        mapped_to: d.mapped_to || d.suggested_std_field || null,
      })));
    }
  }, [decisions]);

  const stdFieldNames = useMemo(
    () => (standardFields || []).map((f: any) => String(f?.name || "")).filter(Boolean),
    [standardFields],
  );

  const updateDecision = useCallback((sourceCol: string, patch: Partial<ColDecision>) => {
    setEdited((prev) => {
      const arr = [...prev];
      const idx = arr.findIndex((x) => x.source_col === sourceCol);
      if (idx < 0) return prev;
      arr[idx] = { ...arr[idx], ...patch };
      return arr;
    });
  }, []);

  const handleApply = () => {
    onApplyMapping(edited.map((d) => ({
      ...d,
      action: normalizeAction(d.action),
      suggested_std_field: d.mapped_to || d.suggested_std_field || null,
    })));
  };

  const handleDownloadExcel = async () => {
    setDownloading(true);
    try {
      const res = await fetch("/api/header-norm-download-excel", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          decisions: edited.map((d) => ({
            source_col: d.source_col,
            action: d.action,
            mapped_to: d.mapped_to || d.suggested_std_field || "",
            suggested_std_field: d.suggested_std_field,
          })),
        }),
      });
      if (!res.ok) throw new Error("Download failed");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "header_norm.xlsx";
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      console.error("Excel download error:", err);
    } finally {
      setDownloading(false);
    }
  };

  // Status counters
  const autoCount = edited.filter((d) => d.action === "AUTO").length;
  const reviewCount = edited.filter((d) => d.action === "REVIEW").length;
  const keepCount = edited.filter((d) => d.action === "KEEP").length;
  const dropCount = edited.filter((d) => d.action === "DROP").length;

  if (!apiKey?.trim()) {
    return (
      <SurfaceCard className="p-6">
        <p className="text-sm text-neutral-600 dark:text-neutral-300">
          Enter an API key to run AI header normalization.
        </p>
      </SurfaceCard>
    );
  }

  const tableContent = (
    <NormTable
      columns={columns}
      rows={rows}
      decisions={edited}
      stdFieldNames={stdFieldNames}
      onUpdateDecision={updateDecision}
      totalRows={totalRows}
    />
  );

  return (
    <>
      <motion.section
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        className="rounded-3xl border border-neutral-200 dark:border-neutral-700 bg-white dark:bg-neutral-900 shadow-sm overflow-hidden"
      >
        <div className="p-6 border-b border-neutral-100 dark:border-neutral-800">
          <h2 className="text-lg font-semibold tracking-tight text-neutral-900 dark:text-white flex items-center gap-2">
            <Columns3 className="w-5 h-5 text-red-600" />
            Header Normalisation
          </h2>
          <p className="text-sm text-neutral-500 dark:text-neutral-400 mt-1">
            Map source columns to the standard procurement schema. Each column shows inline mapping controls with AI suggestions.
          </p>
        </div>

        <div className="p-6 space-y-5">
          {edited.length === 0 ? (
            <div className="space-y-3">
              <p className="text-sm text-neutral-600 dark:text-neutral-300">
                Generate AI mapping suggestions for your dataset.
              </p>
              <PrimaryButton onClick={onRunMapping} disabled={loading}>
                {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
                Run Header Normalisation
                <ArrowRight className="w-4 h-4" />
              </PrimaryButton>
            </div>
          ) : (
            <>
              {/* Panel header with stats */}
              <div className="flex items-center justify-between flex-wrap gap-3 px-4 py-3 bg-neutral-50 dark:bg-neutral-800 rounded-xl border border-neutral-200 dark:border-neutral-700">
                <div className="flex items-center gap-3">
                  <Columns3 className="w-4 h-4 text-red-500" />
                  <span className="font-bold text-sm text-neutral-900 dark:text-white">
                    {totalRows.toLocaleString()} rows
                  </span>
                  <span className="text-[10px] font-bold bg-neutral-200 dark:bg-neutral-700 text-neutral-600 dark:text-neutral-300 px-2 py-0.5 rounded-full">
                    {columns.length} cols
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  {autoCount > 0 && <span className="text-[9px] font-bold bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-300 px-1.5 py-0.5 rounded">{autoCount} AUTO</span>}
                  {reviewCount > 0 && <span className="text-[9px] font-bold bg-amber-100 dark:bg-amber-900/40 text-amber-700 dark:text-amber-300 px-1.5 py-0.5 rounded">{reviewCount} REVIEW</span>}
                  {keepCount > 0 && <span className="text-[9px] font-bold bg-blue-100 dark:bg-blue-900/40 text-blue-700 dark:text-blue-300 px-1.5 py-0.5 rounded">{keepCount} KEEP</span>}
                  {dropCount > 0 && <span className="text-[9px] font-bold bg-red-100 dark:bg-red-900/40 text-red-700 dark:text-red-300 px-1.5 py-0.5 rounded">{dropCount} DROP</span>}
                </div>
              </div>

              {/* Toolbar */}
              <div className="flex items-center gap-2 flex-wrap">
                <button
                  type="button"
                  onClick={() => setFullscreen(true)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 text-[11px] font-semibold rounded-lg border border-neutral-200 dark:border-neutral-700 bg-white dark:bg-neutral-800 text-neutral-600 dark:text-neutral-300 hover:border-red-300 dark:hover:border-red-800 hover:text-red-600 transition-all"
                >
                  <Maximize2 className="w-3 h-3" />
                  Expand Fullscreen
                </button>
                <button
                  type="button"
                  onClick={handleDownloadExcel}
                  disabled={downloading || loading}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 text-[11px] font-semibold rounded-lg border border-neutral-200 dark:border-neutral-700 bg-white dark:bg-neutral-800 text-neutral-600 dark:text-neutral-300 hover:border-emerald-300 dark:hover:border-emerald-800 hover:text-emerald-600 transition-all disabled:opacity-50"
                >
                  {downloading ? <Loader2 className="w-3 h-3 animate-spin" /> : <Download className="w-3 h-3" />}
                  Download Excel
                </button>
              </div>

              {/* The NormTable */}
              {tableContent}

              {/* Footer buttons */}
              <div className="flex flex-wrap gap-2 pt-2">
                <PrimaryButton onClick={handleApply} disabled={loading || edited.length === 0}>
                  {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
                  Apply & Proceed to Normalization
                  <ArrowRight className="w-4 h-4" />
                </PrimaryButton>
                <SecondaryButton onClick={onRunMapping} disabled={loading}>
                  Re-Run AI
                </SecondaryButton>
              </div>
            </>
          )}
        </div>
      </motion.section>

      {/* Fullscreen overlay */}
      {fullscreen && (
        <FullscreenModal onClose={() => setFullscreen(false)}>
          <h2 className="text-lg font-bold mb-4 text-neutral-900 dark:text-white flex items-center gap-2">
            <Columns3 className="w-5 h-5 text-red-500" />
            Header Normalisation
            <span className="text-xs font-medium text-neutral-500 ml-2">{totalRows.toLocaleString()} rows &middot; {columns.length} columns</span>
          </h2>
          {tableContent}
        </FullscreenModal>
      )}
    </>
  );
}
