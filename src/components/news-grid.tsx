"use client";

import { useState, useEffect } from "react";
import { Article } from "@/lib/types";
import { NewsCard } from "./news-card";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { Newspaper, ChevronDown } from "lucide-react";
import { TranslationEntry } from "@/app/page";

const PAGE_SIZE = 30;

interface NewsGridProps {
  articles: Article[];
  isLoading: boolean;
  translations?: Map<string, TranslationEntry>;
  rewrites?: Map<string, TranslationEntry>;
  onExpand?: (article: Article) => void;
}

function LoadingSkeleton() {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      {[...Array(9)].map((_, i) => (
        <div key={i} className="rounded-lg border bg-card overflow-hidden">
          <Skeleton className="h-48 w-full rounded-none" />
          <div className="p-4 space-y-3">
            <Skeleton className="h-4 w-3/4" />
            <Skeleton className="h-4 w-full" />
            <Skeleton className="h-3 w-1/2" />
          </div>
        </div>
      ))}
    </div>
  );
}

export function NewsGrid({ articles, isLoading, translations, rewrites, onExpand }: NewsGridProps) {
  const [visible, setVisible] = useState(PAGE_SIZE);

  // Reset pagination whenever the article list changes (filter/search/refresh)
  useEffect(() => {
    setVisible(PAGE_SIZE);
  }, [articles]);

  if (isLoading) return <LoadingSkeleton />;

  if (articles.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-muted-foreground">
        <Newspaper className="h-16 w-16 mb-4 opacity-20" />
        <h3 className="text-lg font-semibold mb-1">No articles found</h3>
        <p className="text-sm">Try adjusting your filters or search query.</p>
      </div>
    );
  }

  const shown = articles.slice(0, visible);
  const hasMore = visible < articles.length;

  return (
    <>
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3 sm:gap-4">
        {shown.map((article) => (
          <NewsCard
            key={article.id}
            article={article}
            globalTranslation={translations?.get(article.id)}
            globalRewrite={rewrites?.get(article.id)}
            onExpand={onExpand}
          />
        ))}
      </div>
      {hasMore && (
        <div className="flex justify-center mt-6">
          <Button
            variant="outline"
            onClick={() => setVisible((v) => v + PAGE_SIZE)}
            className="gap-2"
          >
            <ChevronDown className="h-4 w-4" />
            Load more ({articles.length - visible} remaining)
          </Button>
        </div>
      )}
    </>
  );
}
