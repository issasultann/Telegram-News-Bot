"use client";

import { useState, useEffect, useCallback } from "react";
import { DashboardSettings, DEFAULT_SETTINGS } from "@/lib/settings";

const STORAGE_KEY = "news-dashboard-settings";

export function useSettings() {
  const [settings, setSettings] = useState<DashboardSettings>(DEFAULT_SETTINGS);
  const [isLoaded, setIsLoaded] = useState(false);

  useEffect(() => {
    const loadFromStorage = () => {
      try {
        const stored = localStorage.getItem(STORAGE_KEY);
        if (stored) {
          const parsed = JSON.parse(stored);
          // Migrate: if language is still default "English", upgrade to Persian (Farsi)
          if (parsed.translationTargetLanguage === "English") {
            parsed.translationTargetLanguage = "Persian (Farsi)";
          }
          // Migrate: upgrade to faster model if still on old default
          if (parsed.translationModel === "llama-3.3-70b-versatile") {
            parsed.translationModel = "llama-3.1-8b-instant";
          }
          // Migrate: set default AI prompt if empty
          if (!parsed.aiCustomPrompt?.trim()) {
            parsed.aiCustomPrompt = DEFAULT_SETTINGS.aiCustomPrompt;
          }
          const merged = { ...DEFAULT_SETTINGS, ...parsed };
          setSettings(merged);
        }
      } catch {
        // ignore
      }
    };

    loadFromStorage();
    setIsLoaded(true);

    // Cross-tab and same-tab cross-page sync
    const onStorage = (e: StorageEvent) => {
      if (e.key === STORAGE_KEY) loadFromStorage();
    };
    const onCustom = () => loadFromStorage();
    window.addEventListener("storage", onStorage);
    window.addEventListener("dashboard-settings-updated", onCustom);
    return () => {
      window.removeEventListener("storage", onStorage);
      window.removeEventListener("dashboard-settings-updated", onCustom);
    };
  }, []);

  const saveSettings = useCallback((next: DashboardSettings) => {
    setSettings(next);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      // Notify other useSettings instances in the same tab
      window.dispatchEvent(new CustomEvent("dashboard-settings-updated"));
    } catch {
      // ignore
    }
  }, []);

  const resetSettings = useCallback(() => {
    setSettings(DEFAULT_SETTINGS);
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch {
      // ignore
    }
  }, []);

  return { settings, saveSettings, resetSettings, isLoaded };
}
