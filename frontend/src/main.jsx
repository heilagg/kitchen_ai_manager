import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  AlertTriangle,
  BarChart3,
  ChefHat,
  Clock,
  Home,
  LogOut,
  PackagePlus,
  Salad,
  Shield,
  Trash2,
} from "lucide-react";
import "./style.css";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

const translations = {
  en: {
    title: "Smart Food Inventory System",
    subtitle: "Home food management and recipe recommendations",
    authSubtitle: "Track food, reduce waste, and find meals from what you already have.",
    login: "Login",
    register: "Register",
    createAccount: "Create Account",
    username: "Username",
    email: "Email",
    password: "Password",
    welcome: "Welcome to Smart Food Inventory System.",
    logout: "Logout",
    totalProducts: "Total Products",
    totalUsers: "Total Users",
    expiredProducts: "Expired Products",
    expiringSoon: "Expiring Soon",
    recipeMatches: "Recipe Matches",
    inventory: "Inventory",
    productName: "Product name",
    quantity: "Quantity",
    unit: "Unit",
    update: "Update",
    add: "Add",
    aiWillEstimate: "AI will estimate",
    aiEstimate: "AI estimate",
    unknown: "unknown",
    days: "days",
    edit: "Edit",
    delete: "Delete",
    profile: "Profile",
    diet: "Diet",
    allergies: "Allergies",
    saveProfile: "Save Profile",
    profileUpdated: "Profile updated.",
    useFirst: "Use First",
    expiresOn: "expires on",
    aiRecipes: "AI Recipe Recommendations",
    generating: "Generating...",
    generate: "Generate AI recipes",
    perServing: "per serving",
    servings: "servings",
    about: "about",
    each: "each",
    close: "Close",
    gPerServing: "g per serving",
    nutrition100: "Nutrition per 100 g",
    nutritionServing: "Nutrition per serving",
    ingredients: "Ingredients",
    detailedSteps: "Detailed Steps",
    notSpecified: "Quantity not specified",
    home: "Home",
    adminDashboard: "Admin Dashboard",
    accessDenied: "Access denied",
    noData: "No data available yet",
    foodWasteRate: "Food waste rate",
    successRate: "Recipe recommendation success",
    aiTokenUsage: "AI token usage",
    totalAiRequests: "Total AI Requests",
    totalTokens: "Total Tokens Used",
    estimatedCost: "Estimated AI Cost",
    mostAddedProducts: "Most added products",
    mostRecommendedRecipes: "Most recommended recipes",
    aiUsageSummary: "AI usage summary",
    inputTokens: "Input tokens",
    outputTokens: "Output tokens",
    averageTokens: "Average tokens per request",
    alertsShown: "Expiration alerts shown",
    productsUsedAfterAlert: "Products used after alert",
    alertEffectiveness: "Alert effectiveness rate",
    productsSaved: "Products saved from expiration",
    activeUsers: "Active users last 7 days",
    newUsers: "New users this month",
    averageProducts: "Average products per user",
    unitOptions: {
      none: "none",
      g: "g",
      kg: "kg",
      ml: "ml",
      l: "l",
      pcs: "units",
    },
  },
  ru: {
    title: "Умная система учета продуктов",
    subtitle: "Учет домашних продуктов и рекомендации рецептов",
    authSubtitle: "Следите за продуктами, уменьшайте отходы и готовьте из того, что уже есть.",
    login: "Войти",
    register: "Регистрация",
    createAccount: "Создать аккаунт",
    username: "Имя пользователя",
    email: "Email",
    password: "Пароль",
    welcome: "Добро пожаловать в систему учета продуктов.",
    logout: "Выйти",
    totalProducts: "Всего продуктов",
    totalUsers: "Всего пользователей",
    expiredProducts: "Просроченные продукты",
    expiringSoon: "Скоро истекает срок",
    recipeMatches: "Рецепты",
    inventory: "Инвентарь",
    productName: "Название продукта",
    quantity: "Количество",
    unit: "Единица",
    update: "Обновить",
    add: "Добавить",
    aiWillEstimate: "ИИ оценит срок",
    aiEstimate: "оценка ИИ",
    unknown: "неизвестно",
    days: "дн.",
    edit: "Изменить",
    delete: "Удалить",
    profile: "Профиль",
    diet: "Диета",
    allergies: "Аллергии",
    saveProfile: "Сохранить профиль",
    profileUpdated: "Профиль обновлен.",
    useFirst: "Использовать первым",
    expiresOn: "годен до",
    aiRecipes: "ИИ-рекомендации рецептов",
    generating: "Генерация...",
    generate: "Сгенерировать рецепты",
    perServing: "на порцию",
    servings: "порций",
    about: "примерно",
    each: "каждая",
    close: "Закрыть",
    gPerServing: "г на порцию",
    nutrition100: "КБЖУ на 100 г",
    nutritionServing: "КБЖУ на порцию",
    ingredients: "Ингредиенты",
    detailedSteps: "Подробные шаги",
    notSpecified: "Количество не указано",
    home: "Главная",
    adminDashboard: "Админ-панель",
    accessDenied: "Доступ запрещен",
    noData: "Данных пока нет",
    foodWasteRate: "Процент пищевых отходов",
    successRate: "Успешность рекомендаций",
    aiTokenUsage: "Использование AI токенов",
    totalAiRequests: "AI запросы",
    totalTokens: "Всего токенов",
    estimatedCost: "Примерная стоимость AI",
    mostAddedProducts: "Самые частые продукты",
    mostRecommendedRecipes: "Самые частые рецепты",
    aiUsageSummary: "Сводка AI usage",
    inputTokens: "Input токены",
    outputTokens: "Output токены",
    averageTokens: "Среднее токенов на запрос",
    alertsShown: "Показано уведомлений",
    productsUsedAfterAlert: "Использовано после уведомления",
    alertEffectiveness: "Эффективность уведомлений",
    productsSaved: "Спасено от истечения срока",
    activeUsers: "Активные пользователи за 7 дней",
    newUsers: "Новые пользователи за месяц",
    averageProducts: "Среднее продуктов на пользователя",
    unitOptions: {
      none: "отсутствует",
      g: "г",
      kg: "кг",
      ml: "мл",
      l: "л",
      pcs: "единицы",
    },
  },
};

const unitValues = ["g", "kg", "ml", "l", "pcs", "none"];

function App() {
  const [access, setAccess] = useState(localStorage.getItem("access") || "");
  const [refresh, setRefresh] = useState(localStorage.getItem("refresh") || "");
  const [language, setLanguage] = useState(localStorage.getItem("language") || "en");
  const [products, setProducts] = useState([]);
  const [recipes, setRecipes] = useState([]);
  const [selectedRecipe, setSelectedRecipe] = useState(null);
  const [recipeLoading, setRecipeLoading] = useState(false);
  const [dashboard, setDashboard] = useState(null);
  const [adminMetrics, setAdminMetrics] = useState(null);
  const [adminLoading, setAdminLoading] = useState(false);
  const [currentPage, setCurrentPage] = useState("home");
  const [profile, setProfile] = useState({ email: "", diet: "", allergies: "" });
  const [authMode, setAuthMode] = useState("login");
  const [message, setMessage] = useState("");
  const [authForm, setAuthForm] = useState({ username: "", email: "", password: "" });
  const [productForm, setProductForm] = useState({
    id: null,
    name: "",
    quantity: "",
    unit: "none",
    expiration_date: "",
  });

  const isLoggedIn = Boolean(access);
  const t = translations[language];

  function changeLanguage(value) {
    setLanguage(value);
    localStorage.setItem("language", value);
    setRecipes([]);
    setSelectedRecipe(null);
  }

  async function api(path, options = {}) {
    const response = await fetch(`${API_URL}${path}`, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        ...(access ? { Authorization: `Bearer ${access}` } : {}),
        ...(options.headers || {}),
      },
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      if (response.status === 401) {
        localStorage.removeItem("access");
        localStorage.removeItem("refresh");
        setAccess("");
        setRefresh("");
        setProducts([]);
        setRecipes([]);
        setDashboard(null);
      }
      throw new Error(error.detail || error.message || "Request failed");
    }

    if (response.status === 204) return null;
    return response.json();
  }

  async function loadData() {
    if (!access) return;
    const [productData, dashboardData, profileData] = await Promise.all([
      api("/products/"),
      api("/dashboard/"),
      api("/profile/"),
    ]);
    setProducts(productData);
    setDashboard(dashboardData);
    setProfile(profileData);
  }

  useEffect(() => {
    loadData().catch((error) => setMessage(error.message));
  }, [access]);

  async function handleAuth(event) {
    event.preventDefault();
    try {
      if (authMode === "register") {
        await fetch(`${API_URL}/auth/register`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(authForm),
        });
      }

      const response = await fetch(`${API_URL}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          username: authForm.username,
          password: authForm.password,
        }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Login failed");

      localStorage.setItem("access", data.access);
      localStorage.setItem("refresh", data.refresh);
      setAccess(data.access);
      setRefresh(data.refresh);
      setMessage(t.welcome);
    } catch (error) {
      setMessage(error.message);
    }
  }

  async function logout() {
    try {
      if (refresh) {
        await api("/auth/logout", {
          method: "POST",
          body: JSON.stringify({ refresh }),
        });
      }
    } catch {
      // Logging out locally is enough for this small student project.
    }
    localStorage.clear();
    setAccess("");
    setRefresh("");
    setProducts([]);
    setRecipes([]);
    setDashboard(null);
    setAdminMetrics(null);
    setCurrentPage("home");
  }

  async function openAdminDashboard() {
    setCurrentPage("admin");
    setAdminLoading(true);
    setMessage("");
    try {
      const data = await api("/admin/dashboard/metrics");
      setAdminMetrics(data);
    } catch (error) {
      setAdminMetrics(null);
      setMessage(error.message);
    } finally {
      setAdminLoading(false);
    }
  }

  async function saveProduct(event) {
    event.preventDefault();
    setMessage("");
    try {
      const isEditing = Boolean(productForm.id);
      const payload = {
        name: productForm.name,
        quantity: productForm.quantity === "" ? null : Number(productForm.quantity),
        unit: productForm.unit || "none",
        expiration_date: productForm.expiration_date || null,
      };
      await api(isEditing ? `/products/${productForm.id}/` : "/products/", {
        method: isEditing ? "PUT" : "POST",
        body: JSON.stringify(payload),
      });
      setProductForm({ id: null, name: "", quantity: "", unit: "none", expiration_date: "" });
      setRecipes([]);
      setSelectedRecipe(null);
      await loadData();
    } catch (error) {
      setMessage(error.message);
    }
  }

  async function deleteProduct(id) {
    await api(`/products/${id}/`, { method: "DELETE" });
    await loadData();
  }

  async function saveProfile(event) {
    event.preventDefault();
    const updated = await api("/profile/", {
      method: "PUT",
      body: JSON.stringify(profile),
    });
    setProfile(updated);
    setMessage(t.profileUpdated);
  }

  async function generateAiRecipes() {
    setRecipeLoading(true);
    setMessage("");
    setSelectedRecipe(null);
    try {
      const data = await api(`/recipes/?lang=${language}`);
      setRecipes(data);
    } catch (error) {
      setMessage(error.message);
    } finally {
      setRecipeLoading(false);
    }
  }

  const sortedProducts = useMemo(
    () =>
      [...products].sort((a, b) =>
        (a.expiration_date || "9999-12-31").localeCompare(b.expiration_date || "9999-12-31")
      ),
    [products]
  );

  function amountText(product) {
    if (product.quantity === null || product.quantity === undefined) return t.notSpecified;
    const unit = product.unit && product.unit !== "none" ? t.unitOptions[product.unit] : "";
    return `${Number(product.quantity)} ${unit}`.trim();
  }

  function nutritionText(nutrition) {
    if (!nutrition) return "";
    return `${nutrition.calories} kcal | P ${nutrition.protein}g | F ${nutrition.fat}g | C ${nutrition.carbs}g`;
  }

  function numberValue(value) {
    return value ?? 0;
  }

  function money(value) {
    return `$${Number(value || 0).toFixed(4)}`;
  }

  function barWidth(count, rows) {
    const max = Math.max(...rows.map((item) => item.count), 1);
    return `${Math.max(6, (count / max) * 100)}%`;
  }

  function BarChart({ rows, labelKey = "name" }) {
    if (!rows || rows.length === 0) return <p className="empty-state">{t.noData}</p>;
    return (
      <div className="bar-chart">
        {rows.map((item) => (
          <div className="bar-row" key={item[labelKey]}>
            <span>{item[labelKey]}</span>
            <div><strong style={{ width: barWidth(item.count, rows) }} /></div>
            <b>{item.count}</b>
          </div>
        ))}
      </div>
    );
  }

  function MetricCard({ label, value }) {
    return (
      <article>
        <span>{label}</span>
        <strong>{value}</strong>
      </article>
    );
  }

  if (!isLoggedIn) {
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

  if (currentPage === "admin") {
    const accessDenied = message && message.toLowerCase().includes("permission");
    return (
      <main className="app-shell">
        <header>
          <div>
            <h1>{t.adminDashboard}</h1>
            <p>{t.subtitle}</p>
          </div>
          <div className="header-actions">
            <div className="language-switch">
              <button className={language === "en" ? "active" : ""} onClick={() => changeLanguage("en")}>EN</button>
              <button className={language === "ru" ? "active" : ""} onClick={() => changeLanguage("ru")}>RU</button>
            </div>
            <button className="icon-button" onClick={() => setCurrentPage("home")}>
              <Home size={18} />
              {t.home}
            </button>
            <button className="icon-button" onClick={logout}>
              <LogOut size={18} />
              {t.logout}
            </button>
          </div>
        </header>

        {adminLoading && <p className="message">{t.generating}</p>}
        {accessDenied && <section className="panel"><h2>{t.accessDenied}</h2></section>}
        {!adminLoading && !accessDenied && !adminMetrics && <section className="panel"><p>{message || t.noData}</p></section>}

        {adminMetrics && (
          <>
            <section className="stats admin-stats">
              <MetricCard label={t.totalUsers} value={numberValue(adminMetrics.users?.total_users)} />
              <MetricCard label={t.totalProducts} value={numberValue(adminMetrics.inventory?.total_products)} />
              <MetricCard label={t.expiringSoon} value={numberValue(adminMetrics.inventory?.expiring_soon)} />
              <MetricCard label={t.expiredProducts || "Expired Products"} value={numberValue(adminMetrics.inventory?.expired_products)} />
              <MetricCard label={t.totalAiRequests} value={numberValue(adminMetrics.ai_usage?.total_ai_requests)} />
              <MetricCard label={t.totalTokens} value={numberValue(adminMetrics.ai_usage?.total_tokens)} />
              <MetricCard label={t.estimatedCost} value={money(adminMetrics.ai_usage?.estimated_cost)} />
            </section>

            <section className="layout">
              <div className="panel">
                <h2>{t.mostAddedProducts}</h2>
                <BarChart rows={adminMetrics.inventory?.most_added_products || []} />
              </div>
              <div className="panel">
                <h2>{t.mostRecommendedRecipes}</h2>
                <BarChart rows={adminMetrics.recommendations?.most_recommended_recipes || []} />
              </div>
            </section>

            <section className="layout">
              <div className="panel">
                <h2>{t.aiTokenUsage}</h2>
                <BarChart rows={(adminMetrics.ai_usage_over_time || []).map((item) => ({
                  name: item.day,
                  count: item.total_tokens,
                }))} />
              </div>
              <div className="panel admin-table">
                <h2>{t.aiUsageSummary}</h2>
                <dl>
                  <dt>{t.inputTokens}</dt><dd>{numberValue(adminMetrics.ai_usage?.input_tokens)}</dd>
                  <dt>{t.outputTokens}</dt><dd>{numberValue(adminMetrics.ai_usage?.output_tokens)}</dd>
                  <dt>{t.totalTokens}</dt><dd>{numberValue(adminMetrics.ai_usage?.total_tokens)}</dd>
                  <dt>{t.averageTokens}</dt><dd>{numberValue(adminMetrics.ai_usage?.average_tokens_per_request)}</dd>
                  <dt>{t.estimatedCost}</dt><dd>{money(adminMetrics.ai_usage?.estimated_cost)}</dd>
                </dl>
              </div>
            </section>

            <section className="layout">
              <div className="panel admin-table">
                <h2>{t.foodWasteRate}</h2>
                <dl>
                  <dt>{t.foodWasteRate}</dt><dd>{numberValue(adminMetrics.food_waste?.expired_products_rate)}%</dd>
                  <dt>{t.productsSaved}</dt><dd>{numberValue(adminMetrics.food_waste?.products_saved_from_expiration)}</dd>
                  <dt>{t.averageProducts}</dt><dd>{numberValue(adminMetrics.inventory?.average_products_per_user)}</dd>
                </dl>
              </div>
              <div className="panel admin-table">
                <h2>{t.successRate}</h2>
                <dl>
                  <dt>{t.successRate}</dt><dd>{numberValue(adminMetrics.recommendations?.recommendation_success_rate)}%</dd>
                  <dt>{t.alertsShown}</dt><dd>{numberValue(adminMetrics.notifications?.expiration_alerts_shown)}</dd>
                  <dt>{t.productsUsedAfterAlert}</dt><dd>{numberValue(adminMetrics.notifications?.products_used_after_alert)}</dd>
                  <dt>{t.alertEffectiveness}</dt><dd>{numberValue(adminMetrics.notifications?.alert_effectiveness_rate)}%</dd>
                </dl>
              </div>
            </section>
          </>
        )}
      </main>
    );
  }

  return (
    <main className="app-shell">
      <header>
        <div>
          <h1>{t.title}</h1>
          <p>{t.subtitle}</p>
        </div>
        <div className="header-actions">
          <div className="language-switch">
            <button className={language === "en" ? "active" : ""} onClick={() => changeLanguage("en")}>EN</button>
            <button className={language === "ru" ? "active" : ""} onClick={() => changeLanguage("ru")}>RU</button>
          </div>
          <button className="icon-button" onClick={logout} title={t.logout}>
            <LogOut size={18} />
            {t.logout}
          </button>
          <button className="icon-button" onClick={openAdminDashboard}>
            <Shield size={18} />
            {t.adminDashboard}
          </button>
        </div>
      </header>

      {dashboard?.warning && (
        <div className="warning">
          <AlertTriangle size={18} />
          {dashboard.warning}
        </div>
      )}

      <section className="stats">
        <article>
          <BarChart3 size={22} />
          <span>{t.totalProducts}</span>
          <strong>{dashboard?.total_products || 0}</strong>
        </article>
        <article>
          <AlertTriangle size={22} />
          <span>{t.expiringSoon}</span>
          <strong>{dashboard?.expiring_count || 0}</strong>
        </article>
        <article>
          <ChefHat size={22} />
          <span>{t.recipeMatches}</span>
          <strong>{recipes.length}</strong>
        </article>
      </section>

      <section className="layout">
        <div className="panel">
          <h2>{t.inventory}</h2>
          <form className="product-form" onSubmit={saveProduct}>
            <input
              placeholder={t.productName}
              value={productForm.name}
              onChange={(event) => setProductForm({ ...productForm, name: event.target.value })}
              required
            />
            <input
              placeholder={t.quantity}
              type="number"
              min="0"
              step="0.01"
              value={productForm.quantity}
              onChange={(event) => setProductForm({ ...productForm, quantity: event.target.value })}
            />
            <select
              value={productForm.unit}
              onChange={(event) => setProductForm({ ...productForm, unit: event.target.value })}
            >
              {unitValues.map((unit) => (
                <option value={unit} key={unit}>{t.unitOptions[unit]}</option>
              ))}
            </select>
            <input
              type="date"
              value={productForm.expiration_date}
              onChange={(event) => setProductForm({ ...productForm, expiration_date: event.target.value })}
            />
            <button type="submit">
              <PackagePlus size={17} />
              {productForm.id ? t.update : t.add}
            </button>
          </form>

          <div className="table">
            {sortedProducts.map((product) => (
              <div className={product.expires_soon ? "row urgent" : "row"} key={product.id}>
                <div>
                  <strong>{product.name}</strong>
                  <span>{amountText(product)}</span>
                </div>
                <span>
                  {product.expiration_date || t.aiWillEstimate}
                  {product.expiration_date_is_estimated && <em className="estimated">{t.aiEstimate}</em>}
                </span>
                <span>{product.days_until_expiration === null ? t.unknown : `${product.days_until_expiration} ${t.days}`}</span>
                <button
                  title="Edit"
                  onClick={() =>
                    setProductForm({
                      id: product.id,
                      name: product.name,
                      quantity: product.quantity ?? "",
                      unit: product.unit || "none",
                      expiration_date: product.expiration_date || "",
                    })
                  }
                >
                  {t.edit}
                </button>
                <button title={t.delete} onClick={() => deleteProduct(product.id)}>
                  <Trash2 size={16} />
                </button>
              </div>
            ))}
          </div>
        </div>

        <aside className="panel">
          <h2>{t.profile}</h2>
          <form className="form-grid" onSubmit={saveProfile}>
            <input
              placeholder={t.email}
              type="email"
              value={profile.email || ""}
              onChange={(event) => setProfile({ ...profile, email: event.target.value })}
            />
            <input
              placeholder={t.diet}
              value={profile.diet || ""}
              onChange={(event) => setProfile({ ...profile, diet: event.target.value })}
            />
            <textarea
              placeholder={t.allergies}
              value={profile.allergies || ""}
              onChange={(event) => setProfile({ ...profile, allergies: event.target.value })}
            />
            <button type="submit">{t.saveProfile}</button>
          </form>

          <h2>{t.useFirst}</h2>
          <ul className="simple-list">
            {(dashboard?.use_first || []).map((product) => (
              <li key={product.id}>{product.name} {t.expiresOn} {product.expiration_date}</li>
            ))}
          </ul>
        </aside>
      </section>

      <section className="panel">
        <div className="section-title">
          <h2>{t.aiRecipes}</h2>
          <button onClick={generateAiRecipes} disabled={recipeLoading}>
            <ChefHat size={17} />
            {recipeLoading ? t.generating : t.generate}
          </button>
        </div>
        <div className="recipe-grid">
          {recipes.map((recipe) => (
            <article key={recipe.id} className="recipe-card" onClick={() => setSelectedRecipe(recipe)}>
              <ChefHat size={22} />
              <h3>{recipe.title}</h3>
              <p>{recipe.short_description}</p>
              <div className="recipe-meta">
                <span><Clock size={15} /> {recipe.cook_time_minutes} min</span>
                <span>{recipe.difficulty}</span>
              </div>
              <strong>{nutritionText(recipe.nutrition_per_serving)} {t.perServing}</strong>
              <small>
                {recipe.servings} {t.servings}, {t.about} {recipe.serving_weight_g} g {t.each}
              </small>
              <div className="ingredient-tags">
                {recipe.ingredients.map((item) => (
                  <span className={`ingredient ${item.status}`} key={`${recipe.id}-${item.name}`}>
                    {item.name} - {item.amount}
                  </span>
                ))}
              </div>
            </article>
          ))}
        </div>
      </section>

      {selectedRecipe && (
        <section className="modal-backdrop" onClick={() => setSelectedRecipe(null)}>
          <article className="recipe-detail" onClick={(event) => event.stopPropagation()}>
            <button className="close-button" onClick={() => setSelectedRecipe(null)}>{t.close}</button>
            <h2>{selectedRecipe.title}</h2>
            <div className="recipe-meta">
              <span><Clock size={15} /> {selectedRecipe.cook_time_minutes} min</span>
              <span>{selectedRecipe.difficulty}</span>
              <span>{selectedRecipe.servings} {t.servings}</span>
              <span>{selectedRecipe.serving_weight_g} {t.gPerServing}</span>
            </div>
            <div className="nutrition-grid">
              <div>
                <strong>{t.nutrition100}</strong>
                <span>{nutritionText(selectedRecipe.nutrition_per_100g)}</span>
              </div>
              <div>
                <strong>{t.nutritionServing}</strong>
                <span>{nutritionText(selectedRecipe.nutrition_per_serving)}</span>
              </div>
            </div>
            <h3>{t.ingredients}</h3>
            <div className="ingredient-tags">
              {selectedRecipe.ingredients.map((item) => (
                <span className={`ingredient ${item.status}`} key={`detail-${item.name}`}>
                  {item.name} - {item.amount}
                </span>
              ))}
            </div>
            <h3>{t.detailedSteps}</h3>
            <ol className="steps">
              {selectedRecipe.detailed_steps.map((step, index) => (
                <li key={index}>{step}</li>
              ))}
            </ol>
          </article>
        </section>
      )}

      {message && <p className="message">{message}</p>}
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);
