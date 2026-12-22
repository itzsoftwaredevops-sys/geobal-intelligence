import type { Metadata } from "next";
import { LocaleProvider } from "@geobal/localization";
import { ThemeProvider } from "@geobal/ui";
import "./globals.css";

export const metadata: Metadata = {
  title: "GEOBAL RESEARCH — ML Registry & Scientific Evaluation",
  description: "Dataset provenance, experiment tracking, model evaluation, and deployment gates."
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
