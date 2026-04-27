"use client";

import { Card, CardContent } from "@/components/ui/card";
import { AggregatedResponse, API_SOURCES, ApiSource } from "@/lib/types";
import { Newspaper, Radio, AlertTriangle, Clock } from "lucide-react";
import { formatDistanceToNow } from "date-fns";

interface StatsBarProps {
  data: AggregatedResponse | undefined;
  isLoading: boolean;
}

export function StatsBar({ data, isLoading }: StatsBarProps) {
  if (isLoading || !data) {
    return (
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[...Array(4)].map((_, i) => (
          <Card key={i} className="animate-pulse">
            <CardContent className="p-4">
              <div className="h-4 bg-muted rounded w-20 mb-2" />
              <div className="h-8 bg-muted rounded w-16" />
            </CardContent>
          </Card>
        ))}
      </div>
    );
  }

  const activeSources = Object.entries(data.meta.sourceBreakdown).filter(
    ([, count]) => count > 0
  ).length;
  const errorCount = data.meta.errors.length;
  const fetchedAt = data.meta.fetchedAt
    ? formatDistanceToNow(new Date(data.meta.fetchedAt), { addSuffix: true })
    : "Unknown";

  const stats = [
    {
      label: "Total Articles",
      value: data.meta.total,
      icon: Newspaper,
      color: "text-blue-500",
    },
    {
      label: "Active Sources",
      value: `${activeSources}/6`,
      icon: Radio,
      color: "text-green-500",
    },
    {
      label: "Errors",
      value: errorCount,
      icon: AlertTriangle,
      color: errorCount > 0 ? "text-red-500" : "text-green-500",
    },
    {
      label: "Last Updated",
      value: fetchedAt,
      icon: Clock,
      color: "text-purple-500",
    },
  ];

  return (
    <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
      {stats.map((stat) => (
        <Card key={stat.label}>
          <CardContent className="p-3 sm:p-4">
            <div className="flex items-center gap-1.5 sm:gap-2 text-[10px] sm:text-sm text-muted-foreground mb-1">
              <stat.icon className={`h-3.5 w-3.5 sm:h-4 sm:w-4 shrink-0 ${stat.color}`} />
              <span className="truncate">{stat.label}</span>
            </div>
            <div className="text-lg sm:text-2xl font-bold truncate">{stat.value}</div>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

interface SourceBreakdownProps {
  data: AggregatedResponse | undefined;
}

export function SourceBreakdown({ data }: SourceBreakdownProps) {
  if (!data) return null;

  return (
    <div className="flex flex-wrap gap-1.5 sm:gap-2">
      {Object.entries(data.meta.sourceBreakdown).map(([source, count]) => {
        const info = API_SOURCES[source as ApiSource];
        if (!info) return null;
        const hasError = data.meta.errors.some((e) => e.source === source);

        return (
          <div
            key={source}
            className={`flex items-center gap-1 sm:gap-1.5 px-2 sm:px-3 py-1 sm:py-1.5 rounded-full text-[10px] sm:text-xs font-medium border ${
              hasError
                ? "border-red-300 bg-red-50 text-red-700 dark:border-red-800 dark:bg-red-950 dark:text-red-400"
                : "border-border bg-card"
            }`}
          >
            <span>{info.icon}</span>
            <span>{info.name}</span>
            <span
              className={`ml-1 px-1.5 py-0.5 rounded-full text-[10px] font-bold ${
                hasError
                  ? "bg-red-200 text-red-800 dark:bg-red-900 dark:text-red-300"
                  : "bg-primary/10 text-primary"
              }`}
            >
              {hasError ? "ERR" : count}
            </span>
          </div>
        );
      })}
    </div>
  );
}
