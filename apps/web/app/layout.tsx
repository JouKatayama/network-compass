import type { Metadata } from "next";
import type { ReactNode } from "react";

import "./globals.css";
import "./shell.css";
import "./tci.css";
import "./privacy.css";
import "./continuity.css";
import "./dfi.css";
import "./growth.css";
import "./journal.css";
import "./collaboration.css";
import "./team-design.css";
import "./recommendations.css";
import "./work-hub.css";
import { SyntheticModeBanner } from "../features/shared/synthetic-banner";
import { AppProviders } from "./providers";

export const metadata: Metadata = {
  description: "人とのつながりを思い出し、育てるためのNetwork Compass",
  title: "Network Compass",
};

export default function RootLayout({
  children,
}: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="ja">
      <body>
        <noscript>
          <div
            style={{
              background: "#dc2626",
              color: "#fff",
              padding: "1rem",
              fontFamily: "sans-serif",
              position: "fixed",
              top: 0,
              left: 0,
              right: 0,
              zIndex: 9999,
            }}
          >
            ⚠️
            JavaScriptが無効です。ブラウザのJavaScript設定を有効にしてください。
          </div>
        </noscript>
        <AppProviders>
          <SyntheticModeBanner />
          {children}
        </AppProviders>
      </body>
    </html>
  );
}
