// Servings: instant local scaling for display; the backend re-checks what is at home.
export const MAX_SERVINGS = 20;

export function clampServings(n) {
  return Math.max(1, Math.min(MAX_SERVINGS, Math.round(Number(n) || 1)));
}

export function scaleLocal(recipe, servings) {
  const n = clampServings(servings);
  const base = Number(recipe.base_servings || recipe.servings) || 2;
  return {
    ...recipe,
    base_servings: base,
    servings: n,
    _pending: true,
    ingredients: recipe.ingredients.map((item) => {
      const baseG = item.base_amount_g ?? Number(item.amount_g || 0);
      return {
        ...item,
        base_amount_g: baseG,
        base_amount: item.base_amount ?? item.amount,
        amount_g: Math.round(baseG * (n / base) * 10) / 10,
      };
    }),
  };
}

function roundGrams(g) {
  return g < 10 ? Math.max(1, Math.round(g)) : Math.round(g / 5) * 5;
}

function num(value) {
  return Number.isInteger(value) ? String(value) : value.toFixed(1).replace(/\.0$/, "");
}

// Friendly amount: pieces to 0.5 (eggs to whole ones) with "≈" when rounded; grams to 5 g.
export function amountDisplay(item, t) {
  const g = Number(item.amount_g || 0);
  if (!g) return item.base_amount ?? item.amount ?? "";
  const piece = Number(item.piece_g || 0);
  if (piece >= 30 && g >= piece * 0.4) {
    const exact = g / piece;
    const whole = item.graph_name === "Eggs";
    const pcs = whole ? Math.max(1, Math.round(exact)) : Math.max(0.5, Math.round(exact * 2) / 2);
    const approx = Math.abs(pcs - exact) / exact > 0.04;
    return `${approx ? "≈ " : ""}${num(pcs)} ${t.pcsShort} (${roundGrams(g)} ${t.gShort})`;
  }
  const rounded = roundGrams(g);
  return `${Math.abs(rounded - g) / g > 0.1 ? "≈ " : ""}${rounded} ${t.gShort}`;
}

export function totals(recipe) {
  const n = Number(recipe.servings) || 1;
  const weight = recipe.serving_weight_g
    ? recipe.serving_weight_g * n
    : recipe.ingredients.reduce((sum, item) => sum + Number(item.amount_g || 0), 0);
  const kcal = recipe.nutrition_per_serving?.calories ? recipe.nutrition_per_serving.calories * n : null;
  return { weight: Math.round(weight / 10) * 10, kcal: kcal ? Math.round(kcal) : null };
}
