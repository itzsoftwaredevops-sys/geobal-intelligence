import React from "react";
import "@testing-library/jest-dom/vitest";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { LocaleProvider } from "@geobal/localization";
import {
  AiStatusBanner,
  AppShell,
  ConfusionMatrixView,
  ErrorState,
  GeobalLogo,
  LanguageSwitcher,
  MobileTabShell,
  NdviDisclaimer,
  OfflineStaleBanner,
  SimulatedDataBanner,
  ThemeProvider,
  ThemeToggle
} from "../index";

function renderWithProviders(node: React.ReactElement) {
  return render(
    <ThemeProvider defaultTheme="light">
      <LocaleProvider defaultLocale="en">{node}</LocaleProvider>
    </ThemeProvider>
  );
}

describe("@geobal/ui scientific & accessibility components", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.lang = "en";
    document.documentElement.removeAttribute("data-theme");
    document.documentElement.classList.remove("dark");
  });

  it("renders all four CropVision AI status states honestly", () => {
    const onReview = vi.fn();
    const { rerender } = renderWithProviders(
      <AiStatusBanner status="NOT_TRAINED" onRequestReview={onReview} />
    );
    expect(screen.getByText(/Model status: NOT_TRAINED/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /agronomist/i }));
    expect(onReview).toHaveBeenCalledTimes(1);

    rerender(
      <ThemeProvider defaultTheme="light">
        <LocaleProvider defaultLocale="en">
          <AiStatusBanner status="MODEL_UNAVAILABLE" />
        </LocaleProvider>
      </ThemeProvider>
    );
    expect(screen.getByText(/Model status: MODEL_UNAVAILABLE/)).toBeInTheDocument();

    rerender(
      <ThemeProvider defaultTheme="light">
        <LocaleProvider defaultLocale="en">
          <AiStatusBanner status="UNCERTAIN_HUMAN_REVIEW_REQUIRED" />
        </LocaleProvider>
      </ThemeProvider>
    );
    expect(screen.getByText(/human review required/i)).toBeInTheDocument();

    rerender(
      <ThemeProvider defaultTheme="light">
        <LocaleProvider defaultLocale="en">
          <AiStatusBanner status="PREDICTED" modelVersion="cv-test-1" confidencePct={81} />
        </LocaleProvider>
      </ThemeProvider>
    );
    expect(screen.getByText(/not confirmed/i)).toBeInTheDocument();
    expect(screen.getByText(/81%/)).toBeInTheDocument();
  });

  it("renders SimulatedDataBanner, OfflineStaleBanner, and NdviDisclaimer", () => {
    renderWithProviders(
      <>
        <SimulatedDataBanner />
        <OfflineStaleBanner lastUpdated="2026-12-22 09:00 UTC" />
        <NdviDisclaimer />
      </>
    );
    expect(screen.getByText(/SIMULATED DEMO DATA/i)).toBeInTheDocument();
    expect(screen.getByText(/2026-12-22 09:00 UTC/)).toBeInTheDocument();
    expect(screen.getByText(/never independently confirm crop disease/i)).toBeInTheDocument();
  });

  it("toggles ErrorState requestId details and invokes retry", () => {
    const onRetry = vi.fn();
    renderWithProviders(
      <ErrorState
        message="Backend unreachable"
        requestId="req-0195-demo"
        onRetry={onRetry}
      />
    );
    expect(screen.queryByText("req-0195-demo")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Request ID/i }));
    expect(screen.getByText("req-0195-demo")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Retry/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("switches theme and locale cleanly", () => {
    renderWithProviders(
      <>
        <ThemeToggle />
        <LanguageSwitcher id="test-locale" />
      </>
    );
    const toggle = screen.getByRole("button", { name: /Dark/i });
    fireEvent.click(toggle);
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
    expect(document.documentElement.classList.contains("dark")).toBe(true);

    const select = screen.getByLabelText(/Language/i);
    fireEvent.change(select, { target: { value: "ha" } });
    expect(document.documentElement.lang).toBe("ha");
  });

  it("renders accessible AppShell skip link and MobileTabShell 48px touch tabs", () => {
    renderWithProviders(
      <AppShell
        appName="GEOBAL OPERATIONS"
        pageTitle="Overview"
        navItems={[{ href: "/", label: "Overview", icon: <span>•</span>, active: true }]}
        showSimulatedBanner
      >
        <ConfusionMatrixView data={null} />
      </AppShell>
    );
    expect(screen.getByRole("link", { name: /Skip to main content/i })).toHaveAttribute(
      "href",
      "#main-content"
    );
    expect(screen.getByText(/No evaluation runs recorded yet/i)).toBeInTheDocument();

    renderWithProviders(
      <MobileTabShell
        appName="GEOBAL FARMER"
        pageTitle="Home"
        tabs={[
          { href: "/", label: "Home", icon: <span>H</span>, active: true },
          { href: "/scan", label: "Scan", icon: <span>S</span>, elevated: true }
        ]}
      >
        <div>Body</div>
      </MobileTabShell>
    );
    expect(screen.getByRole("link", { name: "Scan" }).className).toContain("min-h-[48px]");
  });

  it("renders official GEOBAL icon asset with accessible fallback label (A1)", () => {
    const { rerender } = renderWithProviders(<GeobalLogo />);
    expect(screen.getByAltText("GEOBAL INTELLIGENCE")).toHaveAttribute(
      "src",
      "/brand/geobal-icon.webp"
    );

    rerender(
      <ThemeProvider defaultTheme="dark">
        <LocaleProvider defaultLocale="en">
          <GeobalLogo showWordmark variant="blend" subtitle="OPERATIONS" />
        </LocaleProvider>
      </ThemeProvider>
    );
    expect(screen.getByText("GEOBAL")).toBeInTheDocument();
    expect(screen.getByText("OPERATIONS")).toBeInTheDocument();
  });

  it("removes stale Phase 1 / Phase 5 prose and raw flags, blends circular logo, and expands MobileTabShell on desktop (A2)", () => {
    const { container } = renderWithProviders(
      <>
        <SimulatedDataBanner />
        <ConfusionMatrixView data={null} />
        <GeobalLogo variant="blend" />
        <MobileTabShell
          appName="GEOBAL FARMER"
          pageTitle="Home"
          tabs={[{ href: "/", label: "Home", icon: <span>H</span>, active: true }]}
        >
          <div>Desktop content</div>
        </MobileTabShell>
      </>
    );
    expect(container.querySelector("[data-is-simulated='true']")).toBeTruthy();
    expect(screen.getByText(/sample data for preview only/i)).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/Phase 1|Phase 5|is_simulated\s*=/i);
    expect(
      screen.getByText("No independent evaluation has been recorded. Results will appear after an eligible model is evaluated.")
    ).toBeInTheDocument();
    expect(container.querySelector(".rounded-full.mix-blend-screen")).toBeTruthy();
    expect(container.querySelector(".lg\\:max-w-6xl")).toBeTruthy();
    expect(screen.getByText("GEOBAL FARMER").className).not.toContain("truncate");
  });
});
