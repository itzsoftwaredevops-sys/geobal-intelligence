import React from "react";
import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { LocaleProvider } from "@geobal/localization";
import { ThemeProvider } from "@geobal/ui";
import { OfflineProvider } from "@/components/OfflineProvider";
import FarmerMorePage from "@/app/more/page";
import FarmerHomePage from "@/app/page";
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

  it("exposes explicit preview/signed-out state and disabled privacy controls (UX-08/P28-REC-04)", async () => {
    renderWithProviders(<FarmerMorePage />);
    expect(await screen.findByText("Preview only")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Export Account Data \(Sign In Required\)/i })).toBeDisabled();
    expect(screen.getByRole("button", { name: /Request Account Deletion \(Sign In Required\)/i })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Sign In" })).toBeDisabled();
  });

  it("recovers UI state cleanly across simulated offline toggle (E2E-07/P28-REC-05)", async () => {
    renderWithProviders(<FarmerMorePage />);
    fireEvent.click(screen.getByRole("button", { name: /Offline/i }));
    expect(await screen.findByText(/Offline — cached data/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sync Now" })).toBeDisabled();

    fireEvent.click(screen.getByRole("button", { name: /Go Online/i }));
    await waitFor(() => {
      expect(screen.queryByText(/Offline — cached data/i)).not.toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: "Sync Now" })).not.toBeDisabled();
  });

  it("keeps Demo controls collapsed by default on Farmer home while preserving Scan and clean copy (A2-03 / A2-08)", async () => {
    renderWithProviders(<FarmerHomePage />);
    expect(await screen.findByText(/SIMULATED DEMO DATA/i)).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/Phase 7|Phase 11|is_simulated\s*=/i);
    const toggle = screen.getByRole("button", { name: /Demo controls/i });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("button", { name: /Empty Baseline/i })).not.toBeInTheDocument();

    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("button", { name: /Empty Baseline/i })).toBeInTheDocument();
  });
});
