export function amountText(product, t) {
  if (product.quantity === null || product.quantity === undefined) return t.notSpecified;
  const unit = product.unit && product.unit !== "none" ? t.unitOptions[product.unit] : "";
  return `${Number(product.quantity)} ${unit}`.trim();
}

export function nutritionText(nutrition) {
  if (!nutrition) return "";
  if (nutrition.protein === null || nutrition.protein === undefined) return `${nutrition.calories} kcal`;
  return `${nutrition.calories} kcal | P ${nutrition.protein}g | F ${nutrition.fat}g | C ${nutrition.carbs}g`;
}

export function numberValue(value) {
  return value ?? 0;
}

export function money(value) {
  return `$${Number(value || 0).toFixed(4)}`;
}

export function barWidth(count, rows) {
  const max = Math.max(...rows.map((item) => item.count), 1);
  return `${Math.max(6, (count / max) * 100)}%`;
}
