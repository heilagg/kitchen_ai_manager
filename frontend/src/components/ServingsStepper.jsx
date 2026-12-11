import React from "react";
import { Minus, Plus, Users } from "lucide-react";
import { MAX_SERVINGS } from "../servings";

export default function ServingsStepper({ t, value, onChange, busy }) {
  const n = Number(value) || 1;
  return (
    <div className={`servings-stepper ${busy ? "busy" : ""}`} aria-label={t.servingsLabel}>
      <Users size={16} />
      <button type="button" className="icon-only secondary" aria-label="-" disabled={n <= 1} onClick={() => onChange(n - 1)}>
        <Minus size={15} />
      </button>
      <strong>{n}</strong>
      <button type="button" className="icon-only secondary" aria-label="+" disabled={n >= MAX_SERVINGS} onClick={() => onChange(n + 1)}>
        <Plus size={15} />
      </button>
      <span>{t.servings}</span>
    </div>
  );
}
