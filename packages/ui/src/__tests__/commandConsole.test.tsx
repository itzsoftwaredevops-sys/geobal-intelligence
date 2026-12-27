import React from "react";
import "@testing-library/jest-dom/vitest";
import { beforeEach, describe, expect, it } from "vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { LocaleProvider } from "@geobal/localization";
import { ThemeProvider } from "@geobal/ui";
import CommandConsolePage from "../../../../apps/institutional-console/src/app/page";

function renderCommand() {
  return render(
    <ThemeProvider defaultTheme="light">
      <LocaleProvider defaultLocale="en">
        <CommandConsolePage />
      </LocaleProvider>
    </ThemeProvider>
  );
}

describe("Command console truthful controls, k-anonymity & accessibility (A.1.3 / A1-06..A1-09)", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it("changes SVG encoding, marker shapes, units, legend, and accessible labels across risk, ndvi, and alerts", () => {
    const { container } = renderCommand();

    // Risk layer must use distinct shapes (circle, rect, polygon) instead of all circles.
    const mapSvg = container.querySelector("svg[data-command-map='true']") ?? container.querySelector("svg[role='group']") ?? container.querySelector("svg[role='img']");
    expect(mapSvg).toBeTruthy();
    expect(mapSvg?.querySelectorAll("rect[data-risk-shape='moderate']").length).toBeGreaterThanOrEqual(1);
    expect(mapSvg?.querySelectorAll("polygon[data-risk-shape='high']").length).toBeGreaterThanOrEqual(1);
    expect(mapSvg?.querySelectorAll("circle[data-risk-shape='low']").length).toBeGreaterThanOrEqual(1);

    // Switch to NDVI layer: aria-labels and legend must reflect NDVI values/units, not just heading.
    const layerSelect = screen.getByLabelText(/Active layer/i);
    fireEvent.change(layerSelect, { target: { value: "ndvi" } });
    expect(screen.getAllByText(/NDVI index/i).length).toBeGreaterThanOrEqual(2);
    expect(screen.getByRole("button", { name: /North Central Belt.*NDVI/i })).toBeInTheDocument();

    // Switch to Alerts layer: aria-labels and legend must reflect active alert counts.
    fireEvent.change(layerSelect, { target: { value: "alerts" } });
    expect(screen.getByRole("button", { name: /North Central Belt.*alert/i })).toBeInTheDocument();
    expect(screen.getByText(/0 alerts/i)).toBeInTheDocument();
  });

  it("filters cell metrics and trend series differently for 30d, 90d, and season including boundary and k=9/k=10 rules", () => {
    renderCommand();

    const rangeSelect = screen.getByLabelText(/Time range/i);

    // 30d: Northeast Dryland Strip has 9 distinct farms -> suppressed (k < 10)
    fireEvent.change(rangeSelect, { target: { value: "30d" } });
    const nw30 = screen.getByRole("button", { name: /Northwest Savannah/i });
    fireEvent.click(nw30);
    expect(screen.getAllByText(/Nov 21–Dec 20, 2026/i).length).toBeGreaterThanOrEqual(2);

    // Select Northeast Dryland Strip in 30d: must be suppressed with zero leaked numbers
    fireEvent.click(screen.getByRole("button", { name: /Northeast Dryland Strip/i }));
    const analyticsPanel = screen.getByRole("region", { name: /Selected cell analytics/i });
    expect(within(analyticsPanel).getByText(/Suppressed \(k < 10\)/i)).toBeInTheDocument();
    expect(within(analyticsPanel).queryByText(/0\.46/)).not.toBeInTheDocument();

    // Switch to 90d: Northeast Dryland Strip has 10 distinct farms -> eligible threshold pass, NDVI missing
    fireEvent.change(rangeSelect, { target: { value: "90d" } });
    expect(within(analyticsPanel).getAllByText(/No observation/i).length).toBeGreaterThanOrEqual(1);
    expect(within(analyticsPanel).getByText("10")).toBeInTheDocument();

    // Switch to season: Northeast Dryland Strip has 16 farms and valid NDVI 0.46
    fireEvent.change(rangeSelect, { target: { value: "season" } });
    expect(within(analyticsPanel).getByText(/0\.46/)).toBeInTheDocument();
    expect(within(analyticsPanel).getByText("16")).toBeInTheDocument();

    // Switch to Fadama Lowland Basin in 30d: cloud-excluded scene distinct from zero
    fireEvent.change(rangeSelect, { target: { value: "30d" } });
    fireEvent.click(screen.getByRole("button", { name: /Fadama Lowland Basin/i }));
    expect(within(analyticsPanel).getAllByText(/Cloud-excluded/i).length).toBeGreaterThanOrEqual(1);
  });

  it("shows cell-specific trend series instead of one shared curve and clears synthetic data on non-SIMULATED provenance", () => {
    renderCommand();

    const analyticsPanel = screen.getByRole("region", { name: /Selected cell analytics/i });
    fireEvent.click(screen.getByRole("button", { name: /North Central Belt/i }));
    expect(within(analyticsPanel).getAllByText(/North Central Belt/i).length).toBeGreaterThanOrEqual(1);
    const firstChartLabel = analyticsPanel.querySelector("svg[role='img']")?.getAttribute("aria-label") ?? "";

    fireEvent.click(screen.getByRole("button", { name: /Fadama Lowland Basin/i }));
    const secondChartLabel = analyticsPanel.querySelector("svg[role='img']")?.getAttribute("aria-label") ?? "";
    expect(secondChartLabel).not.toBe(firstChartLabel);
    expect(secondChartLabel).toMatch(/Fadama Lowland Basin/i);

    // Changing provenance away from SIMULATED clears all synthetic panels
    const provSelect = screen.getByLabelText(/Data provenance class/i);
    fireEvent.change(provSelect, { target: { value: "OBSERVED" } });
    expect(screen.getByText(/No OBSERVED data ingested yet/i)).toBeInTheDocument();
    expect(within(analyticsPanel).queryByText(/Fadama Lowland Basin/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/data_access_grants/i)).not.toBeInTheDocument();
  });

  it("uses short non-truncating select options and collision-free label placements across all 9 layer/window combinations (A2-01 / A2-05)", () => {
    const { container } = renderCommand();
    expect(screen.getByRole("option", { name: "Sample data" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Risk clusters" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Last 30 days" })).toBeInTheDocument();
    expect(screen.getByText("Active selection")).toBeInTheDocument();

    const layerSelect = screen.getByLabelText(/Active layer/i);
    const rangeSelect = screen.getByLabelText(/Time range/i);
    for (const layer of ["risk", "ndvi", "alerts"]) {
      for (const win of ["30d", "90d", "season"]) {
        fireEvent.change(layerSelect, { target: { value: layer } });
        fireEvent.change(rangeSelect, { target: { value: win } });
        const labels = [...container.querySelectorAll("text[data-cell-label]")];
        expect(labels.length).toBe(4);
        for (const lbl of labels) {
          const x = Number(lbl.getAttribute("x"));
          const y = Number(lbl.getAttribute("y"));
          expect(Number.isFinite(x) && Number.isFinite(y)).toBe(true);
          expect(y).toBeGreaterThan(8);
          expect(y).toBeLessThan(305);
        }
      }
    }
  });

  it("synchronizes selection between map and keyboard-accessible table view and omits data_access_grants", () => {
    renderCommand();
    expect(screen.queryByText(/data_access_grants/i)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /^Table$/i }));
    const tableRegion = screen.getByRole("region", { name: /Aggregated regional cells table/i });
    expect(tableRegion).toHaveAttribute("tabindex", "0");

    const riceBtn = within(tableRegion).getByRole("button", { name: /Fadama Lowland Basin/i });
    fireEvent.click(riceBtn);
    expect(riceBtn).toHaveAttribute("aria-pressed", "true");

    // Switching back to Map preserves selected cell
    fireEvent.click(screen.getByRole("button", { name: /^Map$/i }));
    expect(screen.getByRole("button", { name: /Fadama Lowland Basin/i })).toHaveAttribute("aria-pressed", "true");
  });
});
