import fs from "node:fs";
import path from "node:path";
import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";

// Mock ResizeObserver for Recharts in jsdom
global.ResizeObserver = class ResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
};

vi.mock("../src/context/AuthContext", () => ({
  useAuth: () => ({
    user: {
      id: 1,
      full_name: "Test Admin",
      email: "admin@creditiq.local",
      role: "Administrator",
    },
    loading: false,
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
    refreshProfile: vi.fn(),
  }),
  AuthProvider: ({ children }) => children,
}));

import { ThemeProvider } from "../src/context/ThemeContext";
import { ToastProvider } from "../src/context/ToastContext";
import { AppShell } from "../src/layouts/AppShell";
import { LoginPage } from "../src/pages/LoginPage";
import { RiskAssessmentPage } from "../src/pages/RiskAssessmentPage";

function findTsFiles(dir) {
  let results = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      results = results.concat(findTsFiles(full));
    } else if (entry.name.endsWith(".ts") || entry.name.endsWith(".tsx")) {
      results.push(full);
    }
  }
  return results;
}

describe("CreditIQ Frontend Compliance & Core Views", () => {
  it("contains strictly zero TypeScript (.ts/.tsx) files in src", () => {
    const srcDir = path.resolve(__dirname, "../src");
    expect(findTsFiles(srcDir)).toEqual([]);
  });

  it("renders LoginPage with email and password inputs", () => {
    render(
      <ToastProvider>
        <MemoryRouter>
          <LoginPage />
        </MemoryRouter>
      </ToastProvider>
    );
    expect(screen.getByText(/Sign in to CreditIQ/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Work Email/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Password/i)).toBeInTheDocument();
  });

  it("renders AppShell sidebar with all 12 navigation modules for Administrator", () => {
    render(
      <ThemeProvider>
        <ToastProvider>
          <MemoryRouter>
            <AppShell />
          </MemoryRouter>
        </ToastProvider>
      </ThemeProvider>
    );
    const expectedLinks = [
      "Overview",
      "Risk Assessment",
      "Batch Prediction",
      "Portfolio Analytics",
      "Assessment History",
      "AI Explainability",
      "Model Registry",
      "Model Performance",
      "Drift Monitoring",
      "Reports",
      "Audit Logs",
      "Settings",
    ];
    expectedLinks.forEach((label) => {
      expect(screen.getByText(label)).toBeInTheDocument();
    });
  });

  it("renders multi-step RiskAssessmentPage wizard", () => {
    render(
      <ToastProvider>
        <MemoryRouter>
          <RiskAssessmentPage />
        </MemoryRouter>
      </ToastProvider>
    );
    expect(screen.getByText(/Applicant Risk Assessment/i)).toBeInTheDocument();
    expect(screen.getByText(/Income & Employment/i)).toBeInTheDocument();
    expect(screen.getByText(/Annual Income/i)).toBeInTheDocument();
  });
});
