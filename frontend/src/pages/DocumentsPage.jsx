import { useState, useEffect } from "react";
import { listDocuments, getDocument } from "../api";
import { formatDate, formatDateTime } from "../services/format";

export default function DocumentsPage() {
  const [docs, setDocs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState(null);
  const [detail, setDetail] = useState(null);

  useEffect(() => {
    listDocuments()
      .then(setDocs)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  async function handleSelect(doc) {
    setSelected(doc);
    try {
      const data = await getDocument(doc.id);
      setDetail(data);
    } catch {
      setDetail(null);
    }
  }

  if (loading) return <div className="page">Loading...</div>;

  return (
    <div className="page">
      <h1>Documents {!loading && <span className="count">({docs.length})</span>}</h1>

      {docs.length === 0 && <p className="empty">No documents indexed yet.</p>}

      <div className="doc-layout">
        <div className="doc-list">
          {docs.map((doc) => (
            <div
              key={doc.id}
              className={`doc-item ${selected?.id === doc.id ? "active" : ""}`}
              onClick={() => handleSelect(doc)}
            >
              <div className="doc-title">{doc.title || doc.url}</div>
              <div className="doc-url">{doc.url}</div>
              <div className="doc-date">
                {formatDate(doc.created_at)}
              </div>
            </div>
          ))}
        </div>

        {detail && (
          <div className="doc-detail">
            <h2>{detail.title}</h2>
            <p className="doc-url">{detail.url}</p>
            <p className="doc-date">
              Created: {formatDateTime(detail.created_at)}
            </p>
            <h3>Cleaned Text</h3>
            <pre>{detail.cleaned_text}</pre>
          </div>
        )}
      </div>
    </div>
  );
}
