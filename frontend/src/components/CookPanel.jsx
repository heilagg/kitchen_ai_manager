import React, { useState } from "react";
import { CalendarDays, ChefHat, Clock, Network, RefreshCw, WifiOff } from "lucide-react";
import PlanView, { PlanControls } from "./PlanView";
import GraphBadge from "./GraphBadge";
import { WhyPanel } from "./GraphPath";
import { nutritionText } from "../utils";
import { fmt } from "../i18n";

export const TIME_OPTIONS = ["", "0-20", "20-40", "40-60", "60-120"];
export const MEAL_OPTIONS = ["", "breakfast", "lunch", "dinner"];

export default function CookPanel({
  t,
  people,
  selectedPeople,
  setSelectedPeople,
  timeRange,
  setTimeRange,
  meal,
  setMeal,
  onSuggestAgain,
  wish,
  setWish,
  result,
  loading,
  onGenerate,
  onSelect,
  plan,
  planning,
  onPlan,
  planSettings,
  setPlanSettings,
  onNewPlan,
  onReplace,
  replacing,
  onShopList,
}) {
  const [openWhy, setOpenWhy] = useState(null);

  function togglePerson(pid) {
    setSelectedPeople((current) =>
      current.includes(pid) ? current.filter((p) => p !== pid) : [...current, pid]
    );
  }

  const ctx = result?.context;
  return (
    <section className="panel cook-panel">
      <div className="section-title">
        <h2>{t.cookTitle}</h2>
      </div>

      <div className="cook-controls">
        <div className="control-group">
          <span className="control-label">{t.cookingFor}</span>
          <div className="chip-row">
            {people.map((person) => (
              <button
                type="button"
                key={person.pid}
                className={`chip ${selectedPeople.includes(person.pid) ? "on" : ""}`}
                onClick={() => togglePerson(person.pid)}
                title={[...person.allergies, ...person.diets].join(", ")}
              >
                {person.is_self ? `${person.name} (${t.me})` : person.name}
                {person.allergies.length > 0 && <em> · {person.allergies.join(", ")}</em>}
              </button>
            ))}
          </div>
        </div>
        <div className="control-group">
          <span className="control-label">{t.timeLimit}</span>
          <div className="chip-row">
            {TIME_OPTIONS.map((value) => (
              <button
                type="button"
                key={value || "any"}
                className={`chip ${timeRange === value ? "on" : ""}`}
                onClick={() => setTimeRange(value)}
              >
                {t.timeOptions[value || "any"]}
              </button>
            ))}
          </div>
        </div>
        <div className="control-group">
          <span className="control-label">{t.mealLabel}</span>
          <div className="chip-row">
            {MEAL_OPTIONS.map((value) => (
              <button
                type="button"
                key={value || "any"}
                className={`chip ${meal === value ? "on" : ""}`}
                onClick={() => setMeal(value)}
              >
                {t.mealOptions[value || "any"]}
              </button>
            ))}
          </div>
        </div>
        <div className="control-group wish-row">
          <input value={wish} maxLength={200} placeholder={t.wishPlaceholder} onChange={(e) => setWish(e.target.value)} />
          <button onClick={onGenerate} disabled={loading || planning}>
            <ChefHat size={17} />
            {loading ? t.thinking : t.suggest}
          </button>
        </div>
        <PlanControls
          t={t}
          settings={planSettings}
          setSettings={setPlanSettings}
          onPlan={onPlan}
          planning={planning && replacing === null}
          disabled={loading || planning}
        />
      </div>

      {ctx && (
        <div className="context-line">
          <Network size={16} />
          <strong>{t.contextLine}:</strong>
          <span>{ctx.products} {t.ctxProducts}</span>
          <span>{ctx.expiring.length} {t.ctxExpiring}</span>
          {ctx.allergens.length > 0 && <span>{ctx.allergens.join(", ")}: {ctx.forbidden_count} {t.ctxForbidden}</span>}
          <span>{ctx.substitutes_at_home} {t.ctxSubs}</span>
          {ctx.recently_cooked.length > 0 && <span>{ctx.recently_cooked.length} {t.ctxRecent}</span>}
        </div>
      )}
      {result?.fewer && (
        <div className="offline-note">
          {fmt(t.fewerRecipes, { n: result.recipes.length })}
        </div>
      )}
      {result?.mode === "offline" && (
        <div className="offline-note">
          <WifiOff size={16} />
          {result.notice === "no_key" ? t.offlineNoKey : t.offlineFailed}
        </div>
      )}

      <PlanView
        t={t}
        plan={plan}
        onSelect={onSelect}
        onShopList={onShopList}
        onNewPlan={onNewPlan}
        onReplace={onReplace}
        busy={planning}
        replacing={replacing}
      />

      <div className="recipe-grid">
        {(result?.recipes || []).map((recipe) => (
          <article key={recipe.id} className={`recipe-card status-${recipe.graph?.status}`}>
            <div onClick={() => onSelect(recipe)} className="recipe-card-body">
              <div className="recipe-card-top">
                <ChefHat size={22} />
                <span className={`source source-${recipe.source}`}>
                  {recipe.source === "seed" ? t.sourceSeed : recipe.source === "user" ? t.sourceUser : t.sourceAi}
                </span>
              </div>
              <h3>{recipe.title}</h3>
              {recipe.short_description && <p>{recipe.short_description}</p>}
              <div className="recipe-meta">
                <span><Clock size={15} /> {recipe.cook_time_minutes} {t.min}</span>
                <span>{recipe.difficulty}</span>
                {recipe.nutrition_per_serving?.calories && (
                  <span>{nutritionText(recipe.nutrition_per_serving)} {t.perServing}</span>
                )}
              </div>
              {recipe.graph?.used_expiring?.length > 0 && (
                <small className="uses-expiring">{t.usesExpiring}: {recipe.graph.used_expiring.join(", ")}</small>
              )}
              {recipe.graph?.missing?.length > 0 && (
                <small className="missing-line">{t.missingLabel}: {recipe.graph.missing.join(", ")}</small>
              )}
            </div>
            <div className="badge-row">
              <GraphBadge t={t} graph={recipe.graph} />
              <button
                type="button"
                className="link-button"
                onClick={() => setOpenWhy(openWhy === recipe.id ? null : recipe.id)}
              >
                {openWhy === recipe.id ? t.hideWhy : t.why}
              </button>
            </div>
            {openWhy === recipe.id && <WhyPanel t={t} graph={recipe.graph} />}
          </article>
        ))}
      </div>
      {result?.recipes?.length > 0 && (
        <div className="again-row">
          <button className="secondary" onClick={onSuggestAgain} disabled={loading || planning}>
            <RefreshCw size={16} /> {loading ? t.thinking : t.suggestAgain}
          </button>
        </div>
      )}
    </section>
  );
}
