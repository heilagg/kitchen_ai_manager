import React from "react";
import { Clock, Sun } from "lucide-react";

export default function UseToday({ t, data, onSelect }) {
  if (!data?.items?.length) return null;
  return (
    <section className="use-today">
      <div className="use-today-head">
        <Sun size={18} />
        <strong>{t.useToday}:</strong>
        {data.items.map((item) => (
          <span key={item.product_id} className="tag allergy">
            {item.name} · {item.days_left <= 0 ? t.today : t.tomorrow}
          </span>
        ))}
      </div>
      {data.ideas.length > 0 && (
        <div className="use-today-ideas">
          <span className="muted">{t.quickIdeas}:</span>
          {data.ideas.map((recipe) => (
            <button key={recipe.id} className="secondary" onClick={() => onSelect(recipe)}>
              {recipe.title} <Clock size={13} /> {recipe.cook_time_minutes} {t.min}
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
