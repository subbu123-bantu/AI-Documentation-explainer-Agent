import { useState, useEffect, useRef } from "react";
import { uploadPdf } from "../api";
import { useCrawl } from "../services/CrawlContext";

export default function CrawlPage() {
  const { crawl, startCrawl, resetCrawl } = useCrawl();
  const [url, setUrl] = useState("");
  const [file, setFile] = useState(null);
  const [showUpload, setShowUpload] = useState(false);
  const [uploadLoading, setUploadLoading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadResult, setUploadResult] = useState(null);
  const logEndRef = useRef(null);
  const logsEndRef = useRef(null);

  const logs = crawl.active ? crawl.logs : [];
  const progress = crawl.active ? crawl.progress : { current: 0, total: 0 };
  const loading = crawl.active ? crawl.loading : uploadLoading;
  const error = crawl.active ? crawl.error : "";
  const result = crawl.active ? crawl.results : uploadResult;

  useEffect(() => {
    (logEndRef.current || logsEndRef.current)?.scrollIntoView({ behavior: "smooth" });
  }, [logs]);

  async function handleSubmit(e) {
    e.preventDefault();

    if (showUpload && file) {
      setUploadResult(null);
      setUploadLoading(true);
      setUploadProgress(0);
      try {
        const res = await uploadPdf(file, (pct) => setUploadProgress(pct));
        setUploadResult([res]);
      } catch (err) {
        setUploadResult({ error: err.message });
      }
      setUploadLoading(false);
      return;
    }

    startCrawl(url);
  }

  function handleNewCrawl() {
    resetCrawl();
    setUploadResult(null);
  }

  const hasActiveContent = loading || logs.length > 0 || result || (uploadResult && !Array.isArray(uploadResult));

  return (
    <div className="page">
      <h1>Crawl Documentation</h1>

      <div className="info-banner">
        Paste any URL — github.com repos, PDFs, and websites are auto-detected.
      </div>

      {!crawl.active && !uploadLoading && !uploadResult ? (
        <form onSubmit={handleSubmit}>
          {showUpload ? (
            <div className="field">
              <label htmlFor="pdf-file">PDF File</label>
              <input
                id="pdf-file"
                type="file"
                accept=".pdf"
                onChange={(e) => setFile(e.target.files[0] || null)}
                required
              />
              <button
                type="button"
                className="btn"
                style={{ alignSelf: "flex-start" }}
                onClick={() => { setShowUpload(false); setFile(null); }}
              >
                ← Use URL instead
              </button>
            </div>
          ) : (
            <div className="field">
              <label htmlFor="crawl-url">URL</label>
              <input
                id="crawl-url"
                type="url"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="https://github.com/user/repo or https://example.com/docs or https://example.com/doc.pdf"
                required
              />
              <button
                type="button"
                className="btn"
                style={{ alignSelf: "flex-start" }}
                onClick={() => setShowUpload(true)}
              >
                Upload PDF instead
              </button>
            </div>
          )}

          <button type="submit" className="btn primary" disabled={loading}>
            {loading ? "Processing..." : "Start Crawl"}
          </button>
        </form>
      ) : (
        <button type="button" className="btn" onClick={handleNewCrawl}>
          ← New Crawl
        </button>
      )}

      {uploadLoading && uploadProgress > 0 && (
        <div className="progress-bar-wrap">
          <div className="progress-bar-inner" style={{ width: `${uploadProgress}%` }} />
          <span className="progress-label">Uploading: {uploadProgress}%</span>
        </div>
      )}

      {loading && progress.total > 0 && (
        <div className="progress-bar-wrap">
          <div className="progress-bar-inner" style={{ width: `${(progress.current / progress.total) * 100}%` }} />
          <span className="progress-label">{progress.current} / {progress.total}</span>
        </div>
      )}

      {error && <div className="error-box">Error: {error}</div>}

      {logs.length > 0 && (
        <div className="log-box">
          {logs.map((log, i) => (
            <div key={`log-${i}`} className={`log-line log-${log.type}`}>
              <span className="log-time">{log.time}</span>
              <span className="log-msg">{log.message}</span>
            </div>
          ))}
          <div ref={logEndRef} />
        </div>
      )}

      {result && !loading && (
        <div className="result-box">
          <p><strong>Pages crawled:</strong> {result.length}</p>
          <div className="crawl-results">
            {result.length > 0 && (
              <table className="result-table">
                <thead>
                  <tr>
                    <th>#</th>
                    <th>Title</th>
                    <th>URL</th>
                    <th>Chunks</th>
                  </tr>
                </thead>
                <tbody>
                  {result.map((r, i) => (
                    <tr key={`result-${i}`}>
                      <td>{i + 1}</td>
                      <td>{r.title || "-"}</td>
                      <td className="cell-url" title={r.url}>{r.url}</td>
                      <td>{r._processed?.chunks ?? "-"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      {uploadResult && Array.isArray(uploadResult) && !loading && (
        <div className="result-box">
          <p><strong>Pages crawled:</strong> {uploadResult.length}</p>
          <div className="crawl-results">
            <table className="result-table">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Title</th>
                  <th>URL</th>
                  <th>Chunks</th>
                </tr>
              </thead>
              <tbody>
                {uploadResult.map((r, i) => (
                  <tr key={`uresult-${i}`}>
                    <td>{i + 1}</td>
                    <td>{r.title || "-"}</td>
                    <td className="cell-url" title={r.url}>{r.url}</td>
                    <td>{r._processed?.chunks ?? "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div ref={logsEndRef} />
    </div>
  );
}
