import type { Metadata, Viewport } from "next";
import { LocaleProvider } from "@geobal/localization";
import { ThemeProvider } from "@geobal/ui";
import { FarmerProviders } from "@/components/FarmerProviders";
import "./globals.css";

export const metadata: Metadata = {
  title: "GEOBAL FARMER — Agricultural Intelligence Companion",
  description: "Intelligence for Every Farm. Security for Every Harvest.",
  manifest: "/manifest.json",
  icons: {
    icon: [
      { url: "/favicon-16x16.png", sizes: "16x16", type: "image/png" },
      { url: "/favicon-32x32.png", sizes: "32x32", type: "image/png" }
    ],
    apple: "/icons/geobal-icon-192.png"
  }
};

export const viewport: Viewport = {
  themeColor: "#051916",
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
            <FarmerProviders>{children}</FarmerProviders>
          </LocaleProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
