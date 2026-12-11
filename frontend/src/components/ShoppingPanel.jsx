import React, { useEffect, useState } from "react";
import { Check, CheckCheck, Eraser, Plus, ShoppingCart, Sparkles, X } from "lucide-react";
import { fmt } from "../i18n";

export default function ShoppingPanel({ t, api, language, selectedPeople, refreshKey, onBought, setMessage }) {
  const [items, setItems] = useState([]);
  const [unlock, setUnlock] = useState(null);
  const [name, setName] = useState("");
  const [confirmAll, setConfirmAll] = useState(false);
  const [busy, setBusy] = useState(false);

  async function load() {
    setItems(await api("/shopping/"));
  }

  async function loadUnlock() {
    const people = encodeURIComponent(selectedPeople.join(","));
    setUnlock(await api(`/shopping/unlock/?people=${people}&lang=${language}`));
  }

  useEffect(() => {
    load().catch((e) => setMessage(e.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [refreshKey]);

  useEffect(() => {
    if (selectedPeople.length) loadUnlock().catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedPeople.join(","), refreshKey, language]);

  async function add(itemName) {
    if (!itemName.trim()) return;
    await api("/shopping/", { method: "POST", body: JSON.stringify({ name: itemName.trim(), unit: "none" }) });
    load();
  }

  // Free text, same parser as quick add: "milk 1 l, 10 eggs"
  async function addText(event) {
    event.preventDefault();
    if (!name.trim()) return;
    setBusy(true);
    try {
      const data = await api("/shopping/add-text/", { method: "POST", body: JSON.stringify({ text: name, lang: language }) });
      setName("");
      setMessage(fmt(t.shoppingAdded, { n: data.items.length }));
      load();
    } catch (error) {
      setMessage(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function bought(item) {
    await api(`/shopping/${item.id}/bought/`, { method: "POST", body: JSON.stringify({}) });
    setMessage(fmt(t.boughtDone, { name: item.name }));
    load();
    onBought();
  }

  async function boughtAll() {
    setBusy(true);
    try {
      const data = await api("/shopping/bought-all/", { method: "POST", body: JSON.stringify({}) });
      setConfirmAll(false);
      setMessage(fmt(t.boughtAllDone, { n: data.count }));
      load();
      onBought();
    } catch (error) {
      setMessage(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function clearBought() {
    await api("/shopping/clear-bought/", { method: "POST", body: JSON.stringify({}) });
    load();
  }

  const open = items.filter((i) => !i.bought);
  const done = items.filter((i) => i.bought);

  async function remove(item) {
    await api(`/shopping/${item.id}/`, { method: "DELETE" });
    load();
  }

  return (
    <section className="panel shopping-panel">
      <h2><ShoppingCart size={18} /> {t.shoppingList}</h2>
      {items.length === 0 && <p className="muted">{t.shoppingEmpty}</p>}
      <ul className="shopping-list">
        {items.map((item) => (
          <li key={item.id} className={item.bought ? "is-bought" : ""}>
            {item.bought ? (
              <span className="icon-only bought-mark" title={t.boughtMark}><Check size={15} /></span>
            ) : (
              <button className="icon-only" onClick={() => bought(item)} title={t.bought}><Check size={15} /></button>
            )}
            <span className="shop-name">
              {item.name}
              {item.quantity ? <small> {Number(item.quantity)} {item.unit === "none" ? "" : item.unit}</small> : null}
              {item.note && <small className="muted"> · {item.note}</small>}
            </span>
            <button className="icon-only secondary" onClick={() => remove(item)} title={t.delete}><X size={14} /></button>
          </li>
        ))}
      </ul>
      {(open.length > 0 || done.length > 0) && (
        <div className="shopping-actions">
          {open.length > 0 && !confirmAll && (
            <button onClick={() => setConfirmAll(true)} disabled={busy}><CheckCheck size={15} /> {t.boughtAll}</button>
          )}
          {done.length > 0 && !confirmAll && (
            <button className="secondary" onClick={clearBought}><Eraser size={15} /> {t.clearBought}</button>
          )}
        </div>
      )}
      {confirmAll && (
        <div className="inline-confirm" role="alertdialog">
          <span>{fmt(t.boughtAllConfirm, { n: open.length })}</span>
          <div className="detail-actions">
            <button onClick={boughtAll} disabled={busy}>{t.boughtAllYes}</button>
            <button className="secondary" onClick={() => setConfirmAll(false)} disabled={busy}>{t.cancel}</button>
          </div>
        </div>
      )}
      <form className="quick-add-row two" onSubmit={addText}>
        <input value={name} placeholder={t.shoppingAddPlaceholder} onChange={(e) => setName(e.target.value)} />
        <button type="submit" disabled={busy} title={t.addToList}><Plus size={15} /></button>
      </form>
      {unlock?.items?.length > 0 && (
        <div className="unlock">
          <h3><Sparkles size={16} /> {fmt(t.unlockTitle, { n: unlock.total_unlocked })}</h3>
          {unlock.items.map((pick) => (
            <div className="unlock-item" key={pick.ingredient}>
              <div>
                <strong>{pick.ingredient}</strong>
                <small className="muted"> {pick.unlocks.length ? `→ ${pick.unlocks.join(", ")}` : t.neededTogether}</small>
              </div>
              <button className="secondary" onClick={() => add(pick.ingredient)}><Plus size={14} /> {t.addToList}</button>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
