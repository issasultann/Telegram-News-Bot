/**
 * Client-side helpers for the Telegram publisher endpoints.
 * Calls /api/telegram/* on the Next.js server which proxies to the Python backend.
 */
import { Article, Tweet } from "./types";

export interface TelegramVerifyResult {
  ok: boolean;
  bot?: { id: number; username?: string; first_name?: string };
  error?: string;
}

export interface TelegramSendResult {
  ok: boolean;
  result?: { messageId?: number };
  error?: string;
}

export interface TelegramChat {
  id: number;
  type: string;
  title?: string;
  username?: string;
  first_name?: string;
  member_count?: number;
  description?: string;
}

export interface TelegramChatResult {
  ok: boolean;
  chat?: TelegramChat;
  error?: string;
}

export interface TelegramBatchResult {
  ok: boolean;
  sent?: number;
  failed?: number;
  errors?: { index: number; error: string }[];
  error?: string;
}

async function postJson<T>(url: string, body: unknown): Promise<T> {
  const r = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return (await r.json()) as T;
}

export async function verifyBotToken(botToken: string): Promise<TelegramVerifyResult> {
  if (!botToken.trim()) return { ok: false, error: "bot token is empty" };
  return postJson<TelegramVerifyResult>("/api/telegram/me", { botToken });
}

export async function getChat(
  botToken: string,
  chatId: string
): Promise<TelegramChatResult> {
  if (!botToken.trim() || !chatId.trim()) {
    return { ok: false, error: "bot token and chat id are required" };
  }
  return postJson<TelegramChatResult>("/api/telegram/get-chat", {
    botToken,
    chatId,
  });
}

export async function sendTestMessage(
  botToken: string,
  chatId: string
): Promise<TelegramSendResult> {
  if (!botToken.trim() || !chatId.trim()) {
    return { ok: false, error: "bot token and chat id are required" };
  }
  return postJson<TelegramSendResult>("/api/telegram/send-test", {
    botToken,
    chatId,
  });
}

export async function sendArticleToTelegram(
  botToken: string,
  chatId: string,
  article: Article
): Promise<TelegramSendResult> {
  return postJson<TelegramSendResult>("/api/telegram/send", {
    botToken,
    chatId,
    kind: "article",
    item: article,
  });
}

export async function sendTweetToTelegram(
  botToken: string,
  chatId: string,
  tweet: Tweet
): Promise<TelegramSendResult> {
  return postJson<TelegramSendResult>("/api/telegram/send", {
    botToken,
    chatId,
    kind: "tweet",
    item: tweet,
  });
}

export async function sendBatchToTelegram(
  botToken: string,
  chatId: string,
  items: Article[] | Tweet[],
  kind: "article" | "tweet"
): Promise<TelegramBatchResult> {
  return postJson<TelegramBatchResult>("/api/telegram/send-batch", {
    botToken,
    chatId,
    kind,
    items,
  });
}
