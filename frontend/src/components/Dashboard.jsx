import React, { useEffect, useMemo, useRef, useState } from "react";
import { AlertTriangle, BarChart3, ChefHat, LogOut, Shield } from "lucide-react";
import ProductTable from "./ProductTable";
import CookPanel from "./CookPanel";
import RecipeDetailModal from "./RecipeDetailModal";
import CookDialog from "./CookDialog";
import PeoplePanel from "./PeoplePanel";
import MyRecipes from "./MyRecipes";
import GraphCard from "./GraphCard";
import ShoppingPanel from "./ShoppingPanel";
import UseToday from "./UseToday";
import CookingMode from "./CookingMode";
import { fmt } from "../i18n";
import { clampServings, scaleLocal } from "../servings";

const EMPTY_PRODUCT = { id: null, name: "", quantity: "", unit: "none", expiration_date: "" };

export default function Dashboard({ api, t, language, changeLanguage, onLogout, onOpenAdmin }) {
  const [products, setProducts] = useState([]);
  const [dashboard, setDashboard] = useState(null);
  const [people, setPeople] = useState([]);
  const [vocab, setVocab] = useState({ allergens: [], diets: [], ingredients: [] });
  const [graphStats, setGraphStats] = useState(null);
  const [myRecipes, setMyRecipes] = useState([]);
  const [selectedPeople, setSelectedPeople] = useState([]);
  const [timeRange, setTimeRange] = useState("");
  const [meal, setMeal] = useState("");
  const [shownTitles, setShownTitles] = useState([]);
  const [wish, setWish] = useState("");
  const [result, setResult] = useState(null);
  const [recipeLoading, setRecipeLoading] = useState(false);
  const [selectedRecipe, setSelectedRecipe] = useState(null);
  const [cooking, setCooking] = useState(null);
  const [busy, setBusy] = useState(false);
  const [savedRids, setSavedRids] = useState({});
  const [message, setMessage] = useState("");
  const [productForm, setProductForm] = useState(EMPTY_PRODUCT);
  const [today, setToday] = useState(null);
  const [shopKey, setShopKey] = useState(0);
  const [cookMode, setCookMode] = useState(null);
  const [plan, setPlan] = useState(null);
  const [planning, setPlanning] = useState(false);
  const [planSettings, setPlanSettings] = useState({ meals: ["lunch", "dinner"], mode: "daily" });
  const [planShown, setPlanShown] = useState([]);
  const [replacing, setReplacing] = useState(null);

  const scaleTimer = useRef(null);

  // Servings: scale instantly on screen, then let the backend re-check what is at home (no AI call).
  function rescale(recipe, servings, setter) {
    const local = scaleLocal(recipe, servings);
    setter(local);
    clearTimeout(scaleTimer.current);
    scaleTimer.current = setTimeout(async () => {
      try {
        const data = await api("/recipes/scale/", {
          method: "POST",
          body: JSON.stringify({ recipe: { ...local, _pending: undefined }, servings: local.servings, people: selectedPeople }),
        });
        setter((current) =>
          current && current.id === local.id && current.servings === local.servings
            ? { ...data, plan: local.plan, _pending: false }
            : current
        );
      } catch (error) {
        setter((current) => (current && current.id === local.id ? { ...current, _pending: false } : current));
        setMessage(error.message);
      }
    }, 350);
  }

  // Default servings: the planned portions, else the number of people at the table.
  function openRecipe(recipe) {
    if (!recipe) return setSelectedRecipe(null);
    const wanted = clampServings(recipe.plan?.servings || selectedPeople.length || 1);
    if (Number(recipe.servings) === wanted || !recipe.ingredients?.length) return setSelectedRecipe(recipe);
    rescale(recipe, wanted, setSelectedRecipe);
  }

  async function loadProducts() {
    const [productData, dashboardData] = await Promise.all([api("/products/"), api("/dashboard/")]);
    setProducts(productData);
    setDashboard(dashboardData);
  }

  async function loadGraph() {
    const [peopleData, statsData, mine, todayData] = await Promise.all([
      api("/people/"),
      api("/graph/stats/"),
      api("/recipes/mine/"),
      api(`/today/?lang=${language}`),
    ]);
    setToday(todayData);
    setPeople(peopleData);
    setGraphStats(statsData);
    setMyRecipes(mine);
    setSelectedPeople((current) => {
      const valid = current.filter((pid) => peopleData.some((p) => p.pid === pid));
      return valid.length ? valid : peopleData.filter((p) => p.is_self).map((p) => p.pid);
    });
  }

  useEffect(() => {
    loadProducts().catch((error) => setMessage(error.message));
    loadGraph().catch((error) => setMessage(`${t.graphError}: ${error.message}`));
    api("/graph/vocab/").then(setVocab).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    setResult(null);
    setPlan(null);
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
        ...(isEditing ? {} : { status: "active" }),
      };
      await api(isEditing ? `/products/${productForm.id}/` : "/products/", {
        method: isEditing ? "PUT" : "POST",
        body: JSON.stringify(payload),
      });
      setProductForm(EMPTY_PRODUCT);
      await loadProducts();
      loadGraph().catch(() => {});
    } catch (error) {
      setMessage(error.message);
    }
  }

  async function deleteProduct(id) {
    await api(`/products/${id}/`, { method: "DELETE" });
    await loadProducts();
    loadGraph().catch(() => {});
  }

  // A "series" of suggestions: Suggest again excludes everything shown since the filters last changed.
  useEffect(() => {
    setShownTitles([]);
  }, [selectedPeople.join(","), timeRange, meal, wish, language]);

  async function generate(again = false) {
    setRecipeLoading(true);
    setMessage("");
    setSelectedRecipe(null);
    const exclude = again ? shownTitles : [];
    try {
      const data = await api("/recipes/generate/", {
        method: "POST",
        body: JSON.stringify({ people: selectedPeople, time: timeRange, meal, exclude, wish, lang: language }),
      });
      setResult(data);
      setShownTitles([...exclude, ...data.recipes.map((r) => r.title)]);
      setPlan(null);
    } catch (error) {
      setMessage(error.message);
    } finally {
      setRecipeLoading(false);
    }
  }

  function rememberRid(recipe, rid) {
    const update = (r) => (r.id === recipe.id ? { ...r, rid } : r);
    setResult((current) => (current ? { ...current, recipes: current.recipes.map(update) } : current));
    setSelectedRecipe((current) => (current && current.id === recipe.id ? { ...current, rid } : current));
  }

  async function confirmCooked({ deductions, stars }) {
    setBusy(true);
    try {
      const names = people.filter((p) => selectedPeople.includes(p.pid)).map((p) => p.name);
      const data = await api("/recipes/cook/", {
        method: "POST",
        body: JSON.stringify({ recipe: cooking, deductions, stars, people: names }),
      });
      rememberRid(cooking, data.rid);
      setCooking(null);
      setSelectedRecipe(null);
      setMessage(t.cookedDone);
      await loadProducts();
      await loadGraph();
    } catch (error) {
      setMessage(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function saveRecipe(recipe) {
    try {
      const data = await api("/recipes/save/", { method: "POST", body: JSON.stringify({ recipe }) });
      setSavedRids({ ...savedRids, [recipe.id]: data.rid });
      rememberRid(recipe, data.rid);
      loadGraph().catch(() => {});
    } catch (error) {
      setMessage(error.message);
    }
  }

  // "New plan" keeps the settings and excludes every dish shown since the settings last changed.
  useEffect(() => {
    setPlanShown([]);
  }, [selectedPeople.join(","), planSettings.meals.join(","), planSettings.mode, language]);

  async function makePlan(again = false) {
    setPlanning(true);
    setReplacing(null);
    setMessage("");
    const exclude = again ? planShown : [];
    try {
      const data = await api("/recipes/plan/", {
        method: "POST",
        body: JSON.stringify({ people: selectedPeople, days: 3, ...planSettings, exclude, lang: language }),
      });
      setPlan(data);
      setPlanShown([...exclude, ...data.dishes.map((d) => d.title)]);
      setResult(null);
    } catch (error) {
      setMessage(error.message);
    } finally {
      setPlanning(false);
    }
  }

  async function replaceDish(index) {
    if (!plan) return;
    setPlanning(true);
    setReplacing(index);
    setMessage("");
    try {
      const data = await api("/recipes/plan/", {
        method: "POST",
        body: JSON.stringify({
          people: plan.settings.people,
          days: plan.settings.days,
          meals: plan.settings.meals,
          mode: plan.settings.mode,
          dishes: plan.dishes,
          replace: index,
          exclude: planShown,
          lang: language,
        }),
      });
      setPlan(data);
      setPlanShown([...new Set([...planShown, ...data.dishes.map((d) => d.title)])]);
    } catch (error) {
      setMessage(error.message);
    } finally {
      setPlanning(false);
      setReplacing(null);
    }
  }

  async function shopList(items) {
    try {
      const added = await api("/shopping/add-items/", {
        method: "POST",
        body: JSON.stringify({
          items: items.map((s) => ({ name: s.name, amount_g: s.amount_g, piece_g: s.piece_g, note: t.planNote })),
        }),
      });
      setMessage(fmt(t.addedMissing, { n: added.length }));
      setShopKey((k) => k + 1);
    } catch (error) {
      setMessage(error.message);
    }
  }

  async function addMissingToShopping(recipe) {
    try {
      const added = await api("/shopping/from-recipe/", { method: "POST", body: JSON.stringify({ recipe }) });
      setMessage(fmt(t.addedMissing, { n: added.length }));
      setShopKey((k) => k + 1);
    } catch (error) {
      setMessage(error.message);
    }
  }

  async function buyMore(product) {
    try {
      await api("/shopping/", {
        method: "POST",
        body: JSON.stringify({ name: product.name, unit: product.unit || "none", quantity: null }),
      });
      setMessage(fmt(t.addedToShopping, { name: product.name }));
      setShopKey((k) => k + 1);
    } catch (error) {
      setMessage(error.message);
    }
  }

  async function rejectRecipe(recipe) {
    try {
      await api("/recipes/reject/", { method: "POST", body: JSON.stringify({ recipe }) });
      setResult((current) => current && { ...current, recipes: current.recipes.filter((r) => r.id !== recipe.id) });
      setSelectedRecipe(null);
      setMessage(t.rememberedNotForMe);
    } catch (error) {
      setMessage(error.message);
    }
  }

  async function repeatRecipe(rid) {
    try {
      const recipe = await api("/recipes/repeat/", {
        method: "POST",
        body: JSON.stringify({ rid, people: selectedPeople, lang: language }),
      });
      openRecipe(recipe);
    } catch (error) {
      setMessage(error.message);
    }
  }

  const sortedProducts = useMemo(
    () =>
      products
        .filter((p) => p.status !== "used")
        .sort((a, b) => (a.expiration_date || "9999-12-31").localeCompare(b.expiration_date || "9999-12-31")),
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
          {t.expiringWarning}
        </div>
      )}

      <section className="stats">
        <article>
          <BarChart3 size={22} />
          <span>{t.totalProducts}</span>
          <strong>{sortedProducts.length}</strong>
        </article>
        <article>
          <AlertTriangle size={22} />
          <span>{t.expiringSoon}</span>
          <strong>{dashboard?.expiring_count || 0}</strong>
        </article>
        <article>
          <ChefHat size={22} />
          <span>{t.myRecipes}</span>
          <strong>{myRecipes.length}</strong>
        </article>
      </section>

      <UseToday t={t} data={today} onSelect={openRecipe} />

      <CookPanel
        t={t}
        people={people}
        selectedPeople={selectedPeople}
        setSelectedPeople={setSelectedPeople}
        timeRange={timeRange}
        setTimeRange={setTimeRange}
        meal={meal}
        setMeal={setMeal}
        onSuggestAgain={() => generate(true)}
        wish={wish}
        setWish={setWish}
        result={result}
        loading={recipeLoading}
        onGenerate={() => generate(false)}
        onSelect={openRecipe}
        plan={plan}
        planning={planning}
        onPlan={() => makePlan(false)}
        planSettings={planSettings}
        setPlanSettings={setPlanSettings}
        onNewPlan={() => makePlan(true)}
        onReplace={replaceDish}
        replacing={replacing}
        onShopList={shopList}
      />

      {message && <p className="message">{message}</p>}

      <section className="layout">
        <ProductTable
          t={t}
          products={sortedProducts}
          productForm={productForm}
          setProductForm={setProductForm}
          onSubmit={saveProduct}
          onDelete={deleteProduct}
          onBuyMore={buyMore}
          api={api}
          language={language}
          setMessage={setMessage}
          onAdded={() => {
            loadProducts().catch(() => {});
            loadGraph().catch(() => {});
          }}
        />

        <aside className="panel side-panel">
          <PeoplePanel
            t={t}
            api={api}
            people={people}
            vocab={vocab}
            onChanged={() => loadGraph().catch((error) => setMessage(error.message))}
            setMessage={setMessage}
          />
          <h2>{t.useFirst}</h2>
          <ul className="simple-list">
            {(dashboard?.use_first || []).map((product) => (
              <li key={product.id}>{product.name} {t.expiresOn} {product.expiration_date}</li>
            ))}
          </ul>
          <GraphCard t={t} stats={graphStats} />
        </aside>
      </section>

      <section className="layout bottom-layout">
        <MyRecipes t={t} recipes={myRecipes} onRepeat={repeatRecipe} />
        <ShoppingPanel
          t={t}
          api={api}
          language={language}
          selectedPeople={selectedPeople}
          refreshKey={shopKey}
          setMessage={setMessage}
          onBought={() => {
            loadProducts().catch(() => {});
            loadGraph().catch(() => {});
            setShopKey((k) => k + 1);
          }}
        />
      </section>

      <RecipeDetailModal
        t={t}
        recipe={selectedRecipe}
        savedRid={selectedRecipe ? savedRids[selectedRecipe.id] : null}
        onClose={() => setSelectedRecipe(null)}
        onCook={(recipe) => setCooking(recipe)}
        onSave={saveRecipe}
        onReject={rejectRecipe}
        onShop={addMissingToShopping}
        onCookMode={(recipe) => setCookMode(recipe)}
        onServings={(n) => rescale(selectedRecipe, n, setSelectedRecipe)}
      />
      {cookMode && (
        <CookingMode
          t={t}
          recipe={cookMode}
          onClose={() => setCookMode(null)}
          onServings={(n) => rescale(cookMode, n, setCookMode)}
          onCooked={(recipe) => {
            setCookMode(null);
            setCooking(recipe);
          }}
        />
      )}
      {cooking && (
        <CookDialog t={t} recipe={cooking} busy={busy} onCancel={() => setCooking(null)} onConfirm={confirmCooked} />
      )}
    </main>
  );
}
