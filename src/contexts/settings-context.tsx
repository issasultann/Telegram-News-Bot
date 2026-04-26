"use client";

import { createContext, useContext } from "react";
import { DashboardSettings, DEFAULT_SETTINGS } from "@/lib/settings";

export const SettingsContext = createContext<DashboardSettings>(DEFAULT_SETTINGS);

export function useSettingsContext(): DashboardSettings {
  return useContext(SettingsContext);
}
