"use client";

import { Button } from "@/components/ui/button";

export type DateRange = "all" | "today" | "24h" | "7d" | "30d";

interface DateFilterProps {
  value: DateRange;
  onChange: (value: DateRange) => void;
}

const options: { label: string; value: DateRange }[] = [
  { label: "All", value: "all" },
  { label: "Today", value: "today" },
  { label: "24h", value: "24h" },
  { label: "7 Days", value: "7d" },
  { label: "30 Days", value: "30d" },
];

export function DateFilter({ value, onChange }: DateFilterProps) {
  return (
    <div className="flex flex-wrap gap-1">
      {options.map((opt) => (
        <Button
          key={opt.value}
          variant={value === opt.value ? "default" : "ghost"}
          size="sm"
          onClick={() => onChange(opt.value)}
          className="text-xs"
        >
          {opt.label}
        </Button>
      ))}
    </div>
  );
}
