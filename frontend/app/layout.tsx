import type { Metadata } from "next";
import { Auth0Provider } from "@auth0/nextjs-auth0/client";
import "./globals.css";

export const metadata: Metadata = {
  title: "MCP Server — Personal Context & Safety Gateway",
  description: "Dynamic context retrieval, Gemini 4 inference, and Human-in-the-Loop safety review.",
  icons: {
    icon: "/icon.svg",
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="bg-slate-50 text-slate-900 antialiased font-sans">
        <Auth0Provider>{children}</Auth0Provider>
      </body>
    </html>
  );
}
