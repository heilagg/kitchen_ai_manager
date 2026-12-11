import React from "react";
import { ChefHat, Clock } from "lucide-react";
import { nutritionText } from "../utils";

export default function RecipeGrid({ t, recipes, recipeLoading, onGenerate, onSelect }) {
  return (
    <section className="panel">
      <div className="section-title">
        <h2>{t.aiRecipes}</h2>
        <button onClick={onGenerate} disabled={recipeLoading}>
          <ChefHat size={17} />
          {recipeLoading ? t.generating : t.generate}
        </button>
      </div>
      <div className="recipe-grid">
        {recipes.map((recipe) => (
          <article key={recipe.id} className="recipe-card" onClick={() => onSelect(recipe)}>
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
  );
}
