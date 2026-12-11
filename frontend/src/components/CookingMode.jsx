import React, { useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, ListChecks, Pause, Play, Timer, X } from "lucide-react";
import ServingsStepper from "./ServingsStepper";
import { amountDisplay } from "../servings";

// "10 minutes", "3-4 min", "1 hour", "25 мин", "2 часа" -> seconds (upper bound of a range)
export function findTimer(step) {
  const match = step.match(/(\d+)(?:\s*[-–]\s*(\d+))?\s*(minutes?|mins?|min\b|мин\w*|hours?|час\w*)/i);
  if (!match) return null;
  const value = Number(match[2] || match[1]);
  const isHour = /^(hour|час)/i.test(match[3]);
  return value * (isHour ? 3600 : 60);
}

function formatTime(seconds) {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
}

function beep() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    [0, 0.4, 0.8].forEach((delay) => {
      const osc = ctx.createOscillator();
      osc.frequency.value = 880;
      osc.connect(ctx.destination);
      osc.start(ctx.currentTime + delay);
      osc.stop(ctx.currentTime + delay + 0.25);
    });
  } catch {
    /* audio not available */
  }
  if (navigator.vibrate) navigator.vibrate([300, 150, 300]);
}

export default function CookingMode({ t, recipe, onClose, onCooked, onServings }) {
  const [showIngredients, setShowIngredients] = useState(false);
  const steps = recipe.detailed_steps || [];
  const [index, setIndex] = useState(0);
  const [left, setLeft] = useState(null);
  const [running, setRunning] = useState(false);
  const wakeLock = useRef(null);

  // Keep the screen on while cooking (Screen Wake Lock API, if the browser has it).
  useEffect(() => {
    async function lock() {
      try {
        if ("wakeLock" in navigator && document.visibilityState === "visible") {
          wakeLock.current = await navigator.wakeLock.request("screen");
        }
      } catch {
        /* not allowed: fine */
      }
    }
    lock();
    document.addEventListener("visibilitychange", lock);
    return () => {
      document.removeEventListener("visibilitychange", lock);
      wakeLock.current?.release?.().catch(() => {});
    };
  }, []);

  useEffect(() => {
    if (!running) return undefined;
    const id = setInterval(() => {
      setLeft((value) => {
        if (value <= 1) {
          setRunning(false);
          beep();
          return 0;
        }
        return value - 1;
      });
    }, 1000);
    return () => clearInterval(id);
  }, [running]);

  const stepTimer = findTimer(steps[index] || "");
  useEffect(() => {
    setRunning(false);
    setLeft(null);
  }, [index]);

  return (
    <section className="cooking-mode">
      <header>
        <strong>{recipe.title}</strong>
        <button className="icon-only secondary" onClick={onClose}><X size={20} /></button>
      </header>
      <div className="cooking-tools">
        {onServings && <ServingsStepper t={t} value={recipe.servings} onChange={onServings} busy={recipe._pending} />}
        <button className="secondary" onClick={() => setShowIngredients(!showIngredients)}>
          <ListChecks size={18} /> {t.ingredients}
        </button>
      </div>
      {showIngredients && (
        <ul className="cooking-ingredients">
          {recipe.ingredients.map((item, i) => (
            <li key={`${item.name}-${i}`}><span>{item.name}</span><strong>{amountDisplay(item, t)}</strong></li>
          ))}
        </ul>
      )}
      <div className="cooking-progress">
        {steps.map((_, i) => <span key={i} className={i <= index ? "done" : ""} />)}
      </div>
      <div className="cooking-step">
        <small>{t.step} {index + 1} / {steps.length}</small>
        <p>{steps[index]}</p>
        {stepTimer && (
          <div className="cooking-timer">
            <Timer size={28} />
            <span className="time">{formatTime(left ?? stepTimer)}</span>
            {!running ? (
              <button onClick={() => { setLeft(left || stepTimer); setRunning(true); }}><Play size={20} /> {t.startTimer}</button>
            ) : (
              <button className="secondary" onClick={() => setRunning(false)}><Pause size={20} /> {t.pause}</button>
            )}
          </div>
        )}
      </div>
      <footer>
        <button className="secondary" disabled={index === 0} onClick={() => setIndex(index - 1)}><ChevronLeft size={22} /> {t.back}</button>
        {index < steps.length - 1 ? (
          <button onClick={() => setIndex(index + 1)}>{t.next} <ChevronRight size={22} /></button>
        ) : (
          <button onClick={() => onCooked(recipe)} disabled={recipe._pending}>{t.cookedIt}</button>
        )}
      </footer>
    </section>
  );
}
