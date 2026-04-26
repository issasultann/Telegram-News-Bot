"use client";

import { Button } from "@/components/ui/button";
import { API_SOURCES, ApiSource } from "@/lib/types";

interface SourceFilterProps {
  activeSources: Set<ApiSource>;
  onToggle: (source: ApiSource) => void;
}

export function SourceFilter({ activeSources, onToggle }: SourceFilterProps) {
  return (
    <div className="flex flex-wrap gap-2">
      {Object.values(API_SOURCES).map((source) => {
        const isActive = activeSources.has(source.id);
        return (
          <Button
            key={source.id}
            variant={isActive ? "default" : "outline"}
            size="sm"
            onClick={() => onToggle(source.id)}
            className="gap-1.5 text-xs"
          >
            <span>{source.icon}</span>
            {source.name}
          </Button>
        );
      })}
    </div>
  );
}
