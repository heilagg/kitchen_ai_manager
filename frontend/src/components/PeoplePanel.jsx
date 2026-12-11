import React, { useState } from "react";
import { Pencil, Trash2, UserPlus } from "lucide-react";
import { fmt } from "../i18n";

const EMPTY = { pid: null, name: "", allergies: [], diets: [], dislikes: "", otherAllergy: "" };

export default function PeoplePanel({ t, api, people, vocab, onChanged, setMessage }) {
  const [form, setForm] = useState(null);

  function edit(person) {
    setForm({
      pid: person.pid,
      name: person.name,
      allergies: person.allergies,
      diets: person.diets,
      dislikes: person.dislikes.join(", "),
      otherAllergy: "",
      isSelf: person.is_self,
    });
  }

  function toggle(key, value) {
    const list = form[key];
    setForm({ ...form, [key]: list.includes(value) ? list.filter((v) => v !== value) : [...list, value] });
  }

  async function submit(event) {
    event.preventDefault();
    const payload = {
      name: form.name,
      allergies: [...form.allergies, ...(form.otherAllergy ? [form.otherAllergy] : [])],
      diets: form.diets,
      dislikes: form.dislikes.split(",").map((s) => s.trim()).filter(Boolean),
    };
    try {
      const result = await api(form.pid ? `/people/${encodeURIComponent(form.pid)}/` : "/people/", {
        method: form.pid ? "PUT" : "POST",
        body: JSON.stringify(payload),
      });
      setMessage(result.unmatched?.length ? fmt(t.unmatchedNote, { list: result.unmatched.join(", ") }) : "");
      setForm(null);
      onChanged();
    } catch (error) {
      setMessage(error.message);
    }
  }

  async function remove(pid) {
    await api(`/people/${encodeURIComponent(pid)}/`, { method: "DELETE" });
    onChanged();
  }

  return (
    <div className="people-panel">
      <h2>{t.people}</h2>
      <ul className="people-list">
        {people.map((person) => (
          <li key={person.pid}>
            <div>
              <strong>{person.is_self ? `${person.name} (${t.me})` : person.name}</strong>
              <div className="person-tags">
                {person.allergies.map((a) => <span key={a} className="tag allergy">{a}</span>)}
                {person.diets.map((d) => <span key={d} className="tag diet">{d}</span>)}
                {person.dislikes.map((d) => <span key={d} className="tag dislike">✕ {d}</span>)}
              </div>
            </div>
            <div className="person-actions">
              <button className="icon-only secondary" onClick={() => edit(person)} title={t.edit}><Pencil size={15} /></button>
              {!person.is_self && (
                <button className="icon-only danger" onClick={() => remove(person.pid)} title={t.removePerson}><Trash2 size={15} /></button>
              )}
            </div>
          </li>
        ))}
      </ul>
      {!form && (
        <button className="secondary" onClick={() => setForm({ ...EMPTY })}>
          <UserPlus size={16} /> {t.addPerson}
        </button>
      )}
      {form && (
        <form className="person-form" onSubmit={submit}>
          <input placeholder={t.personName} value={form.name} required={!form.pid} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <span className="control-label">{t.allergiesHint}</span>
          <div className="chip-row small">
            {vocab.allergens.map((a) => (
              <button type="button" key={a} className={`chip ${form.allergies.includes(a) ? "on" : ""}`} onClick={() => toggle("allergies", a)}>{a}</button>
            ))}
          </div>
          <input placeholder={t.allergyFreeText} value={form.otherAllergy} onChange={(e) => setForm({ ...form, otherAllergy: e.target.value })} />
          <span className="control-label">{t.dietsHint}</span>
          <div className="chip-row small">
            {vocab.diets.map((d) => (
              <button type="button" key={d} className={`chip ${form.diets.includes(d) ? "on" : ""}`} onClick={() => toggle("diets", d)}>{d}</button>
            ))}
          </div>
          <input placeholder={t.dislikesHint} value={form.dislikes} onChange={(e) => setForm({ ...form, dislikes: e.target.value })} />
          <div className="detail-actions">
            <button type="submit">{t.savePerson}</button>
            <button type="button" className="secondary" onClick={() => setForm(null)}>{t.cancel}</button>
          </div>
        </form>
      )}
    </div>
  );
}
