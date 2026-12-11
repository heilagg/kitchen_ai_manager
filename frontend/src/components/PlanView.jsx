import React from "react";
import { CalendarDays, Clock, ListPlus } from "lucide-react";
import GraphBadge from "./GraphBadge";

export default function PlanView({ t, plan, onSelect, onShopAll }) {
  if (!plan) return null;
  return (
    <div className="plan-view">
      <h3><CalendarDays size={18} /> {t.planTitle}</h3>
      <div className="recipe-grid">
        {plan.days.map(({ day, recipe }) => (
          <article key={recipe.id} className="recipe-card" onClick={() => onSelect(recipe)}>
            <span className="source">{t.day} {day}</span>
            <h3>{recipe.title}</h3>
            <div className="recipe-meta"><span><Clock size={15} /> {recipe.cook_time_minutes} {t.min}</span></div>
            {recipe.graph?.used_expiring?.length > 0 && (
              <small className="uses-expiring">{t.usesExpiring}: {recipe.graph.used_expiring.join(", ")}</small>
            )}
            <GraphBadge t={t} graph={recipe.graph} />
          </article>
        ))}
      </div>
      <div className="plan-shopping">
        <strong>{t.planShopping}:</strong>{" "}
        {plan.shopping.length === 0
          ? t.planNothingToBuy
          : plan.shopping.map((s) => `${s.name}${s.amount_g ? ` (${Math.round(s.amount_g)} g)` : ""}`).join(", ")}
        {plan.shopping.length > 0 && (
          <button className="secondary" onClick={() => onShopAll(plan.days.map((d) => d.recipe))}>
            <ListPlus size={15} /> {t.addMissing}
          </button>
        )}
      </div>
    </div>
  );
}
