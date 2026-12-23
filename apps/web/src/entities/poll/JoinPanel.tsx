"use client";

import { QRCodeSVG } from "qrcode.react";
import type { ReactNode } from "react";
import styles from "./poll.module.css";

function publicVoteUrl(url: string) {
  try {
    const parsed = new URL(url);
    if (
      (parsed.protocol === "https:" || parsed.protocol === "http:") &&
      !parsed.username &&
      !parsed.password &&
      !parsed.search &&
      !parsed.hash &&
      /^\/v\/[a-z\d_-]+\/?$/i.test(parsed.pathname)
    ) {
      return parsed;
    }
  } catch {
    return null;
  }
  return null;
}

export function JoinPanel({
  url,
  children,
}: {
  url: string;
  children?: ReactNode;
}) {
  const publicUrl = publicVoteUrl(url);
  if (!publicUrl) return null;
  return (
    <aside className={styles.join} aria-label="Ссылка для зала">
      <div className={styles.qr}>
        <QRCodeSVG
          value={publicUrl.href}
          size={240}
          level="M"
          bgColor="#ffffff"
          fgColor="#231b19"
          marginSize={4}
          title="QR-код для голосования"
        />
      </div>
      <a className={styles["join-link"]} href={publicUrl.href}>
        {publicUrl.host}
        {publicUrl.pathname}
      </a>
      {children}
    </aside>
  );
}
