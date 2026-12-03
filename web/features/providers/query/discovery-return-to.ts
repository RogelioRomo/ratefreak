import { parseDiscovery } from "./filters";
import { providerTypes } from "./identity";
import type { ProviderCapability, ProviderName } from "../interfaces/provider";

const capabilities: ProviderCapability[] = Object.entries(providerTypes).map(([name, types]) => ({
  name: name as ProviderName, enabled: true, supportedTypes: [...types], attribution: "", attributionUrl: "",
}));

/** Validate local discovery continuations without contacting a provider before login. */
export function safeDiscoveryReturnTo(value: string): string | null {
  const base = "/catalog/discover";
  if (value === base) return base;
  if (!value.startsWith(`${base}?`) || value.includes("#")) return null;
  const raw = value.slice(base.length + 1);
  const params = new URLSearchParams(raw);
  if (!raw || params.toString() !== raw || params.has("page") && !/^[1-9]\d{0,2}$/.test(params.get("page")!)) return null;
  return parseDiscovery(params, capabilities).error ? null : value;
}
