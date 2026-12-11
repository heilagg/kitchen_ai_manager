import React from "react";

// Renders one graph path: (node) -REL-> (node) <-REL- (node)
export function GraphPath({ segments }) {
  return (
    <div className="graph-path">
      {segments.map((seg, index) =>
        seg.n !== undefined ? (
          <span key={index} className={`gnode gnode-${seg.k}`} title={seg.k}>
            {seg.n}
          </span>
        ) : (
          <span key={index} className="grel">
            {seg.dir === "<-" ? "←" : ""}
            {seg.r}
            {seg.props?.ratio ? ` ×${seg.props.ratio}` : ""}
            {seg.dir === "->" ? "→" : ""}
          </span>
        )
      )}
    </div>
  );
}

export function WhyPanel({ t, graph }) {
  const paths = graph?.paths || [];
  const fixes = graph?.fixes || [];
  return (
    <div className="why-panel">
      {fixes.length > 0 && (
        <>
          <h4>{t.fixesTitle}</h4>
          {fixes.map((fix, index) => (
            <div key={`fix-${index}`} className="why-item fix">
              <GraphPath segments={fix.segments} />
              {fix.replacement && <GraphPath segments={fix.replacement} />}
              <small>{fix.text}</small>
            </div>
          ))}
        </>
      )}
      {graph?.blocked_reason && <p className="blocked-reason">{graph.blocked_reason}</p>}
      {(graph?.warnings || []).length > 0 && (
        <>
          <h4>{t.warningsTitle}</h4>
          <ul className="warn-list">
            {graph.warnings.map((w) => <li key={w}>{w}</li>)}
          </ul>
        </>
      )}
      <h4>{t.whyTitle}</h4>
      {paths.length === 0 && <small>{t.noPaths}</small>}
      {paths.map((path, index) => (
        <div key={index} className={`why-item ${path.kind}`}>
          <GraphPath segments={path.segments} />
          {path.note && <small>{path.note}</small>}
        </div>
      ))}
    </div>
  );
}
