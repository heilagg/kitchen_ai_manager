import React from "react";
import { ShieldAlert, ShieldCheck, ShieldX, Wrench } from "lucide-react";
import { fmt } from "../i18n";

export default function GraphBadge({ t, graph }) {
  if (!graph) return null;
  const people = graph.checked_people || [];
  const who = people.length > 1 ? `${people[0]} ${fmt(t.andMore, { n: people.length - 1 })}` : people[0] || "";
  if (graph.status === "blocked") {
    return <span className="badge blocked"><ShieldX size={15} /> {t.badgeBlocked}</span>;
  }
  if (graph.status === "fixed") {
    return <span className="badge fixed"><Wrench size={15} /> {t.badgeFixed} {who}</span>;
  }
  if (graph.status === "warning") {
    return <span className="badge warning"><ShieldAlert size={15} /> {t.badgeWarning}</span>;
  }
  return <span className="badge safe"><ShieldCheck size={15} /> {t.badgeSafe} {who}</span>;
}
