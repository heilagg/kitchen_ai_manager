import React, { useState } from "react";
import { Star } from "lucide-react";

// "I cooked this": confirm what is taken from the kitchen, optionally rate.
export default function CookDialog({ t, recipe, onCancel, onConfirm, busy }) {
  const initial = [];
  for (const item of recipe.ingredients) {
    for (const d of item.deduct || []) {
      if (d.amount === null || d.amount === undefined) continue;
      initial.push({ ...d, ingredient: item.name, checked: true });
    }
  }
  const [rows, setRows] = useState(initial);
  const [stars, setStars] = useState(0);

  function update(index, patch) {
    setRows(rows.map((row, i) => (i === index ? { ...row, ...patch } : row)));
  }

  return (
    <section className="modal-backdrop" onClick={onCancel}>
      <article className="recipe-detail cook-dialog" onClick={(e) => e.stopPropagation()}>
        <h2>{t.cookDialogTitle}</h2>
        <p>{rows.length ? t.cookDialogHint : t.nothingToDeduct}</p>
        <ul className="deduct-list">
          {rows.map((row, index) => (
            <li key={`${row.product_id}-${index}`}>
              <label>
                <input type="checkbox" checked={row.checked} onChange={(e) => update(index, { checked: e.target.checked })} />
                <span>{row.product_name}</span>
              </label>
              <input
                type="number"
                min="0"
                step="any"
                value={row.amount}
                disabled={!row.checked}
                onChange={(e) => update(index, { amount: e.target.value })}
              />
              <span className="unit">{row.unit === "none" ? "" : row.unit}</span>
            </li>
          ))}
        </ul>
        <div className="rating">
          <span>{t.rating}</span>
          {[1, 2, 3, 4, 5].map((n) => (
            <button type="button" key={n} className={`star ${n <= stars ? "on" : ""}`} onClick={() => setStars(n === stars ? 0 : n)}>
              <Star size={20} />
            </button>
          ))}
        </div>
        <div className="detail-actions">
          <button
            disabled={busy}
            onClick={() =>
              onConfirm({
                deductions: rows.filter((r) => r.checked && Number(r.amount) > 0).map((r) => ({ product_id: r.product_id, amount: Number(r.amount) })),
                stars: stars || null,
              })
            }
          >
            {t.confirmCooked}
          </button>
          <button className="secondary" onClick={onCancel}>{t.cancel}</button>
        </div>
      </article>
    </section>
  );
}
