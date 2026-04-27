"use client";

import { Button } from "@/components/ui/button";
import { API_SOURCES, ApiSource } from "@/lib/types";

interface SourceFilterProps {
  activeSources: Set<ApiSource>;
  onToggle: (source: ApiSource) => void;
}

export function SourceFilter({ activeSources, onToggle }: SourceFilterProps) {
  return (
    <div className="flex flex-wrap gap-1.5 sm:gap-2">
      {Object.values(API_SOURCES).map((source) => {
        const isActive = activeSources.has(source.id);
        return (
          <Button
            key={source.id}
            variant={isActive ? "default" : "outline"}
            size="sm"
            onClick={() => onToggle(source.id)}
            className="gap-1 sm:gap-1.5 text-[10px] sm:text-xs h-7 sm:h-8 px-2 sm:px-3"
          >
            <span>{source.icon}</span>
            {source.name}
          </Button>
        );
      })}
    </div>
  );
}
