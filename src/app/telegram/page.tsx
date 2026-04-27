"use client";

import { useState, useEffect, useCallback, useMemo } from "react";
import Link from "next/link";
import { useSettings } from "@/hooks/use-settings";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { ThemeToggle } from "@/components/theme-toggle";
import {
  ArrowLeft,
  Send,
  Bot,
  Hash,
  CheckCircle2,
  XCircle,
  Loader2,
  AlertTriangle,
  Trash2,
  ExternalLink,
  Eye,
  Sparkles,
  Globe,
  Newspaper,
  MessageCircle,
  History,
  Save,
} from "lucide-react";
import {
  verifyBotToken,
  getChat,
  sendTestMessage,
  TelegramChat,
} from "@/lib/telegram-client";
import {
  loadTelegramHistory,
  appendTelegramHistory,
  clearTelegramHistory,
  TelegramHistoryEntry,
} from "@/lib/telegram-history";
import { formatDistanceToNow } from "date-fns";

// ─────────────────────────────────────────────────────────────────────
// Helpers
// ─────────────────────────────────────────────────────────────────────

function formatChatId(raw: string): string {
  let s = (raw || "").trim();
  if (!s) return "";

  // Strip Telegram URL prefixes
  const urlMatch = s.match(
    /^(?:https?:\/\/)?(?:www\.)?(?:t\.me|telegram\.me|telegram\.dog)\/(.+)$/i
  );
  if (urlMatch) {
    s = urlMatch[1].split("/")[0].replace(/^@/, "");
  }

  // Numeric (positive or negative) — keep as-is
  if (/^-?\d+$/.test(s)) return s;
  // Already prefixed with @ — keep
  if (s.startsWith("@")) return s;
  // Private invite link fragment — pass through (will fail with chat-not-found)
  if (s.startsWith("+")) return s;
  // Anything else looks like a username — prefix
  return `@${s}`;
}

function describeChat(chat: TelegramChat | undefined): string {
  if (!chat) return "";
  const title = chat.title || chat.username || chat.first_name || "Unknown";
  const type = chat.type ? ` · ${chat.type}` : "";
  const count = chat.member_count !== undefined
    ? ` · ${chat.member_count.toLocaleString()} members`
    : "";
  return `${title}${type}${count}`;
}

function humanError(err: string): string {
  const e = err.toLowerCase();
  if (e.includes("unauthorized") || e.includes("invalid bot token")) {
    return "Invalid bot token. Open @BotFather and use /token to copy the correct one.";
  }
  if (e.includes("chat not found")) {
    return "Channel not found. Make sure: (1) the bot is added as administrator, (2) the chat ID is correct (e.g. @yourchannel or -1001234567890).";
  }
  if (e.includes("not enough rights") || e.includes("forbidden")) {
    return "Bot doesn't have permission. Make the bot an administrator with 'Post Messages' permission in your channel.";
  }
  if (e.includes("network")) {
    return "Network error reaching Telegram. Try again in a few seconds.";
  }
  return err;
}

// ─────────────────────────────────────────────────────────────────────
// Page
// ─────────────────────────────────────────────────────────────────────

export default function TelegramPage() {
  const { settings, saveSettings, isLoaded } = useSettings();

  // Local form state — separate from saved settings so user can edit then Save
  const [botToken, setBotToken] = useState("");
  const [chatId, setChatId] = useState("");
  const [showToken, setShowToken] = useState(false);

  // Verification state
  const [botCheck, setBotCheck] = useState<{
    state: "idle" | "checking" | "ok" | "error";
    bot?: { username?: string; first_name?: string; id: number };
    error?: string;
  }>({ state: "idle" });

  const [chatCheck, setChatCheck] = useState<{
    state: "idle" | "checking" | "ok" | "error";
    chat?: TelegramChat;
    error?: string;
  }>({ state: "idle" });

  const [testSendState, setTestSendState] = useState<{
    state: "idle" | "sending" | "ok" | "error";
    message?: string;
  }>({ state: "idle" });

  const [savedNotice, setSavedNotice] = useState(false);

  // Activity log
  const [history, setHistory] = useState<TelegramHistoryEntry[]>([]);

  // Load settings into form once
  useEffect(() => {
    if (isLoaded) {
      setBotToken(settings.telegramBotToken);
      setChatId(settings.telegramChatId);
    }
  }, [isLoaded, settings.telegramBotToken, settings.telegramChatId]);

  // Load history + listen for updates
  useEffect(() => {
    setHistory(loadTelegramHistory());
    const handler = () => setHistory(loadTelegramHistory());
    window.addEventListener("telegram-history-updated", handler);
    window.addEventListener("storage", handler);
    return () => {
      window.removeEventListener("telegram-history-updated", handler);
      window.removeEventListener("storage", handler);
    };
  }, []);

  // Auto-verify bot token after typing stops (1s debounce)
  useEffect(() => {
    if (!botToken.trim()) {
      setBotCheck({ state: "idle" });
      return;
    }
    const t = setTimeout(async () => {
      setBotCheck({ state: "checking" });
      try {
        const r = await verifyBotToken(botToken);
        if (r.ok && r.bot) {
          setBotCheck({ state: "ok", bot: r.bot });
        } else {
          setBotCheck({ state: "error", error: humanError(r.error || "Verification failed") });
        }
      } catch (e) {
        setBotCheck({
          state: "error",
          error: humanError(e instanceof Error ? e.message : "Verification failed"),
        });
      }
    }, 800);
    return () => clearTimeout(t);
  }, [botToken]);

  // Auto-verify chat once both are present + bot is OK (1s debounce)
  useEffect(() => {
    if (botCheck.state !== "ok" || !chatId.trim()) {
      setChatCheck({ state: "idle" });
      return;
    }
    const t = setTimeout(async () => {
      setChatCheck({ state: "checking" });
      try {
        const r = await getChat(botToken, chatId);
        if (r.ok && r.chat) {
          setChatCheck({ state: "ok", chat: r.chat });
        } else {
          setChatCheck({ state: "error", error: humanError(r.error || "Chat verification failed") });
        }
      } catch (e) {
        setChatCheck({
          state: "error",
          error: humanError(e instanceof Error ? e.message : "Chat verification failed"),
        });
      }
    }, 800);
    return () => clearTimeout(t);
  }, [botToken, chatId, botCheck.state]);

  const handleSave = useCallback(() => {
    saveSettings({
      ...settings,
      telegramBotToken: botToken.trim(),
      telegramChatId: chatId.trim(),
    });
    setSavedNotice(true);
    setTimeout(() => setSavedNotice(false), 2000);
  }, [saveSettings, settings, botToken, chatId]);

  const handleSendTest = useCallback(async () => {
    if (!botToken.trim() || !chatId.trim()) {
      setTestSendState({ state: "error", message: "Enter a bot token and chat ID first." });
      setTimeout(() => setTestSendState({ state: "idle" }), 3000);
      return;
    }
    setTestSendState({ state: "sending" });
    try {
      const r = await sendTestMessage(botToken, chatId);
      if (r.ok) {
        setTestSendState({ state: "ok", message: "Test message sent! Check your channel." });
        appendTelegramHistory({
          kind: "test",
          status: "sent",
          title: "Connection test message",
          chatId,
          detail: r.result?.messageId ? `messageId ${r.result.messageId}` : undefined,
        });
      } else {
        const msg = humanError(r.error || "Failed to send test");
        setTestSendState({ state: "error", message: msg });
        appendTelegramHistory({
          kind: "test",
          status: "failed",
          title: "Connection test message",
          chatId,
          detail: msg,
        });
      }
    } catch (e) {
      const msg = humanError(e instanceof Error ? e.message : "Failed to send test");
      setTestSendState({ state: "error", message: msg });
      appendTelegramHistory({
        kind: "test",
        status: "failed",
        title: "Connection test message",
        chatId,
        detail: msg,
      });
    } finally {
      setTimeout(() => setTestSendState({ state: "idle" }), 5000);
    }
  }, [botToken, chatId]);

  const handleClearHistory = () => {
    if (window.confirm("Clear all activity log entries?")) {
      clearTelegramHistory();
    }
  };

  const formChanged =
    botToken.trim() !== settings.telegramBotToken.trim() ||
    chatId.trim() !== settings.telegramChatId.trim();

  const allReady =
    botCheck.state === "ok" && chatCheck.state === "ok" && !formChanged;

  // Stats
  const stats = useMemo(() => {
    const sent = history.filter((h) => h.status === "sent").length;
    const failed = history.filter((h) => h.status === "failed").length;
    return { sent, failed, total: history.length };
  }, [history]);

  if (!isLoaded) return null;

  return (
    <div className="min-h-screen bg-background">
      {/* Header */}
      <header className="sticky top-0 z-40 border-b bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60">
        <div className="max-w-5xl mx-auto px-3 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-14 sm:h-16 gap-2 sm:gap-4">
            <div className="flex items-center gap-2 sm:gap-3 min-w-0">
              <Link href="/">
                <Button variant="ghost" size="sm" className="gap-1 sm:gap-1.5 text-muted-foreground hover:text-foreground h-8 px-2 sm:px-3">
                  <ArrowLeft className="h-4 w-4" />
                  <span className="hidden sm:inline">Dashboard</span>
                </Button>
              </Link>
              <div className="h-5 w-px bg-border hidden sm:block" />
              <div className="flex items-center gap-2 min-w-0">
                <div className="h-7 w-7 sm:h-8 sm:w-8 rounded-lg bg-sky-500/15 flex items-center justify-center shrink-0">
                  <Send className="h-3.5 w-3.5 sm:h-4 sm:w-4 text-sky-500" />
                </div>
                <div className="min-w-0">
                  <h1 className="text-sm sm:text-base font-bold leading-tight truncate">Telegram Publisher</h1>
                  <p className="text-[10px] sm:text-xs text-muted-foreground truncate">
                    Connect your bot to broadcast news & tweets
                  </p>
                </div>
              </div>
            </div>
            <ThemeToggle />
          </div>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-3 sm:px-6 lg:px-8 py-6 space-y-6">
        {/* ── Connection status hero ───────────────────────────────── */}
        <div
          className={`rounded-xl border-2 p-5 sm:p-6 transition-colors ${
            allReady
              ? "border-green-500/50 bg-green-500/5"
              : botCheck.state === "ok" || chatCheck.state === "ok"
              ? "border-amber-500/40 bg-amber-500/5"
              : "border-border bg-muted/30"
          }`}
        >
          <div className="flex flex-col sm:flex-row sm:items-center gap-4">
            <div
              className={`h-14 w-14 rounded-full flex items-center justify-center shrink-0 ${
                allReady
                  ? "bg-green-500/15"
                  : "bg-sky-500/15"
              }`}
            >
              {allReady ? (
                <CheckCircle2 className="h-7 w-7 text-green-500" />
              ) : (
                <Bot className="h-7 w-7 text-sky-500" />
              )}
            </div>
            <div className="flex-1 min-w-0">
              <h2 className="text-lg sm:text-xl font-bold">
                {allReady ? "Connected & Ready" : "Set up your Telegram channel"}
              </h2>
              <p className="text-sm text-muted-foreground mt-0.5">
                {allReady ? (
                  <>
                    Bot <span className="font-medium text-foreground">@{botCheck.bot?.username}</span> can post to{" "}
                    <span className="font-medium text-foreground">{chatCheck.chat?.title || chatId}</span>
                    {chatCheck.chat?.member_count !== undefined && (
                      <> · {chatCheck.chat.member_count.toLocaleString()} members</>
                    )}
                  </>
                ) : (
                  "Follow the steps below to enable one-click publishing of news and tweets."
                )}
              </p>
            </div>
            {allReady && (
              <Badge variant="outline" className="border-green-500/40 text-green-600 dark:text-green-400 self-start sm:self-center">
                Active
              </Badge>
            )}
          </div>
        </div>

        {/* ── Setup wizard ─────────────────────────────────────────── */}
        <div className="rounded-xl border bg-card overflow-hidden">
          <div className="px-5 py-4 border-b bg-muted/30">
            <h3 className="font-semibold flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-sky-500" /> Setup
            </h3>
            <p className="text-xs text-muted-foreground mt-0.5">
              Three steps. Takes about 2 minutes.
            </p>
          </div>

          <div className="p-5 sm:p-6 space-y-6">
            {/* Step 1: Bot Token */}
            <Step
              number={1}
              title="Create a bot and paste its token"
              done={botCheck.state === "ok"}
              loading={botCheck.state === "checking"}
              error={botCheck.state === "error"}
            >
              <p className="text-xs text-muted-foreground leading-relaxed">
                Open Telegram and message{" "}
                <a
                  href="https://t.me/BotFather"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-primary underline font-medium"
                >
                  @BotFather
                </a>
                . Send <code className="bg-muted px-1.5 py-0.5 rounded font-mono text-[11px]">/newbot</code> and follow the prompts. Copy the bot token (looks like{" "}
                <code className="bg-muted px-1.5 py-0.5 rounded font-mono text-[11px]">123456:ABC-DEF...</code>) and paste below.
              </p>
              <div className="flex flex-col sm:flex-row gap-2 items-stretch sm:items-center">
                <div className="relative flex-1">
                  <Bot className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                  <Input
                    type={showToken ? "text" : "password"}
                    value={botToken}
                    onChange={(e) => setBotToken(e.target.value)}
                    placeholder="123456789:ABC-DEF1234ghIkl-zyx57W2v1u123ew11"
                    className="pl-9 pr-20 font-mono text-xs"
                    autoComplete="off"
                    spellCheck={false}
                  />
                  <button
                    type="button"
                    onClick={() => setShowToken((v) => !v)}
                    className="absolute right-2 top-1/2 -translate-y-1/2 text-[10px] uppercase text-muted-foreground hover:text-foreground px-2 py-1 rounded"
                  >
                    {showToken ? "Hide" : "Show"}
                  </button>
                </div>
              </div>
              {botCheck.state === "ok" && botCheck.bot && (
                <div className="flex items-center gap-2 text-xs text-green-600 dark:text-green-400">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Verified: <strong>@{botCheck.bot.username}</strong> ({botCheck.bot.first_name})
                </div>
              )}
              {botCheck.state === "error" && botCheck.error && (
                <div className="flex items-start gap-2 text-xs text-red-600 dark:text-red-400">
                  <XCircle className="h-3.5 w-3.5 mt-0.5 shrink-0" />
                  <span>{botCheck.error}</span>
                </div>
              )}
              {botCheck.state === "checking" && (
                <div className="flex items-center gap-2 text-xs text-muted-foreground">
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  Verifying bot token...
                </div>
              )}
            </Step>

            {/* Step 2: Add to channel */}
            <Step
              number={2}
              title="Add the bot to your channel as Administrator"
              done={chatCheck.state === "ok"}
              loading={chatCheck.state === "checking"}
              error={chatCheck.state === "error"}
              disabled={botCheck.state !== "ok"}
            >
              <p className="text-xs text-muted-foreground leading-relaxed">
                In your channel: <strong>Settings → Administrators → Add Administrator</strong>, search for your bot, and grant it{" "}
                <strong>&quot;Post Messages&quot;</strong> permission. Without admin rights, the bot cannot post.
              </p>
              <p className="text-xs text-muted-foreground leading-relaxed">
                Then enter your channel below. We accept any of these formats:
              </p>
              <ul className="text-xs text-muted-foreground leading-relaxed list-disc pl-5 space-y-0.5">
                <li>
                  Public channel username:{" "}
                  <code className="bg-muted px-1.5 py-0.5 rounded font-mono text-[11px]">@yourchannel</code>{" "}
                  or just <code className="bg-muted px-1.5 py-0.5 rounded font-mono text-[11px]">yourchannel</code>
                </li>
                <li>
                  Channel URL:{" "}
                  <code className="bg-muted px-1.5 py-0.5 rounded font-mono text-[11px]">https://t.me/yourchannel</code>
                </li>
                <li>
                  Private channel numeric ID:{" "}
                  <code className="bg-muted px-1.5 py-0.5 rounded font-mono text-[11px]">-1001234567890</code>{" "}
                  (forward any message from your channel to{" "}
                  <a
                    href="https://t.me/userinfobot"
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-primary underline"
                  >
                    @userinfobot
                  </a>{" "}
                  to find it)
                </li>
              </ul>
              <div className="flex flex-col sm:flex-row gap-2">
                <div className="relative flex-1">
                  <Hash className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                  <Input
                    value={chatId}
                    onChange={(e) => setChatId(e.target.value)}
                    onBlur={() => setChatId(formatChatId(chatId))}
                    placeholder="@yourchannel · -1001234567890 · t.me/yourchannel"
                    className="pl-9 font-mono text-xs"
                    autoComplete="off"
                    spellCheck={false}
                    disabled={botCheck.state !== "ok"}
                  />
                </div>
              </div>
              {chatCheck.state === "ok" && chatCheck.chat && (
                <div className="flex items-start gap-2 text-xs text-green-600 dark:text-green-400">
                  <CheckCircle2 className="h-3.5 w-3.5 mt-0.5 shrink-0" />
                  <div>
                    Verified: <strong>{chatCheck.chat.title || chatCheck.chat.username || "Chat"}</strong>{" "}
                    <span className="text-muted-foreground">({describeChat(chatCheck.chat)})</span>
                  </div>
                </div>
              )}
              {chatCheck.state === "error" && chatCheck.error && (
                <div className="flex items-start gap-2 text-xs text-red-600 dark:text-red-400">
                  <XCircle className="h-3.5 w-3.5 mt-0.5 shrink-0" />
                  <span>{chatCheck.error}</span>
                </div>
              )}
              {chatCheck.state === "checking" && (
                <div className="flex items-center gap-2 text-xs text-muted-foreground">
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  Verifying channel...
                </div>
              )}
            </Step>

            {/* Step 3: Test */}
            <Step
              number={3}
              title="Send a test message to confirm everything works"
              done={testSendState.state === "ok"}
              loading={testSendState.state === "sending"}
              error={testSendState.state === "error"}
              disabled={chatCheck.state !== "ok"}
            >
              <p className="text-xs text-muted-foreground leading-relaxed">
                We&apos;ll send a small &quot;Hello from your dashboard&quot; message to the channel. It can be safely deleted afterwards.
              </p>
              <div className="flex flex-wrap items-center gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  onClick={handleSendTest}
                  disabled={chatCheck.state !== "ok" || testSendState.state === "sending"}
                  className="gap-2"
                >
                  {testSendState.state === "sending" ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Send className="h-3.5 w-3.5" />
                  )}
                  Send Test Message
                </Button>
                {testSendState.state === "ok" && (
                  <span className="flex items-center gap-1.5 text-xs text-green-600 dark:text-green-400">
                    <CheckCircle2 className="h-3.5 w-3.5" /> {testSendState.message}
                  </span>
                )}
                {testSendState.state === "error" && testSendState.message && (
                  <span className="flex items-center gap-1.5 text-xs text-red-600 dark:text-red-400">
                    <XCircle className="h-3.5 w-3.5" /> {testSendState.message}
                  </span>
                )}
              </div>
            </Step>

            {/* Save button */}
            {formChanged && (
              <div className="rounded-lg border border-amber-500/30 bg-amber-500/5 p-3 flex flex-col sm:flex-row items-start sm:items-center gap-3">
                <AlertTriangle className="h-4 w-4 text-amber-600 dark:text-amber-400 shrink-0" />
                <p className="text-sm flex-1">
                  You have unsaved changes. Click <strong>Save</strong> to make the Send buttons on news and tweet cards use this configuration.
                </p>
                <Button size="sm" onClick={handleSave} className="gap-1.5 shrink-0">
                  <Save className="h-3.5 w-3.5" />
                  {savedNotice ? "Saved ✓" : "Save"}
                </Button>
              </div>
            )}
            {!formChanged && botToken && chatId && (
              <div className="rounded-lg border border-green-500/30 bg-green-500/5 p-3 flex items-start sm:items-center gap-3">
                <CheckCircle2 className="h-4 w-4 text-green-600 dark:text-green-400 shrink-0" />
                <p className="text-sm">
                  Settings saved. Use the <strong>Send</strong> button on any card, or <strong>Publish All</strong> to bulk-broadcast.
                </p>
              </div>
            )}
          </div>
        </div>

        {/* ── Stats + Activity log ─────────────────────────────────── */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          {/* Stats */}
          <div className="lg:col-span-1 space-y-3">
            <StatCard
              icon={<CheckCircle2 className="h-4 w-4" />}
              label="Sent"
              value={stats.sent}
              tone="green"
            />
            <StatCard
              icon={<XCircle className="h-4 w-4" />}
              label="Failed"
              value={stats.failed}
              tone="red"
            />
            <StatCard
              icon={<History className="h-4 w-4" />}
              label="Total"
              value={stats.total}
              tone="muted"
            />
          </div>

          {/* Activity log */}
          <div className="lg:col-span-2 rounded-xl border bg-card overflow-hidden flex flex-col">
            <div className="px-5 py-4 border-b bg-muted/30 flex items-center justify-between">
              <h3 className="font-semibold flex items-center gap-2">
                <History className="h-4 w-4 text-sky-500" /> Activity Log
              </h3>
              {history.length > 0 && (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleClearHistory}
                  className="gap-1.5 text-muted-foreground hover:text-foreground h-7"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Clear
                </Button>
              )}
            </div>
            <div className="flex-1 max-h-[480px] overflow-y-auto">
              {history.length === 0 ? (
                <div className="p-8 text-center text-sm text-muted-foreground">
                  <Eye className="h-8 w-8 mx-auto mb-2 opacity-40" />
                  No messages sent yet. Try sending a test message above, or click the{" "}
                  <Send className="h-3 w-3 inline-block" /> button on any news/tweet card.
                </div>
              ) : (
                <ul className="divide-y">
                  {history.map((entry) => (
                    <HistoryRow key={entry.id} entry={entry} />
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>

        {/* ── Quick links ──────────────────────────────────────────── */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <Link
            href="/"
            className="rounded-lg border bg-card p-4 hover:border-primary/40 hover:shadow-md transition-all flex items-center gap-3 group"
          >
            <div className="h-10 w-10 rounded-lg bg-primary/10 flex items-center justify-center shrink-0">
              <Newspaper className="h-5 w-5 text-primary" />
            </div>
            <div className="flex-1 min-w-0">
              <p className="font-medium text-sm">News Dashboard</p>
              <p className="text-xs text-muted-foreground">Browse and publish articles</p>
            </div>
            <ArrowLeft className="h-4 w-4 text-muted-foreground rotate-180 group-hover:translate-x-1 transition-transform" />
          </Link>
          <Link
            href="/twitter"
            className="rounded-lg border bg-card p-4 hover:border-sky-400/40 hover:shadow-md transition-all flex items-center gap-3 group"
          >
            <div className="h-10 w-10 rounded-lg bg-sky-500/10 flex items-center justify-center shrink-0">
              <MessageCircle className="h-5 w-5 text-sky-500" />
            </div>
            <div className="flex-1 min-w-0">
              <p className="font-medium text-sm">Twitter / X Feed</p>
              <p className="text-xs text-muted-foreground">Browse and publish tweets</p>
            </div>
            <ArrowLeft className="h-4 w-4 text-muted-foreground rotate-180 group-hover:translate-x-1 transition-transform" />
          </Link>
        </div>

        {/* Footer note */}
        <div className="rounded-lg border bg-muted/20 p-4 text-xs text-muted-foreground">
          <div className="flex items-start gap-2">
            <Globe className="h-4 w-4 mt-0.5 shrink-0" />
            <p className="leading-relaxed">
              Your bot token and chat ID are stored only in this browser&apos;s local storage. They are never logged or persisted on the server. The dashboard backend forwards each message directly to{" "}
              <code className="bg-muted px-1 rounded font-mono text-[11px]">api.telegram.org</code>{" "}
              using your token, then immediately forgets it.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────
// Subcomponents
// ─────────────────────────────────────────────────────────────────────

function Step({
  number,
  title,
  done,
  loading,
  error,
  disabled,
  children,
}: {
  number: number;
  title: string;
  done?: boolean;
  loading?: boolean;
  error?: boolean;
  disabled?: boolean;
  children: React.ReactNode;
}) {
  return (
    <div className={`flex gap-4 ${disabled ? "opacity-50" : ""}`}>
      <div className="shrink-0">
        <div
          className={`h-8 w-8 rounded-full flex items-center justify-center text-sm font-semibold border-2 transition-colors ${
            done
              ? "border-green-500 bg-green-500/10 text-green-600 dark:text-green-400"
              : error
              ? "border-red-500 bg-red-500/10 text-red-600 dark:text-red-400"
              : loading
              ? "border-sky-500 bg-sky-500/10 text-sky-600 dark:text-sky-400"
              : "border-border bg-muted text-muted-foreground"
          }`}
        >
          {done ? (
            <CheckCircle2 className="h-4 w-4" />
          ) : loading ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            number
          )}
        </div>
      </div>
      <div className="flex-1 min-w-0 space-y-2.5 pb-1">
        <h4 className="font-semibold text-sm">{title}</h4>
        {children}
      </div>
    </div>
  );
}

function StatCard({
  icon,
  label,
  value,
  tone,
}: {
  icon: React.ReactNode;
  label: string;
  value: number;
  tone: "green" | "red" | "muted";
}) {
  const colors = {
    green: "text-green-600 dark:text-green-400 bg-green-500/10 border-green-500/20",
    red: "text-red-600 dark:text-red-400 bg-red-500/10 border-red-500/20",
    muted: "text-muted-foreground bg-muted/40 border-border",
  };
  return (
    <div className={`rounded-lg border p-4 ${colors[tone]}`}>
      <div className="flex items-center gap-2">
        {icon}
        <p className="text-xs font-medium uppercase tracking-wider">{label}</p>
      </div>
      <p className="text-2xl font-bold mt-1.5">{value.toLocaleString()}</p>
    </div>
  );
}

function HistoryRow({ entry }: { entry: TelegramHistoryEntry }) {
  const isError = entry.status === "failed";
  const date = new Date(entry.timestamp);
  const timeAgo = formatDistanceToNow(date, { addSuffix: true });

  const KindIcon =
    entry.kind === "tweet"
      ? MessageCircle
      : entry.kind === "test"
      ? Sparkles
      : entry.kind === "batch"
      ? Send
      : Newspaper;

  return (
    <li className="px-4 sm:px-5 py-3 hover:bg-muted/30 transition-colors">
      <div className="flex items-start gap-3">
        <div
          className={`h-7 w-7 rounded-md flex items-center justify-center shrink-0 ${
            isError
              ? "bg-red-500/10 text-red-500"
              : "bg-green-500/10 text-green-500"
          }`}
        >
          {isError ? <XCircle className="h-3.5 w-3.5" /> : <KindIcon className="h-3.5 w-3.5" />}
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-medium leading-snug line-clamp-2 break-words">
            {entry.title}
          </p>
          <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 mt-1 text-[11px] text-muted-foreground">
            {entry.source && <span className="truncate max-w-[160px]">{entry.source}</span>}
            <span title={date.toLocaleString()}>{timeAgo}</span>
            {entry.chatId && <span className="font-mono">{entry.chatId}</span>}
            {entry.detail && (
              <span className={isError ? "text-red-500" : ""}>· {entry.detail}</span>
            )}
          </div>
        </div>
        {entry.url && (
          <a
            href={entry.url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-muted-foreground hover:text-primary shrink-0 mt-0.5"
            title="Open original"
          >
            <ExternalLink className="h-3.5 w-3.5" />
          </a>
        )}
      </div>
    </li>
  );
}
