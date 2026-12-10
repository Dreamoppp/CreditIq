import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";
import { ToastProvider } from "./context/ToastContext";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { AppShell } from "./layouts/AppShell";
import { LoginPage } from "./pages/LoginPage";
import { RegisterPage } from "./pages/RegisterPage";
import { OverviewPage } from "./pages/OverviewPage";
import { RiskAssessmentPage } from "./pages/RiskAssessmentPage";
import { BatchPredictionPage } from "./pages/BatchPredictionPage";
import { PortfolioAnalyticsPage } from "./pages/PortfolioAnalyticsPage";
import { AssessmentHistoryPage } from "./pages/AssessmentHistoryPage";
import { ExplainabilityPage } from "./pages/ExplainabilityPage";
import { ModelRegistryPage } from "./pages/ModelRegistryPage";
import { ModelPerformancePage } from "./pages/ModelPerformancePage";
import { DriftMonitoringPage } from "./pages/DriftMonitoringPage";
import { ReportsPage } from "./pages/ReportsPage";
import { AuditLogsPage } from "./pages/AuditLogsPage";
import { SettingsPage } from "./pages/SettingsPage";

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      <Route
        element={
          <ProtectedRoute>
            <AppShell />
          </ProtectedRoute>
        }
      >
        <Route path="/" element={<OverviewPage />} />
        <Route
          path="/assessment"
          element={
            <ProtectedRoute allowedRoles={["Administrator", "Risk Analyst"]}>
              <RiskAssessmentPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/batch"
          element={
            <ProtectedRoute allowedRoles={["Administrator", "Risk Analyst"]}>
              <BatchPredictionPage />
            </ProtectedRoute>
          }
        />
        <Route path="/analytics" element={<PortfolioAnalyticsPage />} />
        <Route path="/history" element={<AssessmentHistoryPage />} />
        <Route path="/explainability" element={<ExplainabilityPage />} />
        <Route path="/models" element={<ModelRegistryPage />} />
        <Route path="/performance" element={<ModelPerformancePage />} />
        <Route path="/monitoring" element={<DriftMonitoringPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route
          path="/audit-logs"
          element={
            <ProtectedRoute allowedRoles={["Administrator", "Auditor"]}>
              <AuditLogsPage />
            </ProtectedRoute>
          }
        />
        <Route path="/settings" element={<SettingsPage />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter>
            <AppRoutes />
          </BrowserRouter>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}
