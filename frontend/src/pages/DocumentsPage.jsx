import { useState, useEffect } from "react";
import { listDocuments } from "../api";
import { formatDate } from "../services/format";

export default function DocumentsPage() {
  const [docs, setDocs] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    listDocuments()
      .then(setDocs)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="page">Loading...</div>;

  return (
    <div className="page">
      <h1>Documents {!loading && <span className="count">({docs.length})</span>}</h1>

      {docs.length === 0 && <p className="empty">No documents indexed yet.</p>}

      <div className="doc-list">
        {docs.map((doc) => (
          <div key={doc.id} className="doc-item">
            <div className="doc-title">{doc.title || doc.url}</div>
            <div className="doc-url">{doc.url}</div>
            <div className="doc-date">
              {formatDate(doc.created_at)}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
