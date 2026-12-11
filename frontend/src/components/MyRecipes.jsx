import React from "react";
import { Bookmark, Repeat, Star } from "lucide-react";
import { fmt } from "../i18n";

export default function MyRecipes({ t, recipes, onRepeat }) {
  return (
    <section className="panel">
      <h2>{t.myRecipes}</h2>
      {recipes.length === 0 && <p className="muted">{t.myRecipesEmpty}</p>}
      <ul className="my-recipes">
        {recipes.map((r) => (
          <li key={r.rid}>
            <div>
              <strong>{r.title}</strong>
              <div className="my-meta">
                {r.saved && <span><Bookmark size={13} /> {t.saved}</span>}
                {r.times_cooked > 0 && <span>{fmt(t.timesCooked, { n: r.times_cooked })}</span>}
                {r.last_cooked && <span>{r.last_cooked}</span>}
                {r.stars && <span className="stars">{Array.from({ length: r.stars }, (_, i) => <Star key={i} size={12} />)}</span>}
              </div>
            </div>
            <button className="secondary" onClick={() => onRepeat(r.rid)}>
              <Repeat size={15} /> {t.cookAgain}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
