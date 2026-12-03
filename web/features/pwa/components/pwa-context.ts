"use client";

import { createContext } from "react";
import type { PwaContextValue } from "../interfaces/pwa-context-value";

export const PwaContext = createContext<PwaContextValue | null>(null);
