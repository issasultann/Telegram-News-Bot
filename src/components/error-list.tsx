"use client";

import { AggregatedResponse, API_SOURCES, ApiSource } from "@/lib/types";
import { AlertTriangle } from "lucide-react";

interface ErrorListProps {
  errors: AggregatedResponse["meta"]["errors"];
}

export function ErrorList({ errors }: ErrorListProps) {
  if (errors.length === 0) return null;

  return (
    <div className="rounded-lg border border-red-200 bg-red-50 dark:border-red-900 dark:bg-red-950/50 p-4">
      <div className="flex items-center gap-2 text-sm font-medium text-red-700 dark:text-red-400 mb-2">
        <AlertTriangle className="h-4 w-4" />
        {errors.length} source{errors.length > 1 ? "s" : ""} failed
      </div>
      <ul className="space-y-1">
        {errors.map((err) => {
          const info = API_SOURCES[err.source as ApiSource];
          return (
            <li key={err.source} className="text-xs text-red-600 dark:text-red-400">
              <span className="font-medium">{info?.name || err.source}:</span>{" "}
              {err.message.slice(0, 120)}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
