import type { Metadata } from "next";
import type { ReactNode } from "react";

import { HostFragmentScript } from "@/shared/api/host-fragment";
import { QueryProvider } from "@/shared/api/QueryProvider";
import { APP_TITLE } from "@/shared/app-title";

import { ThemeScript } from "@/shared/theme/ThemeScript";

import "./globals.css";

export const metadata: Metadata = {
  title: APP_TITLE,
  description: "Голосования для встреч и лекций",
  icons: { icon: "/voteax-emblem.png" },
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="ru" suppressHydrationWarning>
      <head>
        <HostFragmentScript />
        <ThemeScript />
      </head>
      <body>
        <QueryProvider>{children}</QueryProvider>
      </body>
    </html>
  );
}
