import type { Metadata } from "next";
import type { ReactNode } from "react";

import { HostFragmentScript } from "@/shared/api/host-fragment";
import { QueryProvider } from "@/shared/api/QueryProvider";

import "./globals.css";

export const metadata: Metadata = {
  title: "Из зала",
  description: "Голосования для встреч и лекций",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="ru">
      <head>
        <HostFragmentScript />
      </head>
      <body>
        <QueryProvider>{children}</QueryProvider>
      </body>
    </html>
  );
}
