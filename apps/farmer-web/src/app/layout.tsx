import type { Metadata, Viewport } from "next";
import { LocaleProvider } from "@geobal/localization";
import { ThemeProvider } from "@geobal/ui";
import { OfflineProvider } from "@/components/OfflineProvider";
import "./globals.css";

export const metadata: Metadata = {
  title: "GEOBAL FARMER — Agricultural Intelligence Companion",
  description: "Intelligence for Every Farm. Security for Every Harvest.",
  manifest: "/manifest.json"
};

export const viewport: Viewport = {
  themeColor: "#10291F",
  width: "device-width",
  initialScale: 1
};

export default function RootLayout({
  children
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <ThemeProvider defaultTheme="light">
          <LocaleProvider defaultLocale="en">
            <OfflineProvider>{children}</OfflineProvider>
          </LocaleProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
