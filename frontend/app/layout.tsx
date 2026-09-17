import type { Metadata } from "next";
import Script from "next/script";
import "./globals.css";

export const metadata: Metadata = {
  title: "MCP Server — Safety Review Dashboard",
  description: "Model Context Protocol server review and administration dashboard",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>
        {/*
          Runtime API override (FRAG-5): public/runtime-config.js is served
          statically and can be replaced in a running container to change the
          backend URL without rebuilding the image.
        */}
        <Script src="/runtime-config.js" strategy="beforeInteractive" />
        {children}
      </body>
    </html>
  );
}