import React from "react";
import { CalendarDays, ChefHat, Clock, ListPlus, RefreshCw, Shuffle, Snowflake, Users, WifiOff } from "lucide-react";
import GraphBadge from "./GraphBadge";
import { fmt } from "../i18n";

export const PLAN_MEALS = ["breakfast", "lunch", "dinner"];

export function coversText(t, plan) {
  return (plan?.covers || [])
    .map((c) => `${t.day} ${c.day} ${t.mealOptions[c.meal].toLowerCase()}`)
    .join(", ");
}

function grams(value) {
  if (!value) return "";
  return value >= 1000 ? `${Math.round(value / 100) / 10} kg` : `${Math.round(value / 5) * 5 || Math.round(value)} g`;
}

// Settings: which meals, cook every day or batch cooking. People = the "Cooking for" chips above.
export function PlanControls({ t, settings, setSettings, onPlan, planning, disabled }) {
  function toggleMeal(meal) {
    const meals = settings.meals.includes(meal) ? settings.meals.filter((m) => m !== meal) : [...settings.meals, meal];
    if (meals.length) setSettings({ ...settings, meals });
  }
  return (
    <div className="plan-controls">
      <span className="control-label"><CalendarDays size={15} /> {t.planSettings}</span>
      <div className="chip-row">
        {PLAN_MEALS.map((meal) => (
          <label key={meal} className={`chip check ${settings.meals.includes(meal) ? "on" : ""}`}>
            <input type="checkbox" checked={settings.meals.includes(meal)} onChange={() => toggleMeal(meal)} />
            {t.mealOptions[meal]}
          </label>
        ))}
      </div>
      <div className="chip-row">
        {["daily", "batch"].map((mode) => (
          <button
            type="button"
            key={mode}
            className={`chip ${settings.mode === mode ? "on" : ""}`}
            onClick={() => setSettings({ ...settings, mode })}
            title={t.planModeHint[mode]}
          >
            {t.planModes[mode]}
          </button>
        ))}
      </div>
      <button className="secondary" onClick={onPlan} disabled={disabled}>
        <CalendarDays size={17} />
        {planning ? t.planning : t.planDays}
      </button>
    </div>
  );
}

export default function PlanView({ t, plan, onSelect, onShopList, onNewPlan, onReplace, busy, replacing }) {
  if (!plan) return null;
  const people = plan.settings?.people?.length || 1;
  return (
    <div className="plan-view">
      <h3>
        <CalendarDays size={18} /> {fmt(t.planTitleN, { days: plan.settings.days })}
        <small className="muted"> · {t.planModes[plan.settings.mode]} · <Users size={13} /> {people}</small>
      </h3>
      {plan.mode === "offline" && (
        <div className="offline-note">
          <WifiOff size={16} />
          {plan.notice === "no_key" ? t.offlineNoKey : t.offlineFailed}
        </div>
      )}

      <div className="plan-grid" style={{ "--cols": plan.settings.meals.length }}>
        <span />
        {plan.settings.meals.map((meal) => <strong key={meal}>{t.mealOptions[meal]}</strong>)}
        {plan.days.map((row) => (
          <React.Fragment key={row.day}>
            <strong>{t.day} {row.day}</strong>
            {row.meals.map((cell) => (
              <button
                type="button"
                key={cell.meal}
                className={`plan-cell ${cell.dish === null ? "empty" : cell.cook_now ? "cook" : "leftover"}`}
                onClick={() => cell.dish !== null && onSelect(plan.dishes[cell.dish])}
                disabled={cell.dish === null}
              >
                <span>{cell.title || t.planNoDish}</span>
                {cell.dish !== null && <small>{cell.cook_now ? t.planCookNow : t.planLeftover}</small>}
              </button>
            ))}
          </React.Fragment>
        ))}
      </div>

      <div className="recipe-grid">
        {plan.dishes.map((recipe, index) => (
          <article key={`${recipe.id}-${index}`} className={`recipe-card status-${recipe.graph?.status}`}>
            <div className="recipe-card-body" onClick={() => onSelect(recipe)}>
              <div className="recipe-card-top">
                <ChefHat size={20} />
                <span className="source">{fmt(t.planCookOn, { day: recipe.plan.cook_day })}</span>
              </div>
              <h3>{recipe.title}</h3>
              <p className="plan-eats">{t.planEats}: {coversText(t, recipe.plan)}</p>
              <div className="recipe-meta">
                <span><Users size={15} /> {recipe.plan.servings} {t.servings}</span>
                <span><Clock size={15} /> {recipe.cook_time_minutes} {t.min}</span>
                <span><Snowflake size={15} /> {fmt(t.planKeepsUntil, { day: recipe.plan.keeps_until })}</span>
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
              <button type="button" className="link-button" onClick={() => onReplace(index)} disabled={busy}>
                <Shuffle size={14} /> {replacing === index ? t.planReplacing : t.planReplace}
              </button>
            </div>
          </article>
        ))}
      </div>
      {plan.empty?.length > 0 && <p className="muted">{t.planEmptySlots}</p>}

      <div className="plan-shopping">
        <strong>{t.planShopping}:</strong>{" "}
        {plan.shopping.length === 0
          ? t.planNothingToBuy
          : plan.shopping.map((s) => `${s.name}${s.amount_g ? ` ${grams(s.amount_g)}` : ""}`).join(", ")}
      </div>
      <div className="detail-actions">
        {plan.shopping.length > 0 && (
          <button className="secondary" onClick={() => onShopList(plan.shopping)} disabled={busy}>
            <ListPlus size={15} /> {t.planAddAll}
          </button>
        )}
        <button className="secondary" onClick={onNewPlan} disabled={busy}>
          <RefreshCw size={15} /> {busy && replacing === null ? t.planning : t.planNew}
        </button>
      </div>
    </div>
  );
}
