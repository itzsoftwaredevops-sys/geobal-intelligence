import type { Metadata } from "next";
import { DiscoverExperience } from "@/components/DiscoverExperience";

export const metadata: Metadata = {
  title: "GEOBAL INTELLIGENCE — From a Leaf to a Landscape",
  description:
    "Follow crop observations from the field to expert review and regional food security maps. Illustrative preview using synthetic data only (CropVision NOT_TRAINED).",
  openGraph: {
    title: "GEOBAL INTELLIGENCE — From a Leaf to a Landscape",
    description:
      "Agricultural intelligence network connecting field observations, expert review, and privacy-preserving regional maps.",
    images: [{ url: "/brand/geobal-cover-banner.jpg", width: 2048, height: 1152 }]
  }
};

export default function DiscoverPage() {
  return <DiscoverExperience />;
}
