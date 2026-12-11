import React from "react";
import { Network } from "lucide-react";

export default function GraphCard({ t, stats }) {
  if (!stats) return null;
  const total = Object.values(stats.labels || {}).reduce((a, b) => a + b, 0);
  return (
    <div className="graph-card">
      <h2><Network size={18} /> {t.graphCard}</h2>
      <p>
        <strong>{total}</strong> {t.graphNodes} · <strong>{stats.relationships}</strong> {t.graphRels}
      </p>
      <div className="person-tags">
        {Object.entries(stats.labels || {}).map(([label, count]) => (
          <span className="tag" key={label}>{label} {count}</span>
        ))}
      </div>
      <small className="muted">{t.graphStoreNote}</small>
    </div>
  );
}
