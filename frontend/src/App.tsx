import type { ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { getToken } from "./api/client";
import { Layout } from "./components/Layout";
import { AuthPage } from "./pages/AuthPage";
import { DocumentsPage } from "./pages/DocumentsPage";
import { EvalsPage } from "./pages/EvalsPage";
import { QueryPage } from "./pages/QueryPage";

function Protected({ children }: { children: ReactNode }) {
  if (!getToken()) return <Navigate to="/login" replace />;
  return <Layout>{children}</Layout>;
}

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<AuthPage />} />
        <Route
          path="/query"
          element={
            <Protected>
              <QueryPage />
            </Protected>
          }
        />
        <Route
          path="/documents"
          element={
            <Protected>
              <DocumentsPage />
            </Protected>
          }
        />
        <Route
          path="/evals"
          element={
            <Protected>
              <EvalsPage />
            </Protected>
          }
        />
        <Route path="*" element={<Navigate to="/query" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
