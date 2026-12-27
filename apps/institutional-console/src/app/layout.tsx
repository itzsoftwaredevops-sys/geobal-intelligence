import type { Metadata } from "next";
import { LocaleProvider } from "@geobal/localization";
import { ThemeProvider } from "@geobal/ui";
import "./globals.css";

export const metadata: Metadata = {
  title: "GEOBAL COMMAND — Geospatial Food Security Console",
  description: "Regional agricultural intelligence console with privacy-preserving aggregation.",
  icons: {
    icon: [{ url: "/favicon-32x32.png", sizes: "32x32", type: "image/png" }]
  }
};

export default function RootLayout({
  children
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <ThemeProvider defaultTheme="dark">
          <LocaleProvider defaultLocale="en">{children}</LocaleProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
