import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "PDY Movie Studio",
  description: "AI-powered animated film production studio.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
