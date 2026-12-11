import React, { useState } from "react";
import { Salad } from "lucide-react";

export default function AuthPage({ auth, language, changeLanguage, t }) {
  const [authMode, setAuthMode] = useState("login");
  const [message, setMessage] = useState("");
  const [authForm, setAuthForm] = useState({ username: "", email: "", password: "" });

  async function handleAuth(event) {
    event.preventDefault();
    try {
      if (authMode === "register") {
        await auth.register(authForm);
      }
      await auth.login(authForm.username, authForm.password);
      setMessage(t.welcome);
    } catch (error) {
      setMessage(error.message);
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-panel">
        <div className="brand">
          <Salad size={34} />
          <div>
            <h1>Smart Food Inventory System</h1>
            <p>{t.authSubtitle}</p>
          </div>
        </div>
        <div className="language-switch">
          <button className={language === "en" ? "active" : ""} onClick={() => changeLanguage("en")}>EN</button>
          <button className={language === "ru" ? "active" : ""} onClick={() => changeLanguage("ru")}>RU</button>
        </div>
        <div className="tabs">
          <button className={authMode === "login" ? "active" : ""} onClick={() => setAuthMode("login")}>
            {t.login}
          </button>
          <button className={authMode === "register" ? "active" : ""} onClick={() => setAuthMode("register")}>
            {t.register}
          </button>
        </div>
        <form onSubmit={handleAuth} className="form-grid">
          <input
            placeholder={t.username}
            value={authForm.username}
            onChange={(event) => setAuthForm({ ...authForm, username: event.target.value })}
            required
          />
          {authMode === "register" && (
            <input
              placeholder={t.email}
              type="email"
              value={authForm.email}
              onChange={(event) => setAuthForm({ ...authForm, email: event.target.value })}
            />
          )}
          <input
            placeholder={t.password}
            type="password"
            value={authForm.password}
            onChange={(event) => setAuthForm({ ...authForm, password: event.target.value })}
            required
          />
          <button type="submit">{authMode === "login" ? t.login : t.createAccount}</button>
        </form>
        {message && <p className="message">{message}</p>}
      </section>
    </main>
  );
}
