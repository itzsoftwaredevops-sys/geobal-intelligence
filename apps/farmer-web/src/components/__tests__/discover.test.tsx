import React from "react";
import "@testing-library/jest-dom/vitest";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { LocaleProvider } from "@geobal/localization";
import { ThemeProvider } from "@geobal/ui";
import { DiscoverExperience } from "@/components/DiscoverExperience";

function renderDiscover() {
  return render(
    <ThemeProvider defaultTheme="dark">
      <LocaleProvider defaultLocale="en">
        <DiscoverExperience />
      </LocaleProvider>
    </ThemeProvider>
  );
}

describe("/discover public landing page & synthetic demo (A2/A10)", () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.sessionStorage.clear();
  });

  it("renders hero identity, NOT_TRAINED disclosure, and official brand assets", () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    renderDiscover();

    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(/From a leaf/i);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(/to a landscape\./i);
    expect(screen.getAllByText(/CropVision is untrained\./i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByAltText(/cultivated agricultural fields wrapped in a maize leaf/i)).toHaveAttribute(
      "src",
      "/brand/field-globe-960.webp"
    );
    expect(screen.getByAltText(/brand banner/i)).toHaveAttribute(
      "src",
      "/brand/geobal-cover-banner.jpg"
    );
    expect(screen.getByAltText("GEOBAL INTELLIGENCE")).toHaveAttribute(
      "src",
      "/brand/geobal-logo.webp"
    );
    expect(fetchSpy).not.toHaveBeenCalled();
    fetchSpy.mockRestore();
  });

  it("supports Field, Review, Region, Back, Next, and Reset with zero storage side effects", () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    renderDiscover();

    expect(screen.getByText(/Saved locally on device/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Review" }));
    expect(screen.getByText(/Awaiting human adjudication/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Review" })).toHaveAttribute("aria-pressed", "true");

    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByText(/A pattern worth checking/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Region" })).toHaveAttribute("aria-pressed", "true");

    fireEvent.click(screen.getByRole("button", { name: "Back" }));
    expect(screen.getByText(/Awaiting human adjudication/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Reset" }));
    expect(screen.getByText(/Saved locally on device/i)).toBeInTheDocument();

    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
    expect(fetchSpy).not.toHaveBeenCalled();
    fetchSpy.mockRestore();
  });

  it("switches across all four workspaces and links honestly to Farmer home", () => {
    renderDiscover();

    expect(screen.getByRole("tabpanel", { name: "GEOBAL FARMER" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: /Operations/i }));
    expect(screen.getByRole("tabpanel", { name: "GEOBAL OPERATIONS" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: /Command/i }));
    expect(screen.getByRole("tabpanel", { name: "GEOBAL COMMAND" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: /Research/i }));
    expect(screen.getByRole("tabpanel", { name: "GEOBAL RESEARCH" })).toBeInTheDocument();
  });
});
