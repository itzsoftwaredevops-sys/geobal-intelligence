import React from "react";
import "@testing-library/jest-dom/vitest";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { LocaleProvider } from "@geobal/localization";
import { ThemeProvider } from "@geobal/ui";
import { DiscoverExperience } from "@/components/DiscoverExperience";

function renderDiscover(defaultLocale: "en" | "ha" | "yo" | "ig" | "fr" = "en") {
  return render(
    <ThemeProvider defaultTheme="dark">
      <LocaleProvider defaultLocale={defaultLocale}>
        <DiscoverExperience />
      </LocaleProvider>
    </ThemeProvider>
  );
}

describe("/discover public landing page, keyboard UX, localization & isolation (A.1 / A1-01..A1-05)", () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.sessionStorage.clear();
  });

  it("renders hero identity, consistent CTA, NOT_TRAINED disclosure, and official brand assets", () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    renderDiscover();

    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(/From a leaf/i);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(/to a landscape\./i);
    expect(screen.getAllByRole("link", { name: "Explore demo" }).length).toBe(2);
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

  it("supports pointer & keyboard Field/Review/Region/Back/Next/Reset with unified SYN-MZ-014 case and zero side effects", () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    renderDiscover();

    expect(screen.getByText(/Saved locally on device/i)).toBeInTheDocument();
    expect(screen.getAllByText(/Case SYN-MZ-014/i).length).toBeGreaterThanOrEqual(1);

    const fieldBtn = screen.getByRole("button", { name: "Field" });
    fireEvent.keyDown(fieldBtn, { key: "ArrowRight" });
    expect(screen.getByText(/Awaiting human adjudication/i)).toBeInTheDocument();
    expect(screen.getByText(/non-interactive/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Confirm" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Review" })).toHaveAttribute("aria-pressed", "true");

    fireEvent.keyDown(screen.getByRole("button", { name: "Review" }), { key: "End" });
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

  it("supports WAI-ARIA vertical workspace tabs (arrows, Home, End, aria-controls) and Escape menu close", () => {
    renderDiscover();

    const tablist = screen.getByRole("tablist", { name: "GEOBAL workspaces" });
    expect(tablist).toHaveAttribute("aria-orientation", "vertical");

    const farmerTab = screen.getByRole("tab", { name: /Farmer/i });
    expect(farmerTab).toHaveAttribute("aria-controls", "ws-panel-farmer");
    expect(screen.getByRole("tabpanel")).toHaveAttribute("id", "ws-panel-farmer");
    expect(screen.getByRole("tabpanel")).toHaveTextContent("GEOBAL FARMER");

    fireEvent.keyDown(farmerTab, { key: "ArrowDown" });
    expect(screen.getByRole("tabpanel")).toHaveAttribute("id", "ws-panel-operations");
    expect(screen.getByRole("tabpanel")).toHaveTextContent("GEOBAL OPERATIONS");
    expect(screen.getByRole("tab", { name: /Operations/i })).toHaveFocus();

    fireEvent.keyDown(screen.getByRole("tab", { name: /Operations/i }), { key: "End" });
    expect(screen.getByRole("tabpanel")).toHaveAttribute("id", "ws-panel-research");
    expect(screen.getByRole("tabpanel")).toHaveTextContent("GEOBAL RESEARCH");

    fireEvent.keyDown(screen.getByRole("tab", { name: /Research/i }), { key: "Home" });
    expect(screen.getByRole("tabpanel")).toHaveAttribute("id", "ws-panel-farmer");
    expect(screen.getByRole("tabpanel")).toHaveTextContent("GEOBAL FARMER");

    const menuBtn = screen.getByRole("button", { name: "Menu" });
    fireEvent.click(menuBtn);
    expect(menuBtn).toHaveAttribute("aria-expanded", "true");
    fireEvent.keyDown(window, { key: "Escape" });
    expect(menuBtn).toHaveAttribute("aria-expanded", "false");
    expect(menuBtn).toHaveFocus();
  });

  it("propagates locale changes through hero, demo stages, engines, alt text, and footer", () => {
    renderDiscover("fr");
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(/D'une feuille/i);
    expect(screen.getByText(/Enregistré localement/i)).toBeInTheDocument();
    expect(screen.getByText(/Huit moteurs d'intelligence/i)).toBeInTheDocument();
    expect(screen.getByAltText(/Illustration sculpturale de parcelles agricoles/i)).toBeInTheDocument();
    expect(screen.getByText(/Haut de page/i)).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Langue"), { target: { value: "ha" } });
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(/Daga ganye ɗaya/i);
    expect(screen.getByText(/An adana a kan na'ura/i)).toBeInTheDocument();
    expect(screen.getByText(/Injina takwas na basira/i)).toBeInTheDocument();
  });
});
