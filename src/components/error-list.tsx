"use client";

import { AggregatedResponse, API_SOURCES, ApiSource } from "@/lib/types";
import { AlertTriangle, Clock, Info } from "lucide-react";

interface ErrorListProps {
  errors: AggregatedResponse["meta"]["errors"];
}

type ErrorSeverity = "transient" | "config" | "fatal";

interface CategorizedError {
  source: string;
  raw: string;
  severity: ErrorSeverity;
  friendly: string;
}

function categorize(source: string, raw: string): CategorizedError {
  const text = (raw || "").toLowerCase();

  // Transient (auto-recovers, not user's fault) — show as amber notice
  if (text.includes("429") || text.includes("too many requests") || text.includes("rate limit")) {
    return {
      source,
      raw,
      severity: "transient",
      friendly: "Temporarily rate-limited (free tier quota). Will work again shortly — click Refresh in a minute.",
    };
  }
  if (text.includes("timeout") || text.includes("timed out")) {
    return {
      source,
      raw,
      severity: "transient",
      friendly: "Source timed out. Click Refresh to try again.",
    };
  }
  if (
    text.includes("network") ||
    text.includes("connection") ||
    text.includes("503") ||
    text.includes("502") ||
    text.includes("504")
  ) {
    return {
      source,
      raw,
      severity: "transient",
      friendly: "Source is temporarily unreachable. Click Refresh to retry.",
    };
  }

  // Configuration (user can fix) — show as red banner
  if (text.includes("api key") || text.includes("api_key") || text.includes("not configured")) {
    return {
      source,
      raw,
      severity: "config",
      friendly: "API key missing or misconfigured. Set it in your backend environment variables.",
    };
  }
  if (text.includes("unauthorized") || text.includes("401") || text.includes("forbidden") || text.includes("403")) {
    return {
      source,
      raw,
      severity: "config",
      friendly: "Authentication failed. Check that the API key is valid and not expired.",
    };
  }
  if (text.includes("payment") || text.includes("quota exceeded") || text.includes("billing")) {
    return {
      source,
      raw,
      severity: "config",
      friendly: "API quota exceeded for the day. Try again tomorrow or upgrade your plan.",
    };
  }

  // Anything else
  return {
    source,
    raw,
    severity: "fatal",
    friendly: raw.slice(0, 140),
  };
}

export function ErrorList({ errors }: ErrorListProps) {
  if (errors.length === 0) return null;

  const categorized = errors.map((e) => categorize(e.source, e.message));
  const transient = categorized.filter((e) => e.severity === "transient");
  const serious = categorized.filter((e) => e.severity !== "transient");

  return (
    <div className="space-y-2">
      {/* Serious errors — red banner */}
      {serious.length > 0 && (
        <div className="rounded-lg border border-red-200 bg-red-50 dark:border-red-900 dark:bg-red-950/50 p-4">
          <div className="flex items-center gap-2 text-sm font-medium text-red-700 dark:text-red-400 mb-2">
            <AlertTriangle className="h-4 w-4" />
            {serious.length} source{serious.length > 1 ? "s" : ""} need{serious.length > 1 ? "" : "s"} attention
          </div>
          <ul className="space-y-1">
            {serious.map((err) => {
              const info = API_SOURCES[err.source as ApiSource];
              return (
                <li key={err.source} className="text-xs text-red-600 dark:text-red-400">
                  <span className="font-medium">{info?.name || err.source}:</span>{" "}
                  {err.friendly}
                </li>
              );
            })}
          </ul>
        </div>
      )}

      {/* Transient errors — amber notice (less alarming) */}
      {transient.length > 0 && (
        <div className="rounded-lg border border-amber-300/50 bg-amber-50 dark:border-amber-700/40 dark:bg-amber-950/30 p-3">
          <div className="flex items-center gap-2 text-xs font-medium text-amber-700 dark:text-amber-400 mb-1.5">
            <Clock className="h-3.5 w-3.5" />
            {transient.length} source{transient.length > 1 ? "s" : ""} temporarily unavailable
            <span className="text-[10px] font-normal text-amber-600/80 dark:text-amber-500/80 ml-1">
              <Info className="h-3 w-3 inline mr-0.5" />
              other sources continue normally
            </span>
          </div>
          <ul className="space-y-0.5">
            {transient.map((err) => {
              const info = API_SOURCES[err.source as ApiSource];
              return (
                <li key={err.source} className="text-[11px] text-amber-600 dark:text-amber-400/90">
                  <span className="font-medium">{info?.name || err.source}:</span>{" "}
                  {err.friendly}
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
}
