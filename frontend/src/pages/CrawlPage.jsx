import { useState, useEffect, useRef } from "react";
import { crawlWebsiteStream, crawlGitHubStream, crawlPdfStream, uploadPdf } from "../api";
import { formatTime } from "../services/format";

export default function CrawlPage() {
  const [tab, setTab] = useState("website");
  const [url, setUrl] = useState("");
  const [file, setFile] = useState(null);
  const [isPdfUpload, setIsPdfUpload] = useState(false);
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

    if (tab === "pdf") {
      if (isPdfUpload && file) {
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

      cancelRef.current = crawlPdfStream(
        url,
        (event) => {
          switch (event.type) {
            case "discovering":
            case "info":
              addLog("info", event.message);
              break;
            case "processed":
              addLog("success", `Indexed: ${event.title || event.url} (${event.chunks} chunks)`);
              break;
            case "error":
              addLog("error", `Failed: ${event.url || url} — ${event.error}`);
              break;
            default:
              if (event.message) addLog("info", event.message);
              break;
          }
        },
        (results, message) => {
          setResult(results);
          addLog("done", message || "PDF crawl complete");
          setLoading(false);
        },
        (err) => {
          setError("Connection lost. Check server logs.");
          addLog("error", "Stream connection closed unexpectedly");
          setLoading(false);
        }
      );
      return;
    }

    if (tab === "github") {
      cancelRef.current = crawlGitHubStream(
        url,
        (event) => {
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
            case "filtered":
              addLog("warn", `[${event.index + 1}/${event.total}] Filtered (irrelevant): ${event.title || event.url}`);
              break;
            case "error":
              addLog("error", `[${event.index + 1}/${event.total}] Failed: ${event.url} — ${event.error}`);
              break;
            default:
              if (event.message) addLog("info", event.message);
              break;
          }
        },
        (results, message) => {
          setResult(results);
          addLog("done", message || `GitHub crawl complete`);
          setLoading(false);
        },
        (err) => {
          setError("Connection lost. Check server logs.");
          addLog("error", "Stream connection closed unexpectedly");
          setLoading(false);
        }
      );
      return;
    }

    addLog("info", "Starting crawl...");

    cancelRef.current = crawlWebsiteStream(
      url,
      (event) => {
        switch (event.type) {
          case "discovering":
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
            addLog("warn", `[${event.index + 1}/${event.total}] Filtered (irrelevant): ${event.title || event.url}`);
            break;
          case "error":
            addLog("error", `[${event.index + 1}/${event.total}] Failed: ${event.url} — ${event.error}`);
            break;
          default:
            if (event.message) addLog("info", event.message);
            break;
        }
      },
      (results, message) => {
        setResult(results);
        addLog("done", message || `Crawled ${results.length} page(s)`);
        setLoading(false);
      },
      (err) => {
        setError("Connection lost. Check server logs.");
        addLog("error", "Stream connection closed unexpectedly");
        setLoading(false);
      }
    );
  }

  return (
    <div className="page">
      <h1>Crawl Documentation</h1>

      <div className="tabs">
        <button
          className={`tab ${tab === "website" ? "active" : ""}`}
          onClick={() => setTab("website")}
        >
          Website
        </button>
        <button
          className={`tab ${tab === "github" ? "active" : ""}`}
          onClick={() => setTab("github")}
        >
          GitHub Repo
        </button>
        <button
          className={`tab ${tab === "pdf" ? "active" : ""}`}
          onClick={() => setTab("pdf")}
        >
          PDF
        </button>
      </div>

      {tab === "pdf" && (
        <div className="sub-tabs">
          <button
            className={`tab sub-tab ${!isPdfUpload ? "active" : ""}`}
            onClick={() => { setIsPdfUpload(false); setUrl(""); setFile(null); }}
          >
            From URL
          </button>
          <button
            className={`tab sub-tab ${isPdfUpload ? "active" : ""}`}
            onClick={() => { setIsPdfUpload(true); setUrl(""); setFile(null); }}
          >
            Upload File
          </button>
        </div>
      )}

      <form onSubmit={handleSubmit}>
        {tab === "pdf" && isPdfUpload ? (
          <div className="field">
            <label>PDF File</label>
            <input
              type="file"
              accept=".pdf"
              onChange={(e) => setFile(e.target.files[0] || null)}
              required
            />
          </div>
        ) : (
          <div className="field">
            <label>URL</label>
            <input
              type="url"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder={
                tab === "website"
                  ? "https://example.com/docs"
                  : tab === "github"
                  ? "https://github.com/user/repo"
                  : "https://example.com/document.pdf"
              }
              required
            />
          </div>
        )}

        <button type="submit" className="btn primary" disabled={loading}>
          {loading ? "Processing..." : "Start Crawl"}
        </button>
      </form>

      {loading && uploadProgress > 0 && isPdfUpload && (
        <div className="progress-bar-wrap">
          <div className="progress-bar-inner" style={{ width: `${uploadProgress}%` }} />
          <span className="progress-label">Uploading: {uploadProgress}%</span>
        </div>
      )}

      {loading && progress.total > 0 && !isPdfUpload && (
        <div className="progress-bar-wrap">
          <div className="progress-bar-inner" style={{ width: `${(progress.current / progress.total) * 100}%` }} />
          <span className="progress-label">{progress.current} / {progress.total}</span>
        </div>
      )}

      {error && <div className="error-box">Error: {error}</div>}

      {logs.length > 0 && (
        <div className="log-box">
          {logs.map((log, i) => (
            <div key={i} className={`log-line log-${log.type}`}>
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
                    <tr key={i}>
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
