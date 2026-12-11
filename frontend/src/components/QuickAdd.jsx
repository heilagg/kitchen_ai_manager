import React, { useRef, useState } from "react";
import { Camera, Sparkles, X } from "lucide-react";
import { unitValues } from "../i18n";

// One line of text or a photo -> editable preview -> add all.
export default function QuickAdd({ t, api, language, onAdded, setMessage }) {
  const [text, setText] = useState("");
  const [items, setItems] = useState([]);
  const [busy, setBusy] = useState(false);
  const fileRef = useRef(null);

  async function parseText(event) {
    event.preventDefault();
    if (!text.trim()) return;
    setBusy(true);
    try {
      const data = await api("/products/parse/", { method: "POST", body: JSON.stringify({ text, lang: language }) });
      setItems(data.items);
    } catch (error) {
      setMessage(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function parsePhoto(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    const form = new FormData();
    form.append("image", file);
    form.append("lang", language);
    setBusy(true);
    try {
      const data = await api("/products/parse-photo/", { method: "POST", body: form });
      setItems(data.items);
    } catch (error) {
      setMessage(error.message);
    } finally {
      setBusy(false);
      event.target.value = "";
    }
  }

  function update(index, patch) {
    setItems(items.map((item, i) => (i === index ? { ...item, ...patch } : item)));
  }

  async function addAll() {
    setBusy(true);
    try {
      const payload = items.map((item) => ({
        name: item.name,
        quantity: item.quantity === "" || item.quantity === null ? null : Number(item.quantity),
        unit: item.unit || "none",
        expiration_date: item.expiration_date || null,
      }));
      await api("/products/bulk/", { method: "POST", body: JSON.stringify({ items: payload }) });
      setItems([]);
      setText("");
      setMessage(t.quickAdded.replace("{n}", payload.length));
      onAdded();
    } catch (error) {
      setMessage(error.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="quick-add">
      <form className="quick-add-row" onSubmit={parseText}>
        <input value={text} placeholder={t.quickAddPlaceholder} onChange={(e) => setText(e.target.value)} />
        <button type="submit" disabled={busy}><Sparkles size={16} /> {t.quickAddParse}</button>
        <button type="button" className="secondary" disabled={busy} onClick={() => fileRef.current?.click()} title={t.photoAdd}>
          <Camera size={16} /> <span className="hide-mobile">{t.photoAdd}</span>
        </button>
        <input ref={fileRef} type="file" accept="image/*" capture="environment" hidden onChange={parsePhoto} />
      </form>
      {items.length > 0 && (
        <div className="quick-preview">
          <small className="muted">{t.quickPreviewHint}</small>
          {items.map((item, index) => (
            <div className="quick-item" key={index}>
              <input value={item.name} onChange={(e) => update(index, { name: e.target.value })} />
              <input type="number" min="0" step="any" value={item.quantity ?? ""} placeholder={t.quantity}
                onChange={(e) => update(index, { quantity: e.target.value })} />
              <select value={item.unit} onChange={(e) => update(index, { unit: e.target.value })}>
                {unitValues.map((unit) => <option value={unit} key={unit}>{t.unitOptions[unit]}</option>)}
              </select>
              <input type="date" value={item.expiration_date || ""} title={t.aiWillEstimate}
                onChange={(e) => update(index, { expiration_date: e.target.value })} />
              <span className={`tag ${item.ingredient ? "" : "dislike"}`}>{item.ingredient || "?"}</span>
              <button type="button" className="icon-only secondary" onClick={() => setItems(items.filter((_, i) => i !== index))}>
                <X size={14} />
              </button>
            </div>
          ))}
          <div className="detail-actions">
            <button onClick={addAll} disabled={busy}>{t.addAll}</button>
            <button className="secondary" onClick={() => setItems([])}>{t.cancel}</button>
          </div>
        </div>
      )}
    </div>
  );
}
