import React, { useEffect, useMemo, useState } from "react";
import { AlertTriangle, BarChart3, ChefHat, LogOut, Shield } from "lucide-react";
import ProductTable from "./ProductTable";
import RecipeGrid from "./RecipeGrid";
import RecipeDetailModal from "./RecipeDetailModal";

export default function Dashboard({ api, t, language, changeLanguage, onLogout, onOpenAdmin }) {
  const [products, setProducts] = useState([]);
  const [recipes, setRecipes] = useState([]);
  const [selectedRecipe, setSelectedRecipe] = useState(null);
  const [recipeLoading, setRecipeLoading] = useState(false);
  const [dashboard, setDashboard] = useState(null);
  const [profile, setProfile] = useState({ email: "", diet: "", allergies: "" });
  const [message, setMessage] = useState("");
  const [productForm, setProductForm] = useState({
    id: null,
    name: "",
    quantity: "",
    unit: "none",
    expiration_date: "",
  });

  async function loadData() {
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
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    setRecipes([]);
    setSelectedRecipe(null);
  }, [language]);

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
          <button className="icon-button" onClick={onLogout} title={t.logout}>
            <LogOut size={18} />
            {t.logout}
          </button>
          <button className="icon-button" onClick={onOpenAdmin}>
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
        <ProductTable
          t={t}
          products={sortedProducts}
          productForm={productForm}
          setProductForm={setProductForm}
          onSubmit={saveProduct}
          onDelete={deleteProduct}
        />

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

      <RecipeGrid
        t={t}
        recipes={recipes}
        recipeLoading={recipeLoading}
        onGenerate={generateAiRecipes}
        onSelect={setSelectedRecipe}
      />

      <RecipeDetailModal t={t} recipe={selectedRecipe} onClose={() => setSelectedRecipe(null)} />

      {message && <p className="message">{message}</p>}
    </main>
  );
}
