import React from "react";
import "@testing-library/jest-dom/vitest";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { LocaleProvider } from "@geobal/localization";
import { PublicLocaleProvider } from "@geobal/localization/public";
import PublicDemoPage from "../../../../apps/public-demo/src/app/page";
import NotFoundPage from "../../../../apps/public-demo/src/app/not-found";
import { DiscoverExperience as FarmerDiscoverExperience } from "../../../../apps/farmer-web/src/components/DiscoverExperience";

function renderPublicDemo(defaultLocale: "en" | "ha" | "yo" | "ig" | "fr" = "en") {
  return render(
    <PublicLocaleProvider defaultLocale={defaultLocale}>
      <PublicDemoPage />
    </PublicLocaleProvider>
  );
}

describe("Isolated static public demo (@geobal/public-demo) & Farmer compatibility", () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.sessionStorage.clear();
  });

  it("defaults to zero operational links, zero forms, zero file inputs, and keeps SYN-MZ-014 & NOT_TRAINED prominent", () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    const { container } = renderPublicDemo();

    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(/From a leaf/i);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(/to a landscape\./i);
    expect(screen.getAllByText(/CropVision is untrained\./i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText(/SYN-MZ-014/i).length).toBeGreaterThanOrEqual(1);

    // Every anchor must be strictly in-page hash (#...).
    const links = [...container.querySelectorAll("a[href]")];
    expect(links.length).toBeGreaterThan(5);
    for (const link of links) {
      const href = link.getAttribute("href") ?? "";
      expect(href.startsWith("#"), `Unexpected non-hash link in public demo: ${href}`).toBe(true);
    }

    // No operational workspace launch CTA, form, file input, or login.
    expect(screen.queryByText(/Open Farmer workspace/i)).not.toBeInTheDocument();
    expect(container.querySelectorAll("form").length).toBe(0);
    expect(container.querySelectorAll("input[type='file']").length).toBe(0);
    expect(container.querySelectorAll("input[type='password']").length).toBe(0);
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
    expect(fetchSpy).not.toHaveBeenCalled();
    fetchSpy.mockRestore();
  });

  it("supports keyboard story stages and all four non-interactive workspace previews including privacy-suppressed Command SVG", () => {
    renderPublicDemo();

    // Story keyboard transitions: Field -> Review -> Region -> Back -> Reset (B.3A headings & wrapping card)
    const fieldBtn = screen.getByRole("button", { name: "Field" });
    expect(screen.getByText("An offline field report")).toBeInTheDocument();
    fireEvent.keyDown(fieldBtn, { key: "ArrowRight" });
    expect(screen.getByText("Awaiting expert review")).toBeInTheDocument();
    expect(document.querySelector("[data-review-card='true']")).toBeInTheDocument();
    expect(document.querySelector("[data-review-cause='true']")).toHaveTextContent(/awaiting expert review/i);
    fireEvent.keyDown(screen.getByRole("button", { name: "Review" }), { key: "End" });
    expect(screen.getByText(/A pattern worth checking/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Back" }));
    expect(screen.getByText("Awaiting expert review")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Reset" }));
    expect(screen.getByText("An offline field report")).toBeInTheDocument();

    // All 4 workspace previews (zero raw POSSIBLE_SYMPTOM in public DOM)
    expect(document.body.textContent).not.toContain("POSSIBLE_SYMPTOM");
    const farmerTab = screen.getByRole("tab", { name: /Farmer/i });
    const panel = screen.getByRole("tabpanel");
    expect(panel).toHaveTextContent(/Example offline draft/i);
    expect(panel).toHaveTextContent(/SYN-MZ-014/i);
    expect(panel).toHaveTextContent(/NOT_TRAINED/i);

    fireEvent.keyDown(farmerTab, { key: "ArrowDown" });
    expect(screen.getByRole("tabpanel")).toHaveTextContent(/Possible symptom/i);
    expect(screen.getByRole("tabpanel")).toHaveTextContent(/Awaiting expert review/i);
    expect(screen.getByRole("tabpanel").textContent).not.toContain("POSSIBLE_SYMPTOM");

    fireEvent.keyDown(screen.getByRole("tab", { name: /Operations/i }), { key: "ArrowDown" });
    const cmdPanel = screen.getByRole("tabpanel");
    const cmdSvg = within(cmdPanel).getByRole("img");
    expect(cmdSvg).toBeInTheDocument();
    expect(cmdPanel).toHaveTextContent(/0 alerts \(n=22\)/i);
    expect(cmdPanel).toHaveTextContent(/Cloud-excluded \(n=31\)/i);
    expect(cmdPanel).toHaveTextContent(/No observation \(n=10\)/i);
    expect(cmdPanel).toHaveTextContent(/Suppressed \(k < 10\)/i);
    expect(cmdPanel.textContent).not.toMatch(/n=9|0\.46/);

    fireEvent.keyDown(screen.getByRole("tab", { name: /Command/i }), { key: "ArrowDown" });
    expect(screen.getByRole("tabpanel")).toHaveTextContent(/0 promoted models/i);
    expect(screen.getByRole("tabpanel")).toHaveTextContent(/NOT_TRAINED/i);
    expect(screen.getByRole("tabpanel")).toHaveTextContent(
      /Performance results will appear after independent evaluation\./i
    );

    // Privacy disclosure section (B.3H)
    expect(document.getElementById("privacy")).toBeInTheDocument();
    expect(document.getElementById("privacy")?.textContent).toMatch(/geobal\.locale/);

    // Compact footer navigation must stay strictly same-page hash links.
    const footerNav = screen.getByRole("navigation", { name: /Footer navigation/i });
    const footerLinks = within(footerNav).getAllByRole("link");
    expect(footerLinks.map((a) => a.getAttribute("href"))).toEqual([
      "#story",
      "#workspaces",
      "#engines",
      "#science",
      "#privacy",
      "#top"
    ]);
  });

  it("renders genuine static 404 view with safe root link only and zero operational hints", () => {
    const { container } = render(
      <PublicLocaleProvider defaultLocale="en">
        <NotFoundPage />
      </PublicLocaleProvider>
    );
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(/does not exist/i);
    const links = [...container.querySelectorAll("a[href]")];
    expect(links.length).toBeGreaterThanOrEqual(1);
    for (const link of links) {
      expect(link.getAttribute("href")).toBe("/");
    }
    expect(container.textContent).not.toMatch(/\/farms|\/scan|\/advisor|\/more|\/login|data_access_grants/i);
  });

  it("propagates all 5 locales including workspace previews and mobile Escape focus return", () => {
    renderPublicDemo("fr");
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(/D'une feuille/i);

    const localeSel = screen.getByLabelText("Langue");
    for (const [code, expectedH1] of [
      ["ha", /Daga ganye ɗaya/i],
      ["ig", /Site n'otu akwụkwọ/i],
      ["yo", /Láti ewé kan/i],
      ["en", /From a leaf/i]
    ] as const) {
      fireEvent.change(localeSel, { target: { value: code } });
      expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(expectedH1);
    }
    // Deliberate locale change writes only geobal.locale.
    expect(Object.keys(window.localStorage)).toEqual(["geobal.locale"]);

    const menuBtn = screen.getByRole("button", { name: "Menu" });
    fireEvent.click(menuBtn);
    expect(menuBtn).toHaveAttribute("aria-expanded", "true");
    fireEvent.keyDown(window, { key: "Escape" });
    expect(menuBtn).toHaveAttribute("aria-expanded", "false");
    expect(menuBtn).toHaveFocus();
  });

  it("preserves Farmer compatibility wrapper operational links to '/'", () => {
    render(
      <LocaleProvider defaultLocale="en">
        <FarmerDiscoverExperience />
      </LocaleProvider>
    );
    const opsLinks = screen.getAllByRole("link", { name: /Open Farmer workspace/i });
    expect(opsLinks.length).toBe(3);
    for (const link of opsLinks) {
      expect(link).toHaveAttribute("href", "/");
    }
  });
});
