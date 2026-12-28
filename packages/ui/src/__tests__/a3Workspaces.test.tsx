import React from "react";
import "@testing-library/jest-dom/vitest";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import {
  DICTIONARIES,
  LocaleProvider,
  SUPPORTED_LOCALES,
  TRANSLATION_REVIEW_STATUS
} from "@geobal/localization";
import { ThemeProvider } from "@geobal/ui";
import OperationsOverviewPage from "../../../../apps/operations-dashboard/src/app/page";
import ResearchDatasetsPage from "../../../../apps/research-workspace/src/app/datasets/page";

vi.mock("next/navigation", () => ({
  usePathname: () => "/"
}));

function renderWithProviders(ui: React.ReactElement, locale: "en" | "fr" | "ha" | "ig" | "yo" = "en") {
  return render(
    <ThemeProvider defaultTheme="light">
      <LocaleProvider defaultLocale={locale}>{ui}</LocaleProvider>
    </ThemeProvider>
  );
}

describe("Milestone A.3 workspace refinements (A3-03, A3-04, A3-05, A3-06)", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it("uses plain-language org scope and Operations sign-in copy, and collapses Demo controls with Escape focus return (A3-03 / A3-06)", () => {
    renderWithProviders(<OperationsOverviewPage />);

    expect(
      screen.getByText("Your role determines what you can access in this organization.")
    ).toBeInTheDocument();
    expect(screen.getByText("Operations sign-in")).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/Phase 3|RBAC/i);

    const toggle = screen.getByRole("button", { name: /Demo controls/i });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(toggle).toHaveAttribute("aria-controls", "ops-demo-controls");
    expect(screen.queryByRole("button", { name: /^Empty$/i })).not.toBeInTheDocument();

    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    fireEvent.click(screen.getByRole("button", { name: /^Error$/i }));
    expect(screen.getByText(/review-queue/i)).toBeInTheDocument();

    fireEvent.keyDown(window, { key: "Escape" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(toggle).toHaveFocus();
  });

  it("humanizes Research dataset licensing codes while preserving raw attributes and zero downloads (A3-04)", () => {
    const { container } = renderWithProviders(<ResearchDatasetsPage />);

    expect(
      screen.getAllByText("License verification and approval pending").length
    ).toBeGreaterThanOrEqual(3);
    expect(screen.getAllByText("Not yet collected").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText(/0 B/).length).toBeGreaterThanOrEqual(1);
    expect(
      container.querySelectorAll("[data-license-status='PENDING_LICENSE_VERIFICATION_AND_APPROVAL']").length
    ).toBeGreaterThanOrEqual(3);
    expect(
      container.querySelectorAll("[data-license-status='NOT_YET_COLLECTED']").length
    ).toBeGreaterThanOrEqual(1);
  });

  it("provides localized A.3 strings across all 5 locales while retaining draft review flags (A3-05)", () => {
    for (const locale of SUPPORTED_LOCALES) {
      const d = DICTIONARIES[locale];
      expect(d.operations.orgScopeNote.trim().length).toBeGreaterThan(10);
      expect(d.operations.orgScopeNote).not.toMatch(/Phase 3|RBAC/i);
      expect(d.operations.signInTitle.trim().length).toBeGreaterThan(3);
      expect(d.research.licensePending.trim().length).toBeGreaterThan(8);
      expect(d.research.licenseNotCollected.trim().length).toBeGreaterThan(5);
      expect(d.research.licenseUnknown.trim().length).toBeGreaterThan(8);
      expect(d.command.narrowCellsHeading.trim().length).toBeGreaterThan(8);
    }
    expect(TRANSLATION_REVIEW_STATUS.en).toBe("AUTHORED_PRIMARY");
    expect(TRANSLATION_REVIEW_STATUS.fr).toBe("UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW");
    expect(TRANSLATION_REVIEW_STATUS.ha).toBe("UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW");
    expect(TRANSLATION_REVIEW_STATUS.ig).toBe("UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW");
    expect(TRANSLATION_REVIEW_STATUS.yo).toBe("UNREVIEWED_DRAFT_PENDING_NATIVE_REVIEW");
  });

  it("switches Operations overview live en -> fr -> en with zero English fallback in translated regions and localized Research access note (A4)", () => {
    const { container } = renderWithProviders(<OperationsOverviewPage />, "en");

    expect(screen.getByText("Registered Fields")).toBeInTheDocument();
    expect(screen.getByText("Observation Triage Severity")).toBeInTheDocument();
    expect(container.querySelectorAll("[data-provenance='SIMULATED']").length).toBeGreaterThanOrEqual(2);

    const localeSelect = screen.getByLabelText("Language");
    fireEvent.change(localeSelect, { target: { value: "fr" } });

    expect(screen.getByText("Parcelles enregistrées")).toBeInTheDocument();
    expect(screen.getByText("Revues d'expert en attente")).toBeInTheDocument();
    expect(screen.getByText("Statut CropVision")).toBeInTheDocument();
    expect(screen.getByText("Scènes masquées nuages")).toBeInTheDocument();
    expect(screen.getByText("NDVI moyen des parcelles (série d'exemple)")).toBeInTheDocument();
    expect(screen.getByText("Gravité du triage des observations")).toBeInTheDocument();
    expect(screen.getByText("File de surveillance récente (aperçu uniquement)")).toBeInTheDocument();
    expect(screen.getByText("Pixels SCL valides (≥ 70 %)")).toBeInTheDocument();
    expect(screen.getByText("Scène masquée par les nuages (exclue)")).toBeInTheDocument();
    expect(screen.getByText("Faible")).toBeInTheDocument();
    expect(screen.getByText("Modérée")).toBeInTheDocument();
    expect(screen.getByText("Élevée")).toBeInTheDocument();
    expect(screen.getAllByText("SIMULÉ").length).toBeGreaterThanOrEqual(2);
    expect(screen.getAllByText("OBSERVÉ").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("NOT_TRAINED")).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: /Graphique d'indice de végétation : NDVI moyen des parcelles/i })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("region", { name: /Répartition de gravité : Gravité du triage des observations/i })
    ).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(
      /Registered Fields|Pending Expert Reviews|Honest baseline|Valid SCL pixels|Observation Triage Severity|Recent Surveillance Queue/i
    );

    fireEvent.change(screen.getByLabelText("Langue"), { target: { value: "en" } });
    expect(screen.getByText("Registered Fields")).toBeInTheDocument();
    expect(screen.getByText("Observation Triage Severity")).toBeInTheDocument();
  });

  it("renders draft locale labels in ha/ig/yo on Operations overview and plain-language Research access note in all 5 locales (A4)", () => {
    for (const [locale, opsExpected] of [
      ["ha", "Filayen da aka yi rajista"],
      ["ig", "Ubi e debanyere"],
      ["yo", "Àwọn pápá tí a forúkọ sílẹ̀"]
    ] as const) {
      const { unmount } = renderWithProviders(<OperationsOverviewPage />, locale);
      expect(screen.getByText(opsExpected)).toBeInTheDocument();
      expect(screen.getByText("NOT_TRAINED")).toBeInTheDocument();
      unmount();
    }

    for (const locale of SUPPORTED_LOCALES) {
      const { unmount } = renderWithProviders(<ResearchDatasetsPage />, locale);
      expect(screen.getByText(DICTIONARIES[locale].research.accessScopeNote)).toBeInTheDocument();
      expect(document.body.textContent).not.toMatch(/RESEARCHER\s*\/\s*GLOBAL_ADMIN/i);
      unmount();
    }
  });
});
