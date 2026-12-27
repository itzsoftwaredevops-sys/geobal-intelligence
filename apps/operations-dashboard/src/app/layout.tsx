import type { Metadata } from "next";
import { LocaleProvider } from "@geobal/localization";
import { ThemeProvider } from "@geobal/ui";
import "./globals.css";

export const metadata: Metadata = {
  title: "GEOBAL OPERATIONS — Cooperative & Agronomist Dashboard",
  description: "Surveillance, expert verification, climate, and satellite monitoring workspace.",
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
        <ThemeProvider defaultTheme="light">
          <LocaleProvider defaultLocale="en">{children}</LocaleProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
