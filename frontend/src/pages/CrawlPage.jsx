import { useState, useEffect, useRef } from "react";
import { crawlWebsiteStream, crawlGitHubStream, crawlPdfStream, uploadPdf } from "../api";
import { formatTime } from "../services/format";

function detectType(url) {
  try {
    const host = new URL(url).hostname;
    if (host === "github.com") return "github";
  } catch { /* fall through */ }
  if (url.toLowerCase().endsWith(".pdf")) return "pdf";
  return "website";
}

export default function CrawlPage() {
  const [url, setUrl] = useState("");
  const [file, setFile] = useState(null);
  const [showUpload, setShowUpload] = useState(false);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [logs, setLogs] = useState([]);
  const [progress, setProgress] = useState({ current: 0, total: 0 });
  const [uploadProgress, setUploadProgress] = useState(0);
  const cancelRef = useRef(null);
  const logEndRef = useRef(null);

  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs]);

  function addLog(type, message) {
    setLogs((prev) => [...prev, { type, message, time: formatTime(new Date()) }]);
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setLoading(true);
    setError("");
    setResult(null);
    setLogs([]);
    setProgress({ current: 0, total: 0 });

    if (showUpload && file) {
      addLog("info", `Uploading ${file.name}...`);
      try {
        const res = await uploadPdf(file, (pct) => setUploadProgress(pct));
        addLog("success", `Uploaded to ${res.url}`);
        addLog("success", `Indexed: ${res.title} (${res._processed?.chunks ?? "?"} chunks)`);
        setResult([res]);
        addLog("done", "PDF indexed successfully");
      } catch (err) {
        setError(err.message);
        addLog("error", err.message);
      }
      setLoading(false);
      return;
    }

    const type = detectType(url);
    const typeLabel = type === "github" ? "GitHub repository" : type === "pdf" ? "PDF document" : "Website";
    addLog("info", `Detected: ${typeLabel}`);

    const onEvent = (event) => {
      switch (event.type) {
        case "discovering":
        case "info":
          addLog("info", event.message);
          break;
        case "discovered":
          setProgress({ current: 0, total: event.count });
          addLog("info", event.message);
          break;
        case "fetching":
          setProgress({ current: event.index, total: event.total });
          addLog("fetch", `[${event.index + 1}/${event.total}] Fetching: ${event.url}`);
          break;
        case "processed":
          addLog("success", `[${event.index + 1}/${event.total}] Indexed: ${event.title || event.url} (${event.chunks} chunks)`);
          break;
        case "skipped":
          addLog("warn", `[${event.index + 1}/${event.total}] Skipped (HTTP ${event.status}): ${event.url}`);
          break;
        case "filtered":
          addLog("warn", `[${event.index + 1}/${event.total}] Filtered: ${event.title || event.url}`);
          break;
        case "error":
          addLog("error", `[${event.index + 1}/${event.total}] Failed: ${event.url} — ${event.error}`);
          break;
        default:
          if (event.message) addLog("info", event.message);
          break;
      }
    };

    const onDone = (results, message) => {
      setResult(results);
      addLog("done", message || `Processed ${results.length} file(s)`);
      setLoading(false);
    };

    const onError = (_err) => {
      setError("Connection lost. Check server logs.");
      addLog("error", "Stream connection closed unexpectedly");
      setLoading(false);
    };

    addLog("info", "Starting crawl...");

    if (type === "github") {
      cancelRef.current = crawlGitHubStream(url, onEvent, onDone, onError);
    } else if (type === "pdf") {
      cancelRef.current = crawlPdfStream(url, onEvent, onDone, onError);
    } else {
      cancelRef.current = crawlWebsiteStream(url, onEvent, onDone, onError);
    }
  }

  return (
    <div className="page">
      <h1>Crawl Documentation</h1>

      <div className="info-banner">
        Paste any URL — github.com repos, PDFs, and websites are auto-detected.
      </div>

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

      {loading && uploadProgress > 0 && showUpload && (
        <div className="progress-bar-wrap">
          <div className="progress-bar-inner" style={{ width: `${uploadProgress}%` }} />
          <span className="progress-label">Uploading: {uploadProgress}%</span>
        </div>
      )}

      {loading && progress.total > 0 && !showUpload && (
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
    </div>
  );
}
