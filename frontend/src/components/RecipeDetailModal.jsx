import React from "react";
import { Clock } from "lucide-react";
import { nutritionText } from "../utils";

export default function RecipeDetailModal({ t, recipe, onClose }) {
  if (!recipe) return null;

  return (
    <section className="modal-backdrop" onClick={onClose}>
      <article className="recipe-detail" onClick={(event) => event.stopPropagation()}>
        <button className="close-button" onClick={onClose}>{t.close}</button>
        <h2>{recipe.title}</h2>
        <div className="recipe-meta">
          <span><Clock size={15} /> {recipe.cook_time_minutes} min</span>
          <span>{recipe.difficulty}</span>
          <span>{recipe.servings} {t.servings}</span>
          <span>{recipe.serving_weight_g} {t.gPerServing}</span>
        </div>
        <div className="nutrition-grid">
          <div>
            <strong>{t.nutrition100}</strong>
            <span>{nutritionText(recipe.nutrition_per_100g)}</span>
          </div>
          <div>
            <strong>{t.nutritionServing}</strong>
            <span>{nutritionText(recipe.nutrition_per_serving)}</span>
          </div>
        </div>
        <h3>{t.ingredients}</h3>
        <div className="ingredient-tags">
          {recipe.ingredients.map((item) => (
            <span className={`ingredient ${item.status}`} key={`detail-${item.name}`}>
              {item.name} - {item.amount}
            </span>
          ))}
        </div>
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
