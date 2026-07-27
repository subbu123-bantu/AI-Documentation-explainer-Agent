export default function SourceList({ sources }) {
  if (!sources?.length) return null;

  return (
    <details className="sources-details">
      <summary className="sources-summary">Sources ({sources.length})</summary>
      <div className="sources-list">
        {sources.map((s) => (
          <a
            key={s.number}
            href={s.url}
            target="_blank"
            rel="noreferrer"
            className="source-card"
          >
            <span className="source-number">{s.number}</span>
            <div className="source-info">
              <span className="source-title">{s.title}</span>
              <span className="source-section">{s.section}</span>
              <span className="source-url">{s.url}</span>
              {s.score != null && (
                <span className="source-score">score: {s.score.toFixed(3)}</span>
              )}
            </div>
          </a>
        ))}
      </div>
    </details>
  );
}
