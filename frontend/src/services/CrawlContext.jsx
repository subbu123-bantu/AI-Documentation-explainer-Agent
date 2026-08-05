import { createContext, useContext, useState, useRef, useCallback, useMemo } from "react";
import { crawlWebsiteStream, crawlGitHubStream, crawlPdfStream } from "../api";
import { formatTime } from "../services/format";

const CrawlContext = createContext(null);

function initState(url = "", type = null) {
  return {
    active: false,
    url,
    type,
    loading: false,
    logs: [],
    progress: { current: 0, total: 0 },
    results: null,
    error: "",
  };
}

export function CrawlProvider({ children }) {
  const [crawl, setCrawl] = useState(initState);
  const cancelRef = useRef(null);

  const addLog = useCallback((type, message) => {
    setCrawl((prev) => ({
      ...prev,
      logs: [...prev.logs, { type, message, time: formatTime(new Date()) }],
    }));
  }, []);

  const startCrawl = useCallback((url, ghToken) => {
    cancelRef.current?.();
    cancelRef.current = null;

    const type = detectType(url);
    let typeLabel;
    if (type === "github") typeLabel = "GitHub repository";
    else if (type === "pdf") typeLabel = "PDF document";
    else typeLabel = "Website";

    setCrawl({
      active: true,
      url,
      type,
      loading: true,
      logs: [{ type: "info", message: `Detected: ${typeLabel}`, time: formatTime(new Date()) }],
      progress: { current: 0, total: 0 },
      results: null,
      error: "",
    });

    const onEvent = (event) => {
      switch (event.type) {
        case "discovering":
        case "info":
          addLog("info", event.message);
          break;
        case "discovered":
          setCrawl((prev) => ({ ...prev, progress: { current: 0, total: event.count } }));
          addLog("info", event.message);
          break;
        case "fetching":
          setCrawl((prev) => ({ ...prev, progress: { current: event.index + 1, total: event.total } }));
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
          if (event.url) {
            addLog("error", `[${event.index + 1}/${event.total}] Failed: ${event.url} — ${event.error}`);
          } else {
            addLog("error", event.error || event.message || "Crawl failed");
          }
          break;
        default:
          if (event.message) addLog("info", event.message);
          break;
      }
    };

    const onDone = (results, message) => {
      addLog("done", message || `Processed ${results.length} file(s)`);
      setCrawl((prev) => ({ ...prev, loading: false, results }));
    };

    const onError = () => {
      addLog("error", "Stream connection closed unexpectedly");
      setCrawl((prev) => ({ ...prev, loading: false, error: "Connection lost. Check server logs." }));
    };

    let cancel;
    if (type === "github") {
      cancel = crawlGitHubStream(url, onEvent, onDone, onError, ghToken);
    } else if (type === "pdf") {
      cancel = crawlPdfStream(url, onEvent, onDone, onError);
    } else {
      cancel = crawlWebsiteStream(url, onEvent, onDone, onError);
    }
    cancelRef.current = cancel;
  }, [addLog]);

  const cancelCrawl = useCallback(() => {
    cancelRef.current?.();
    cancelRef.current = null;
    setCrawl((prev) => ({ ...prev, loading: false }));
  }, []);

  const resetCrawl = useCallback(() => {
    cancelRef.current?.();
    cancelRef.current = null;
    setCrawl(initState());
  }, []);

  const ctxValue = useMemo(
    () => ({ crawl, startCrawl, cancelCrawl, resetCrawl }),
    [crawl, startCrawl, cancelCrawl, resetCrawl]
  );

  return (
    <CrawlContext.Provider value={ctxValue}>
      {children}
    </CrawlContext.Provider>
  );
}

export function useCrawl() {
  const ctx = useContext(CrawlContext);
  if (!ctx) throw new Error("useCrawl must be used within CrawlProvider");
  return ctx;
}

function detectType(url) {
  try {
    const host = new URL(url).hostname;
    if (host === "github.com") return "github";
  } catch { /* fall through */ }
  if (url.toLowerCase().endsWith(".pdf")) return "pdf";
  return "website";
}
