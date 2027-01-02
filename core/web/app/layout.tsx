import type { Metadata } from "next";
import type { ReactNode } from "react";
import "@core/contract/fonts.css";
import "@core/contract/tokens.css";
import "./globals.css";

export const metadata: Metadata = { title: "AI Lecture Studio" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="vi">
      <body>{children}</body>
    </html>
  );
}
