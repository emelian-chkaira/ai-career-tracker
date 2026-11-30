import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider } from "@/features/auth/AuthContext";
import { Toaster } from "sonner";
import App from "@/app/App";
import "@fontsource-variable/inter";
import "@/styles/index.css";

// After a new release the old page files are gone: a tab opened before it reloads once instead of showing a blank page.
window.addEventListener("vite:preloadError", (e) => {
  const last = Number(sessionStorage.getItem("reloaded-at") || 0);
  if (Date.now() - last < 10_000) return;
  e.preventDefault();
  sessionStorage.setItem("reloaded-at", String(Date.now()));
  window.location.reload();
});

const qc = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: (n, e) => {
        const st = (e as { status?: number }).status;
        return n < 2 && !(st && st < 500);
      },
    },
  },
});
ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <QueryClientProvider client={qc}>
      <BrowserRouter>
        <AuthProvider>
          <App />
          <Toaster position="bottom-right" richColors closeButton />
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  </React.StrictMode>,
);
