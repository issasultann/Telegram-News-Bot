"use client";

import { useState, useCallback } from "react";
import useSWR from "swr";
import { Tweet, TweetSearchResponse } from "@/lib/types";
import { TweetCard } from "./tweet-card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { RefreshCw, Hash, Plus, X, MessageCircle } from "lucide-react";

interface TwitterSectionProps {
  initialHashtags: string;
  onHashtagsChange: (h: string) => void;
  bearerToken?: string;
}

interface TwitterAPIResponse {
  results: TweetSearchResponse[];
  useOfficialAPI: boolean;
}

const fetcher = (url: string) => fetch(url).then((r) => r.json());

function TweetSkeleton() {
  return (
    <div className="rounded-xl border bg-card p-4 space-y-3">
      <div className="flex items-center gap-2.5">
        <Skeleton className="h-9 w-9 rounded-full" />
        <div className="space-y-1.5 flex-1">
          <Skeleton className="h-3.5 w-28" />
          <Skeleton className="h-3 w-20" />
        </div>
      </div>
      <Skeleton className="h-3.5 w-full" />
      <Skeleton className="h-3.5 w-5/6" />
      <Skeleton className="h-3.5 w-3/4" />
    </div>
  );
}

export function TwitterSection({ initialHashtags, onHashtagsChange, bearerToken }: TwitterSectionProps) {
  const [hashtags, setHashtags] = useState<string[]>(
    initialHashtags
      .split(",")
      .map((h) => h.trim().replace(/^#/, ""))
      .filter(Boolean)
  );
  const [activeHashtag, setActiveHashtag] = useState<string>(
    hashtags[0] || ""
  );
  const [newTag, setNewTag] = useState("");

  const swrKey =
    hashtags.length > 0
      ? `/api/twitter?q=${encodeURIComponent(hashtags.join(","))}${bearerToken ? `&bearer_token=${encodeURIComponent(bearerToken)}` : ""}`
      : null;

  const { data, isLoading, error, mutate } = useSWR<TwitterAPIResponse>(
    swrKey,
    fetcher,
    { refreshInterval: 5 * 60 * 1000, revalidateOnFocus: false }
  );

  const saveHashtags = useCallback(
    (tags: string[]) => {
      setHashtags(tags);
      if (!tags.includes(activeHashtag)) setActiveHashtag(tags[0] || "");
      onHashtagsChange(tags.join(", "));
    },
    [activeHashtag, onHashtagsChange]
  );

  const addHashtag = () => {
    const tag = newTag.trim().replace(/^#/, "");
    if (!tag || hashtags.includes(tag)) return;
    const next = [...hashtags, tag];
    saveHashtags(next);
    setNewTag("");
    setActiveHashtag(tag);
  };

  const removeHashtag = (tag: string) => {
    const next = hashtags.filter((h) => h !== tag);
    saveHashtags(next);
  };

  const activeTweets: Tweet[] =
    data?.results?.find((r) => r.hashtag === activeHashtag)?.tweets ?? [];

  const allEmpty =
    !isLoading &&
    data?.results?.every((r) => r.tweets.length === 0);

  return (
    <section className="space-y-4">
      {/* Section header */}
      <div className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-2.5">
          <div className="h-8 w-8 rounded-lg bg-sky-500/15 flex items-center justify-center">
            <MessageCircle className="h-4 w-4 text-sky-500" />
          </div>
          <div>
            <h2 className="text-base font-semibold leading-tight">X / Twitter</h2>
            <p className="text-xs text-muted-foreground">Latest posts by hashtag</p>
          </div>
        </div>
        <Button
          variant="ghost"
          size="sm"
          onClick={() => mutate()}
          disabled={isLoading}
          className="h-8 w-8 p-0"
          title="Refresh"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? "animate-spin" : ""}`} />
        </Button>
      </div>

      {/* Hashtag chips + add input */}
      <div className="flex items-center gap-2 flex-wrap">
        {hashtags.map((tag) => (
          <button
            key={tag}
            onClick={() => setActiveHashtag(tag)}
            className={`inline-flex items-center gap-1 px-3 py-1 rounded-full text-sm font-medium border transition-all ${
              activeHashtag === tag
                ? "bg-sky-500 text-white border-sky-500 shadow-sm"
                : "bg-muted/60 text-muted-foreground border-border hover:border-sky-400/60 hover:text-foreground"
            }`}
          >
            <Hash className="h-3 w-3" />
            {tag}
            <span
              role="button"
              tabIndex={0}
              onClick={(e) => { e.stopPropagation(); removeHashtag(tag); }}
              onKeyDown={(e) => { if (e.key === "Enter") { e.stopPropagation(); removeHashtag(tag); } }}
              className="ml-0.5 opacity-60 hover:opacity-100 rounded-full hover:bg-white/20 p-0.5"
            >
              <X className="h-2.5 w-2.5" />
            </span>
          </button>
        ))}

        {/* Add hashtag */}
        <form
          onSubmit={(e) => { e.preventDefault(); addHashtag(); }}
          className="flex items-center gap-1"
        >
          <div className="relative">
            <Hash className="absolute left-2 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-muted-foreground" />
            <Input
              value={newTag}
              onChange={(e) => setNewTag(e.target.value)}
              placeholder="Add hashtag"
              className="h-8 pl-6 pr-2 text-sm w-[130px] rounded-full"
            />
          </div>
          <Button type="submit" size="sm" variant="outline" className="h-8 w-8 p-0 rounded-full">
            <Plus className="h-3.5 w-3.5" />
          </Button>
        </form>
      </div>

      {/* Content */}
      {hashtags.length === 0 ? (
        <div className="rounded-xl border border-dashed p-10 text-center text-muted-foreground">
          <MessageCircle className="h-10 w-10 mx-auto mb-3 opacity-20" />
          <p className="text-sm font-medium">No hashtags added</p>
          <p className="text-xs mt-1">Add a hashtag above to see latest posts</p>
        </div>
      ) : isLoading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {[...Array(6)].map((_, i) => <TweetSkeleton key={i} />)}
        </div>
      ) : error || allEmpty ? (
        <div className="rounded-xl border border-dashed p-10 text-center text-muted-foreground">
          <MessageCircle className="h-10 w-10 mx-auto mb-3 opacity-20" />
          {error ? (
            <>
              <p className="text-sm font-medium">Could not load posts</p>
              <p className="text-xs mt-1 max-w-sm mx-auto">
                Twitter/X data requires access via Nitter RSS. Some servers may be unavailable — try again later.
              </p>
            </>
          ) : (
            <>
              <p className="text-sm font-medium">No posts found for #{activeHashtag}</p>
              <p className="text-xs mt-1">Try a different hashtag or check back soon.</p>
            </>
          )}
          <Button variant="outline" size="sm" className="mt-4" onClick={() => mutate()}>
            <RefreshCw className="h-3.5 w-3.5 mr-1.5" /> Retry
          </Button>
          <p className="text-[10px] mt-3 text-muted-foreground/60">
            Tip: Add <code className="bg-muted px-1 rounded">TWITTER_BEARER_TOKEN</code> to .env.local for the official Twitter API.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {activeTweets.length > 0
            ? activeTweets.map((tweet) => <TweetCard key={tweet.id} tweet={tweet} />)
            : (
              <div className="col-span-full text-center py-8 text-muted-foreground text-sm">
                No posts found for #{activeHashtag}
              </div>
            )}
        </div>
      )}

      {data && !data.useOfficialAPI && activeTweets.length > 0 && (
        <p className="text-[10px] text-muted-foreground/60 text-right">
          Data via Nitter (unofficial) · Results may vary
        </p>
      )}
    </section>
  );
}
