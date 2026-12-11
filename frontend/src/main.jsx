import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";
import { translations } from "./i18n";
import { useAuth } from "./hooks/useAuth";
import { useApi } from "./hooks/useApi";
import AuthPage from "./components/AuthPage";
import Dashboard from "./components/Dashboard";
import AdminDashboard from "./components/AdminDashboard";

function App() {
  const [language, setLanguage] = useState(localStorage.getItem("language") || "en");
  const [currentPage, setCurrentPage] = useState("home");
  const auth = useAuth();

  const t = translations[language];

  function changeLanguage(value) {
    setLanguage(value);
    localStorage.setItem("language", value);
  }

  function forceLogout() {
    auth.clearTokens();
    setCurrentPage("home");
  }

  const api = useApi({
    access: auth.access,
    refresh: auth.refresh,
    setAccess: auth.setAccess,
    onLogout: forceLogout,
  });

  async function handleLogout() {
    await auth.logout();
    setCurrentPage("home");
  }

  if (!auth.isLoggedIn) {
    return <AuthPage auth={auth} language={language} changeLanguage={changeLanguage} t={t} />;
  }

  if (currentPage === "admin") {
    return (
      <AdminDashboard
        api={api}
        t={t}
        language={language}
        changeLanguage={changeLanguage}
        onHome={() => setCurrentPage("home")}
        onLogout={handleLogout}
      />
    );
  }

  return (
    <Dashboard
      api={api}
      t={t}
      language={language}
      changeLanguage={changeLanguage}
      onLogout={handleLogout}
      onOpenAdmin={() => setCurrentPage("admin")}
    />
  );
}

createRoot(document.getElementById("root")).render(<App />);

// PWA: register the service worker in production builds only.
if (import.meta.env.PROD && "serviceWorker" in navigator) {
  window.addEventListener("load", () => navigator.serviceWorker.register("/sw.js").catch(() => {}));
}
