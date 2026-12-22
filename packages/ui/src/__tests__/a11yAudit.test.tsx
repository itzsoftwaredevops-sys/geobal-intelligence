import React from "react";
import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { LocaleProvider } from "@geobal/localization";
import {
  AiStatusBanner,
  AppShell,
  ErrorState,
  Input,
  MobileTabShell,
  Modal,
  OfflineStaleBanner,
  Select,
  ThemeProvider
} from "@geobal/ui";

function wrap(ui: React.ReactElement) {
  return render(
    <ThemeProvider defaultTheme="light">
      <LocaleProvider defaultLocale="en">{ui}</LocaleProvider>
    </ThemeProvider>
  );
}

describe("Phase 14 WCAG 2.1 AA accessibility audit", () => {
  it("renders landmark roles, skip link, and aria-current on MobileTabShell", () => {
    wrap(
      <MobileTabShell
        appName="GEOBAL FARMER"
        pageTitle="Home"
        syncStatus="SYNCED"
        tabs={[
          { href: "/", label: "Home", icon: <span>H</span>, active: true },
          { href: "/scan", label: "Scan", icon: <span>S</span>, active: false }
        ]}
        renderLink={(tab, className, content) => (
          <a href={tab.href} className={className} aria-current={tab.active ? "page" : undefined}>
            {content}
          </a>
        )}
      >
        <p>Dashboard body</p>
      </MobileTabShell>
    );
    expect(screen.getByRole("link", { name: /Skip to main content/i })).toHaveAttribute(
      "href",
      "#main-content"
    );
    expect(screen.getByRole("main")).toHaveAttribute("id", "main-content");
    expect(screen.getByRole("banner")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Home" })).toHaveAttribute("aria-current", "page");
  });

  it("renders AppShell landmarks and accessible form/dialog controls", () => {
    wrap(
      <AppShell
        appName="GEOBAL OPERATIONS"
        pageTitle="Surveillance"
        navItems={[{ href: "/", label: "Overview", icon: <span>O</span>, active: true }]}
        renderLink={(item, className, content) => (
          <a href={item.href} className={className} aria-current={item.active ? "page" : undefined}>
            {content}
          </a>
        )}
      >
        <Input label="Field name" defaultValue="" />
        <Select
          label="Crop type"
          options={[{ value: "maize", label: "Maize" }]}
          defaultValue="maize"
        />
        <AiStatusBanner status="NOT_TRAINED" />
        <OfflineStaleBanner lastUpdated="2026-12-22 08:00 UTC" />
        <ErrorState message="Sample API outage" />
        <Modal open title="Review Case" onClose={() => undefined}>
          <p>Confirm details</p>
        </Modal>
      </AppShell>
    );

    expect(screen.getByLabelText("Field name")).toBeInTheDocument();
    expect(screen.getByLabelText("Crop type")).toBeInTheDocument();
    expect(screen.getByRole("dialog")).toHaveAttribute("aria-modal", "true");
    expect(screen.getAllByRole("status").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByRole("alert").length).toBeGreaterThanOrEqual(1);
  });
});
