"use client";

import { useState, useEffect } from "react";
import { X, RotateCcw, Save, Settings2, Info, Sparkles, Send, Loader2, CheckCircle2, XCircle } from "lucide-react";
import { verifyBotToken } from "@/lib/telegram-client";
import {
  DashboardSettings,
  DEFAULT_SETTINGS,
  GROQ_MODELS,
  TRANSLATION_LANGUAGES,
} from "@/lib/settings";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";

interface SettingsPanelProps {
  isOpen: boolean;
  onClose: () => void;
  settings: DashboardSettings;
  onSave: (s: DashboardSettings) => void;
  onReset: () => void;
}

const selectClass =
  "flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2";

const labelClass = "block text-sm font-medium mb-1.5";
const hintClass = "text-[11px] text-muted-foreground mt-1 leading-relaxed";
const sectionClass = "space-y-5";
const sectionHeaderClass =
  "text-[11px] font-semibold text-muted-foreground uppercase tracking-widest pb-2 border-b";

export function SettingsPanel({
  isOpen,
  onClose,
  settings,
  onSave,
  onReset,
}: SettingsPanelProps) {
  const [draft, setDraft] = useState<DashboardSettings>(settings);
  const [saveState, setSaveState] = useState<"idle" | "saved">("idle");

  // Telegram bot verification state
  const [tgVerify, setTgVerify] = useState<{
    state: "idle" | "checking" | "ok" | "error";
    message?: string;
  }>({ state: "idle" });

  const handleVerifyTelegram = async () => {
    if (!draft.telegramBotToken.trim()) {
      setTgVerify({ state: "error", message: "Please enter a bot token first." });
      return;
    }
    setTgVerify({ state: "checking" });
    try {
      const r = await verifyBotToken(draft.telegramBotToken);
      if (r.ok && r.bot) {
        const name = r.bot.username ? `@${r.bot.username}` : r.bot.first_name || "bot";
        setTgVerify({ state: "ok", message: `Connected as ${name}` });
      } else {
        setTgVerify({ state: "error", message: r.error || "Invalid bot token" });
      }
    } catch (e) {
      setTgVerify({ state: "error", message: e instanceof Error ? e.message : "Failed to verify" });
    }
  };

  useEffect(() => {
    setDraft(settings);
  }, [settings]);

  // Trap scroll when open
  useEffect(() => {
    if (isOpen) document.body.style.overflow = "hidden";
    else document.body.style.overflow = "";
    return () => { document.body.style.overflow = ""; };
  }, [isOpen]);

  const set = (key: keyof DashboardSettings, value: string) =>
    setDraft((prev) => ({ ...prev, [key]: value }));

  const handleSave = async () => {
    onSave(draft);
    setSaveState("saved");
    // Clear the server-side cache so topic changes fetch fresh data
    try {
      await fetch("/api/cache/clear");
    } catch {
      // ignore — cache will expire naturally
    }
    setTimeout(() => {
      setSaveState("idle");
      onClose();
    }, 800);
  };

  const handleReset = () => {
    onReset();
    setDraft(DEFAULT_SETTINGS);
  };

  if (!isOpen) return null;

  return (
    <>
      {/* Backdrop */}
      <div
        className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm"
        onClick={onClose}
      />

      {/* Drawer */}
      <div className="fixed right-0 top-0 z-50 h-full w-full sm:max-w-[480px] bg-background border-l shadow-2xl flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between px-4 sm:px-6 py-3 sm:py-4 border-b shrink-0">
          <div className="flex items-center gap-2.5">
            <Settings2 className="h-5 w-5 text-primary" />
            <h2 className="text-base font-semibold">Dashboard Settings</h2>
          </div>
          <Button variant="ghost" size="sm" onClick={onClose} className="h-8 w-8 p-0">
            <X className="h-4 w-4" />
          </Button>
        </div>

        {/* Scrollable body */}
        <div className="flex-1 overflow-y-auto px-4 sm:px-6 py-4 sm:py-6 space-y-6 sm:space-y-8">

          {/* ── General ── */}
          <section className={sectionClass}>
            <p className={sectionHeaderClass}>General</p>

            <div>
              <label className={labelClass}>Dashboard Name</label>
              <Input
                value={draft.dashboardName}
                onChange={(e) => set("dashboardName", e.target.value)}
                placeholder="My News Dashboard"
              />
              <p className={hintClass}>Shown in the header and browser tab title.</p>
            </div>
          </section>

          {/* ── Search & Filter ── */}
          <section className={sectionClass}>
            <p className={sectionHeaderClass}>Search & Filtering</p>

            <div>
              <label className={labelClass}>Search Topic</label>
              <Input
                value={draft.searchTopic}
                onChange={(e) => set("searchTopic", e.target.value)}
                placeholder="e.g. Iran, Russia, Climate, Trump"
              />
              <p className={hintClass}>
                The main topic to search for across all news sources.
                Change this to track any topic. Save &amp; the page will refresh automatically.
              </p>
            </div>

            <div>
              <label className={labelClass}>Filter Keywords</label>
              <Textarea
                value={draft.filterKeywords}
                onChange={(e) => set("filterKeywords", e.target.value)}
                placeholder="Iran, Iranian, Tehran, IRGC, ..."
                className="min-h-[90px]"
              />
              <p className={hintClass}>
                Comma-separated. Used to filter RSS feed articles — articles must
                contain at least one keyword. If empty, the Search Topic is used.
              </p>
            </div>
          </section>

          {/* ── Twitter / X ── */}
          <section className={sectionClass}>
            <p className={sectionHeaderClass}>Twitter / X</p>

            <div>
              <label className={labelClass}>Hashtags to Track</label>
              <Input
                value={draft.twitterHashtags}
                onChange={(e) => set("twitterHashtags", e.target.value)}
                placeholder="Iran, Tehran, IRGC"
              />
              <p className={hintClass}>
                Comma-separated hashtags (without #). Shown in the Twitter section on the dashboard.
                You can also add/remove them directly on the page.
              </p>
            </div>

            <div>
              <label className={labelClass}>Twitter API Bearer Token</label>
              <Input
                type="password"
                value={draft.twitterBearerToken}
                onChange={(e) => set("twitterBearerToken", e.target.value)}
                placeholder="Enter your Twitter API v2 Bearer Token"
              />
              <p className={hintClass}>
                <strong>Optional.</strong> Without this, tweets are scraped via search engines (free, no account needed).
                To use the official Twitter API v2 for better results, paste your Bearer Token here.
                Get one at{" "}
                <a
                  href="https://developer.x.com/en/portal/dashboard"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-primary underline"
                >
                  developer.x.com
                </a>.
              </p>
            </div>
          </section>

          {/* ── Telegram Publisher ── */}
          <section className={sectionClass}>
            <p className={sectionHeaderClass}>
              <span className="flex items-center gap-1.5">
                <Send className="h-3 w-3" /> Telegram Publisher
              </span>
            </p>

            <a
              href="/telegram"
              className="block rounded-lg border-2 border-sky-500/40 bg-sky-500/5 hover:bg-sky-500/10 p-3 transition-colors group"
            >
              <div className="flex items-center gap-3">
                <div className="h-9 w-9 rounded-lg bg-sky-500 text-white flex items-center justify-center shrink-0">
                  <Send className="h-4 w-4" />
                </div>
                <div className="flex-1">
                  <p className="text-sm font-semibold text-foreground">Open Telegram Setup Page →</p>
                  <p className="text-[11px] text-muted-foreground">
                    Full setup wizard, channel verification, test send, activity log
                  </p>
                </div>
              </div>
            </a>

            {/* Channels summary */}
            {(() => {
              const list = draft.telegramChannels || [];
              const def = list.find((c) => c.id === draft.telegramDefaultChannelId) || list[0];
              const verified = list.filter((c) => c.verified).length;
              const hasToken = !!draft.telegramBotToken.trim();
              return (
                <div className="rounded-lg border bg-muted/30 p-3 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span
                        className={`h-2 w-2 rounded-full ${
                          hasToken && list.length > 0 && verified === list.length
                            ? "bg-green-500"
                            : hasToken
                            ? "bg-amber-500"
                            : "bg-muted-foreground/40"
                        }`}
                      />
                      <p className="text-xs font-medium">
                        {hasToken ? "Bot token saved" : "No bot token yet"}
                      </p>
                    </div>
                    <span className="text-[10px] text-muted-foreground">
                      {list.length} channel{list.length !== 1 ? "s" : ""}
                      {list.length > 0 && ` · ${verified}/${list.length} verified`}
                    </span>
                  </div>
                  {list.length > 0 ? (
                    <ul className="space-y-1">
                      {list.slice(0, 4).map((c) => (
                        <li key={c.id} className="flex items-center gap-1.5 text-[11px]">
                          <span
                            className={`h-1.5 w-1.5 rounded-full shrink-0 ${
                              c.verified ? "bg-green-500" : "bg-amber-500"
                            }`}
                          />
                          <span className="truncate flex-1 font-mono text-muted-foreground">
                            {c.label}
                          </span>
                          {c.id === def?.id && (
                            <span className="text-[10px] text-amber-600 dark:text-amber-400">★ default</span>
                          )}
                        </li>
                      ))}
                      {list.length > 4 && (
                        <li className="text-[10px] text-muted-foreground pl-3">
                          + {list.length - 4} more...
                        </li>
                      )}
                    </ul>
                  ) : (
                    <p className="text-[11px] text-muted-foreground">
                      No channels yet. Click <strong>Open Telegram Setup Page</strong> above to add some.
                    </p>
                  )}
                </div>
              );
            })()}

            <div>
              <label className={labelClass}>Bot Token (shared across all channels)</label>
              <Input
                type="password"
                value={draft.telegramBotToken}
                onChange={(e) => {
                  set("telegramBotToken", e.target.value);
                  setTgVerify({ state: "idle" });
                }}
                placeholder="123456789:ABC-DEF1234ghIkl-zyx57W2v1u123ew11"
                className="font-mono text-xs"
              />
              <p className={hintClass}>
                From <strong>@BotFather</strong> (<code className="bg-muted px-1 rounded font-mono text-[10px]">/newbot</code>). Stored locally in this browser only.
              </p>
            </div>

            <div className="flex items-center gap-2 flex-wrap">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={handleVerifyTelegram}
                disabled={tgVerify.state === "checking" || !draft.telegramBotToken.trim()}
                className="gap-1.5"
              >
                {tgVerify.state === "checking" ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    Checking...
                  </>
                ) : (
                  <>
                    <Send className="h-3.5 w-3.5" />
                    Verify Bot Token
                  </>
                )}
              </Button>
              {tgVerify.state === "ok" && (
                <span className="flex items-center gap-1 text-xs text-green-600 dark:text-green-400">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  {tgVerify.message}
                </span>
              )}
              {tgVerify.state === "error" && (
                <span className="flex items-center gap-1 text-xs text-red-600 dark:text-red-400">
                  <XCircle className="h-3.5 w-3.5" />
                  {tgVerify.message}
                </span>
              )}
            </div>

            <details className="rounded-lg border bg-muted/30 p-3 text-[11px] text-muted-foreground">
              <summary className="cursor-pointer select-none font-medium">
                Advanced: Telegram API ID / Hash (MTProto, optional)
              </summary>
              <div className="mt-3 space-y-3">
                <p className="leading-relaxed">
                  <strong>Not required.</strong> The Bot API above is enough to publish news.
                  These credentials enable advanced features (e.g. listing your channels) via{" "}
                  <a href="https://core.telegram.org/api/obtaining_api_id" target="_blank" rel="noopener noreferrer" className="text-primary underline">
                    the MTProto user API
                  </a>.
                </p>
                <div>
                  <label className={labelClass + " text-xs"}>API ID</label>
                  <Input
                    value={draft.telegramApiId}
                    onChange={(e) => set("telegramApiId", e.target.value)}
                    placeholder="25417419"
                    className="font-mono text-xs"
                  />
                </div>
                <div>
                  <label className={labelClass + " text-xs"}>API Hash</label>
                  <Input
                    type="password"
                    value={draft.telegramApiHash}
                    onChange={(e) => set("telegramApiHash", e.target.value)}
                    placeholder="abcd1234..."
                    className="font-mono text-xs"
                  />
                </div>
              </div>
            </details>
          </section>

          {/* ── Translation ── */}
          <section className={sectionClass}>
            <p className={sectionHeaderClass}>Translation</p>

            <div className="flex items-start gap-2 rounded-lg border bg-muted/40 p-3">
              <Info className="h-4 w-4 text-muted-foreground mt-0.5 shrink-0" />
              <p className={hintClass + " mt-0"}>
                Select a language below, then use the{" "}
                <strong>&quot;Translate&quot;</strong> button in the header to translate
                all visible articles. Individual articles can also be translated
                using the button on each card.
              </p>
            </div>

            <div>
              <label className={labelClass}>Target Language</label>
              <select
                value={draft.translationTargetLanguage}
                onChange={(e) => set("translationTargetLanguage", e.target.value)}
                className={selectClass}
              >
                {TRANSLATION_LANGUAGES.map((lang) => (
                  <option key={lang} value={lang}>
                    {lang}
                  </option>
                ))}
              </select>
              <p className={hintClass}>
                When set to a non-English language, a &quot;Translate&quot; button appears in the header.
              </p>
            </div>
          </section>

          {/* ── AI Rewrite ── */}
          <section className={sectionClass}>
            <p className={sectionHeaderClass}>
              <span className="flex items-center gap-1.5">
                <Sparkles className="h-3 w-3" /> AI Rewrite
              </span>
            </p>

            <div className="flex items-start gap-2 rounded-lg border bg-muted/40 p-3">
              <Sparkles className="h-4 w-4 text-primary mt-0.5 shrink-0" />
              <p className={hintClass + " mt-0"}>
                Write simple instructions and the AI will rewrite article titles &
                descriptions accordingly. Use the <strong>&quot;AI Rewrite&quot;</strong>{" "}
                button in the header to apply.
              </p>
            </div>

            <div>
              <label className={labelClass}>Your Instructions</label>
              <Textarea
                value={draft.aiCustomPrompt}
                onChange={(e) => set("aiCustomPrompt", e.target.value)}
                className="min-h-[100px]"
                placeholder={`Examples:\n• Summarize each headline in under 15 words\n• Make titles more dramatic and clickable\n• Rewrite for a financial audience\n• Add relevant emoji to each title`}
              />
              <p className={hintClass}>
                Write what you want the AI to do. Keep it simple — no coding needed!
                When saved, an <strong>&quot;AI Rewrite&quot;</strong> button will appear in the header.
              </p>
            </div>

            <div>
              <label className={labelClass}>AI Model</label>
              <select
                value={draft.translationModel}
                onChange={(e) => set("translationModel", e.target.value)}
                className={selectClass}
              >
                {GROQ_MODELS.map((m) => (
                  <option key={m.value} value={m.value}>
                    {m.label}
                  </option>
                ))}
              </select>
              <p className={hintClass}>
                Used for both translation and AI rewrite. Groq provides fast, free inference.
              </p>
            </div>

            <div className="flex items-start gap-2 rounded-lg border bg-muted/40 p-3">
              <Info className="h-4 w-4 text-muted-foreground mt-0.5 shrink-0" />
              <p className={hintClass + " mt-0"}>
                Need a Groq API key? Add{" "}
                <code className="rounded bg-muted px-1 font-mono text-[10px]">
                  GROQ_API_KEY
                </code>{" "}
                to{" "}
                <code className="rounded bg-muted px-1 font-mono text-[10px]">.env.local</code>.
                Get a free key at{" "}
                <a
                  href="https://console.groq.com"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-primary underline"
                >
                  console.groq.com
                </a>
                .
              </p>
            </div>
          </section>
        </div>

        {/* Footer */}
        <div className="border-t px-4 sm:px-6 py-3 sm:py-4 flex items-center justify-between gap-3 shrink-0 bg-background">
          <Button
            variant="ghost"
            size="sm"
            onClick={handleReset}
            className="gap-1.5 text-muted-foreground hover:text-foreground"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset Defaults
          </Button>
          <div className="flex gap-2">
            <Button variant="outline" size="sm" onClick={onClose}>
              Cancel
            </Button>
            <Button size="sm" onClick={handleSave} className="gap-1.5 min-w-[110px]">
              <Save className="h-3.5 w-3.5" />
              {saveState === "saved" ? "Saved ✓" : "Save Changes"}
            </Button>
          </div>
        </div>
      </div>
    </>
  );
}
