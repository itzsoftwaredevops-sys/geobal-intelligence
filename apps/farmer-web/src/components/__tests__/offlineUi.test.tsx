import React from "react";
import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { LocaleProvider } from "@geobal/localization";
import { ThemeProvider } from "@geobal/ui";
import { OfflineProvider } from "@/components/OfflineProvider";
import FarmerMorePage from "@/app/more/page";
import FarmerScanPage from "@/app/scan/page";

vi.mock("next/navigation", () => ({
  usePathname: () => "/more"
}));

function renderWithProviders(ui: React.ReactElement) {
  return render(
    <ThemeProvider defaultTheme="light">
      <LocaleProvider defaultLocale="en">
        <OfflineProvider>{ui}</OfflineProvider>
      </LocaleProvider>
    </ThemeProvider>
  );
}

describe("GEOBAL FARMER offline PWA UI", () => {
  it("shows stale offline banner and supports manual conflict resolution", async () => {
    renderWithProviders(<FarmerMorePage />);

    // Toggle offline mode -> stale warning appears.
    fireEvent.click(screen.getByRole("button", { name: /Offline/i }));
    expect(await screen.findByText(/Offline — cached data/i)).toBeInTheDocument();

    // Inject simulated conflict -> resolve with Keep Server.
    fireEvent.click(screen.getByRole("button", { name: "Simulate Conflict" }));
    expect(await screen.findByText(/SIMULATED conflict:/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Keep Server" }));

    await waitFor(() => {
      expect(screen.getByText("SYNCED")).toBeInTheDocument();
    });
  });

  it("renders honest NOT_TRAINED on-device ONNX gate on scan page", async () => {
    renderWithProviders(<FarmerScanPage />);
    expect(await screen.findByText("On-Device ONNX Gate")).toBeInTheDocument();
    expect(screen.getAllByText("NOT_TRAINED").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/On-device inference stays strictly disabled/i)).toBeInTheDocument();
  });
});
