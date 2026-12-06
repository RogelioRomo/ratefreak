import { Suspense } from "react";
import { LoadingState } from "@/components/ui/loading-state";
import { SetupShell } from "@/features/setup/components/setup-shell";
import type { Metadata, Viewport } from "next";
import { PwaProvider } from "@/features/pwa/components/pwa-provider";
import type { ChildrenProps } from "@/shared/interfaces/children-props";
import { InstallationBoundary } from "@/features/setup/components/installation-boundary";
import { DemoBoundary } from "@/features/demo/demo-boundary";
import { Providers } from "./providers";
import { AppShell } from "@/components/layout/app-shell";
import { SessionProvider } from "@/features/auth/components/session-provider";
import { THEME_BOOTSTRAP } from "@/shared/theme/theme-bootstrap";
import "./globals.css";

export const metadata: Metadata = {
  title: "RateFreak",
  description: "Your home for movies, TV, music, games, and the collections you create.",
  applicationName: "RateFreak",
  appleWebApp: { capable: true, title: "RateFreak", statusBarStyle: "default" },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: "#1c1b19",
};

export default function RootLayout({ children }: ChildrenProps) {
  return (
    <html lang="en" data-theme="dark" suppressHydrationWarning>
      <head><script dangerouslySetInnerHTML={{ __html: THEME_BOOTSTRAP }} /></head>
      <body><PwaProvider><Providers><Suspense fallback={<SetupShell><LoadingState label="Checking installation…" /></SetupShell>}><DemoBoundary><InstallationBoundary><SessionProvider><AppShell>{children}</AppShell></SessionProvider></InstallationBoundary></DemoBoundary></Suspense></Providers></PwaProvider></body>
    </html>
  );
}
