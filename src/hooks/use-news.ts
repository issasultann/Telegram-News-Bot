"use client";

import useSWR from "swr";
import { AggregatedResponse } from "@/lib/types";

const fetcher = async (url: string): Promise<AggregatedResponse> => {
  const res = await fetch(url);
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`HTTP ${res.status}: ${text.slice(0, 200)}`);
  }
  return res.json();
};

export function useNews(topic: string = "Iran", keywords: string = "") {
  const params = new URLSearchParams({ topic });
  if (keywords) params.set("keywords", keywords);
  const url = `/api/news?${params.toString()}`;

  // SWR key changes whenever topic or keywords change → automatic re-fetch
  const { data, error, isLoading, mutate } = useSWR<AggregatedResponse>(
    topic ? url : null,
    fetcher,
    {
      refreshInterval: 5 * 60 * 1000,     // auto-refresh every 5 min
      revalidateOnFocus: false,            // don't re-fetch on tab focus
      dedupingInterval: 30 * 1000,         // dedup requests within 30s
      errorRetryCount: 2,                  // retry failed requests twice
      keepPreviousData: true,              // show stale data while re-fetching
    }
  );

  return {
    data,
    error,
    isLoading,
    refresh: () => mutate(),
  };
}
