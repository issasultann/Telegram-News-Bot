"use client";

import { useEffect, useState } from "react";
import { Article, API_SOURCES } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { formatDistanceToNow, format } from "date-fns";
import {
  X,
  ExternalLink,
  Copy,
  Check,
  Calendar,
  Globe2,
} from "lucide-react";
import { TranslationEntry } from "@/app/page";

interface NewsModalProps {
  article: Article | null;
  onClose: () => void;
  translation?: TranslationEntry;
  rewrite?: TranslationEntry;
}

export function NewsModal({ article, onClose, translation, rewrite }: NewsModalProps) {
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!article) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = prev;
      window.removeEventListener("keydown", onKey);
    };
  }, [article, onClose]);

  if (!article) return null;

  const sourceInfo = API_SOURCES[article.apiSource];
  const publishedDate = new Date(article.publishedAt);
  const isValidDate = !isNaN(publishedDate.getTime());
  const timeAgo = isValidDate ? formatDistanceToNow(publishedDate, { addSuffix: true }) : "Unknown date";
  const fullDate = isValidDate ? format(publishedDate, "PPpp") : "";

  const displayTitle = translation?.title || rewrite?.title || article.title;
  const displayDesc = translation?.description || rewrite?.description || article.description;

  const isTranslated = !!translation;
  const isRewritten = !!rewrite && !translation;

  const handleCopy = async () => {
    const lines = [
      `📰 ${displayTitle}`,
      "",
      displayDesc,
      "",
      `🔗 ${article.url}`,
      `📡 Source: ${article.source} · ${timeAgo}`,
    ];
    if (article.imageUrl) lines.push(`🖼️ Image: ${article.imageUrl}`);

    try {
      await navigator.clipboard.writeText(lines.join("\n"));
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // fallback
      const el = document.createElement("textarea");
      el.value = lines.join("\n");
      document.body.appendChild(el);
      el.select();
      document.execCommand("copy");
      document.body.removeChild(el);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  return (
    <>
      {/* Backdrop */}
      <div
        className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm"
        onClick={onClose}
      />

      {/* Modal */}
      <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center sm:p-4 pointer-events-none">
        <div
          className="relative bg-background border-t sm:border rounded-t-2xl sm:rounded-2xl shadow-2xl w-full max-w-2xl max-h-[95vh] sm:max-h-[90vh] overflow-y-auto pointer-events-auto flex flex-col"
          onClick={(e) => e.stopPropagation()}
        >
          {/* Hero image */}
          {article.imageUrl && (
            <div className="relative w-full h-44 sm:h-64 bg-muted shrink-0 rounded-t-2xl overflow-hidden">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={article.imageUrl}
                alt={article.title}
                className="w-full h-full object-cover"
                onError={(e) => { (e.target as HTMLImageElement).parentElement!.style.display = "none"; }}
              />
              {/* Gradient overlay */}
              <div className="absolute inset-0 bg-gradient-to-t from-black/60 to-transparent" />

              {/* Badges on image */}
              <div className="absolute bottom-3 left-4 flex gap-2 flex-wrap">
                <Badge
                  className="text-xs"
                  style={{ backgroundColor: sourceInfo.color, color: "white", border: "none" }}
                >
                  {sourceInfo.icon} {sourceInfo.name}
                </Badge>
                {isTranslated && (
                  <Badge className="text-xs bg-primary text-primary-foreground">🌐 Translated</Badge>
                )}
                {isRewritten && (
                  <Badge className="text-xs bg-purple-500 text-white">✨ AI Rewritten</Badge>
                )}
              </div>

              {/* Close button on image */}
              <button
                onClick={onClose}
                className="absolute top-3 right-3 h-8 w-8 rounded-full bg-black/50 hover:bg-black/70 flex items-center justify-center text-white transition-colors"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          )}

          {/* Content */}
          <div className="flex flex-col flex-1 p-4 sm:p-6 gap-3 sm:gap-4">
            {/* Header row when no image */}
            {!article.imageUrl && (
              <div className="flex items-start justify-between gap-3">
                <div className="flex gap-2 flex-wrap">
                  <Badge
                    className="text-xs"
                    style={{ backgroundColor: sourceInfo.color, color: "white", border: "none" }}
                  >
                    {sourceInfo.icon} {sourceInfo.name}
                  </Badge>
                  {isTranslated && (
                    <Badge className="text-xs bg-primary text-primary-foreground">🌐 Translated</Badge>
                  )}
                  {isRewritten && (
                    <Badge className="text-xs bg-purple-500 text-white">✨ AI Rewritten</Badge>
                  )}
                </div>
                <button
                  onClick={onClose}
                  className="shrink-0 h-7 w-7 rounded-full border flex items-center justify-center text-muted-foreground hover:text-foreground hover:bg-muted transition-colors"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            )}

            {/* Title */}
            <h2 className="text-lg sm:text-xl font-bold leading-snug">{displayTitle}</h2>

            {/* Source info box */}
            <div className="flex items-center gap-3 p-3 rounded-lg bg-muted/50 border border-border/40">
              <div className="flex items-center justify-center h-9 w-9 rounded-lg shrink-0" style={{ backgroundColor: sourceInfo.color + "20" }}>
                <Globe2 className="h-4 w-4" style={{ color: sourceInfo.color }} />
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-semibold truncate">{article.source}</p>
                <p className="text-xs text-muted-foreground truncate">
                  via {sourceInfo.name} · {fullDate || timeAgo}
                </p>
              </div>
            </div>

            {/* Description */}
            <p className="text-sm leading-relaxed text-foreground/80 whitespace-pre-line">
              {displayDesc}
            </p>

            {/* Original text if showing translation/rewrite */}
            {(isTranslated || isRewritten) && (
              <details className="text-xs text-muted-foreground border rounded-lg p-3">
                <summary className="cursor-pointer font-medium mb-2 select-none">
                  Show original text
                </summary>
                <p className="mt-2 leading-relaxed">{article.title}</p>
                {article.description && (
                  <p className="mt-1 leading-relaxed">{article.description}</p>
                )}
              </details>
            )}

            {/* Categories */}
            {article.categories.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {article.categories.slice(0, 6).map((cat, i) => (
                  <Badge key={i} variant="secondary" className="text-xs">
                    {typeof cat === "string" ? cat : String(cat)}
                  </Badge>
                ))}
              </div>
            )}

            {/* Actions */}
            <div className="flex flex-col sm:flex-row gap-2 pt-2 border-t mt-auto">
              <Button
                variant="outline"
                size="sm"
                onClick={handleCopy}
                className="gap-1.5 flex-1 sm:flex-none"
              >
                {copied ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-green-500" />
                    Copied!
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5" />
                    Copy Article
                  </>
                )}
              </Button>
              <a
                href={article.url}
                target="_blank"
                rel="noopener noreferrer"
                className="flex-1 sm:flex-none"
              >
                <Button size="sm" className="gap-1.5 w-full">
                  <ExternalLink className="h-3.5 w-3.5" />
                  Read Full Article
                </Button>
              </a>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
