import React, { useState } from "react";
import { Bookmark, BookmarkCheck, Clock, CookingPot, ListPlus, ThumbsDown } from "lucide-react";
import GraphBadge from "./GraphBadge";
import { WhyPanel } from "./GraphPath";
import { fmt } from "../i18n";
import { nutritionText } from "../utils";
import { amountDisplay, totals } from "../servings";
import ServingsStepper from "./ServingsStepper";
import { coversText } from "./PlanView";

function availabilityText(t, item) {
  switch (item.availability) {
    case "have":
      return item.expiring_days !== null && item.expiring_days !== undefined
        ? `${t.availHave}, ${fmt(t.expiresIn, { n: item.expiring_days })}`
        : t.availHave;
    case "low":
      return t.availLow;
    case "staple":
      return t.availStaple;
    case "substitute":
      return `${t.availSubstitute} ${item.substitute?.product} ×${item.substitute?.ratio}`;
    default:
      return t.availBuy;
  }
}

export default function RecipeDetailModal({ t, recipe, onClose, onCook, onSave, onReject, onShop, onCookMode, onServings, savedRid }) {
  const [showWhy, setShowWhy] = useState(true);
  if (!recipe) return null;
  const blocked = recipe.graph?.status === "blocked";
  const isSaved = Boolean(savedRid);
  const pending = Boolean(recipe._pending);
  const sum = totals(recipe);

  return (
    <section className="modal-backdrop" onClick={onClose}>
      <article className="recipe-detail" onClick={(event) => event.stopPropagation()}>
        <button className="close-button" onClick={onClose}>{t.close}</button>
        <h2>{recipe.title}</h2>
        <GraphBadge t={t} graph={recipe.graph} />
        <div className="recipe-meta">
          <span><Clock size={15} /> {recipe.cook_time_minutes} {t.min}</span>
          <span>{recipe.difficulty}</span>
          {recipe.serving_weight_g ? <span>{recipe.serving_weight_g} {t.gPerServing}</span> : null}
        </div>
        {recipe.plan && (
          <p className="plan-note">
            {fmt(t.planCookOn, { day: recipe.plan.cook_day })} · {t.planEats}: {coversText(t, recipe.plan)}
            {recipe.plan.keeps_until ? ` · ${fmt(t.planKeepsUntil, { day: recipe.plan.keeps_until })}` : ""}
          </p>
        )}
        {onServings && (
          <div className="servings-row">
            <ServingsStepper t={t} value={recipe.servings} onChange={onServings} busy={pending} />
            <small className="muted">
              {fmt(t.totalDish, { g: sum.weight })}{sum.kcal ? ` · ${sum.kcal} kcal` : ""}
              {pending ? ` · ${t.checkingHome}` : ""}
            </small>
          </div>
        )}
        {recipe.nutrition_per_serving?.calories && (
          <div className="nutrition-grid">
            {recipe.nutrition_per_100g && (
              <div>
                <strong>{t.nutrition100}</strong>
                <span>{nutritionText(recipe.nutrition_per_100g)}</span>
              </div>
            )}
            <div>
              <strong>{t.nutritionServing}</strong>
              <span>
                {recipe.nutrition_per_serving.protein === null
                  ? `${recipe.nutrition_per_serving.calories} kcal`
                  : nutritionText(recipe.nutrition_per_serving)}
              </span>
            </div>
          </div>
        )}

        <div className="detail-actions">
          <button onClick={() => onCook(recipe)} disabled={blocked || pending}>
            <CookingPot size={17} /> {t.cookedIt}
          </button>
          <button className="secondary" onClick={() => onSave(recipe)} disabled={blocked || isSaved}>
            {isSaved ? <BookmarkCheck size={17} /> : <Bookmark size={17} />} {isSaved ? t.saved : t.save}
          </button>
          {recipe.ingredients.some((i) => ["buy", "low"].includes(i.availability) && !i.optional) && (
            <button className="secondary" onClick={() => onShop(recipe)} disabled={pending}>
              <ListPlus size={17} /> {t.addMissing}
            </button>
          )}
          {onCookMode && (
            <button className="secondary" onClick={() => onCookMode(recipe)}>
              <CookingPot size={17} /> {t.cookingMode}
            </button>
          )}
          <button className="secondary danger" onClick={() => onReject(recipe)}>
            <ThumbsDown size={17} /> {t.notForMe}
          </button>
          <button className="link-button" onClick={() => setShowWhy(!showWhy)}>
            {showWhy ? t.hideWhy : t.why}
          </button>
        </div>
        {showWhy && <WhyPanel t={t} graph={recipe.graph} />}

        <h3>{t.ingredients}</h3>
        <ul className="ingredient-list">
          {recipe.ingredients.map((item, index) => (
            <li key={`${item.name}-${index}`} className={`avail-${item.availability}`}>
              <span className="ing-name">
                {item.name}
                {item.replaced && <s> {item.replaced}</s>}
              </span>
              <span className="ing-amount">{amountDisplay(item, t)}</span>
              <span className="ing-avail">{availabilityText(t, item)}</span>
            </li>
          ))}
        </ul>
        <h3>{t.detailedSteps}</h3>
        <ol className="steps">
          {recipe.detailed_steps.map((step, index) => (
            <li key={index}>{step}</li>
          ))}
        </ol>
      </article>
    </section>
  );
}
