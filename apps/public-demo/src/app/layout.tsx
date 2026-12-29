import type { Metadata, Viewport } from "next";
import { PublicLocaleProvider } from "@geobal/localization/public";
import "./globals.css";

export const metadata: Metadata = {
  title: "GEOBAL INTELLIGENCE — From a Leaf to a Landscape",
  description:
    "Follow a fictional maize observation from an example offline field report to expert review and privacy-safe regional summary. Synthetic demonstration only (CropVision NOT_TRAINED).",
  robots: {
    index: false,
    follow: false
  },
  openGraph: {
    type: "website",
    title: "GEOBAL INTELLIGENCE — From a Leaf to a Landscape",
    description:
      "Synthetic agricultural intelligence demonstration (CropVision NOT_TRAINED). No diagnosis, treatment advice, accounts, or saved reports.",
    siteName: "GEOBAL INTELLIGENCE"
  },
  twitter: {
    card: "summary_large_image",
    title: "GEOBAL INTELLIGENCE — From a Leaf to a Landscape",
    description:
      "Synthetic agricultural intelligence demonstration (CropVision NOT_TRAINED). No diagnosis, treatment advice, accounts, or saved reports."
  },
  icons: {
    icon: [
      { url: "/favicon-16x16.png", sizes: "16x16", type: "image/png" },
      { url: "/favicon-32x32.png", sizes: "32x32", type: "image/png" }
    ]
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
    <html lang="en" data-theme="dark">
      <body>
        <PublicLocaleProvider defaultLocale="en">{children}</PublicLocaleProvider>
      </body>
    </html>
  );
}
