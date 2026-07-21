import { useState } from "react";
import { crawlWebsite, crawlGitHub } from "../api";

export default function CrawlPage() {
  const [tab, setTab] = useState("website");
  const [url, setUrl] = useState("");
  const [usePlaywright, setUsePlaywright] = useState(false);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    setLoading(true);
    setError("");
    setResult(null);
    try {
      const data =
        tab === "website"
          ? await crawlWebsite(url, usePlaywright)
          : await crawlGitHub(url);
      setResult(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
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
      </div>

      <form onSubmit={handleSubmit}>
        <div className="field">
          <label>URL</label>
          <input
            type="url"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            placeholder={
              tab === "website"
                ? "https://example.com/docs"
                : "https://github.com/user/repo"
            }
            required
          />
        </div>

        {tab === "website" && (
          <div className="field checkbox">
            <label>
              <input
                type="checkbox"
                checked={usePlaywright}
                onChange={(e) => setUsePlaywright(e.target.checked)}
              />
              Use Playwright (for JavaScript-rendered pages)
            </label>
          </div>
        )}

        <button type="submit" className="btn primary" disabled={loading}>
          {loading ? "Crawling..." : "Start Crawl"}
        </button>
      </form>

      {error && <div className="error-box">Error: {error}</div>}

      {result && (
        <div className="result-box">
          {tab === "github" && (
            <p>
              <strong>Files processed:</strong> {result.files_processed}
            </p>
          )}
          {Array.isArray(result) && (
            <p>
              <strong>Pages crawled:</strong> {result.length}
            </p>
          )}
          <pre>{JSON.stringify(result, null, 2)}</pre>
        </div>
      )}
    </div>
  );
}
