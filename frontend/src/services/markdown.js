const CODE_BLOCK = /```(\w*)\n([\s\S]*?)```/g;
const INLINE_CODE = /`([^`]+)`/g;
const BOLD = /\*\*([^*]+)\*\*/g;
const SOURCE_CITE = /\[Source\s*(\d+)]/g;
const LINK = /\[([^\]]+)]\(([^)]+)\)/g;

function escapeHtml(str) {
  return str
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function renderSourceCite(html, sources) {
  if (!sources) return html;
  return html.replace(SOURCE_CITE, (_, num) => {
    const s = sources.find((s) => s.number === Number.parseInt(num, 10));
    if (s) {
      return `<a href="${s.url}" target="_blank" rel="noreferrer" class="source-badge" title="${s.title}">[${num}]</a>`;
    }
    return `[${num}]`;
  });
}

function renderLine(line, i, sources) {
  if (!line.trim()) return null;

  let html = line
    .replace(INLINE_CODE, '<code>$1</code>')
    .replace(BOLD, '<strong>$1</strong>')
    .replace(LINK, '<a href="$2" target="_blank" rel="noreferrer">$1</a>');

  html = renderSourceCite(html, sources);

  return html;
}

function renderTextBlock(text, sources, textIdx) {
  const blocks = [];
  const lines = text.split("\n");
  let inList = false;
  let idx = textIdx;

  for (const line of lines) {
    if (!line.trim()) {
      if (inList) {
        blocks.push("</li></ul>");
        inList = false;
      }
      continue;
    }
    const listMatch = line.match(/^(\s*)[-*+]\s+(.+)/);
    const numMatch = line.match(/^(\s*)\d+\.\s+(.+)/);
    if (listMatch || numMatch) {
      const content = listMatch ? listMatch[2] : numMatch[2];
      const liContent = renderLine(content, idx++, sources);
      if (!inList) {
        blocks.push("<ul>");
        inList = true;
      }
      blocks.push(`<li>${liContent}</li>`);
    } else {
      if (inList) {
        blocks.push("</li></ul>");
        inList = false;
      }
      const rendered = renderLine(line, idx++, sources);
      if (rendered) {
        blocks.push(`<p>${rendered}</p>`);
      }
    }
  }
  if (inList) {
    blocks.push("</li></ul>");
  }
  return { html: blocks.join(""), nextIdx: idx };
}

function renderCodeBlock(lang, code) {
  const langAttr = lang ? ` class="lang-${lang}"` : "";
  return `<pre><code${langAttr}>${escapeHtml(code.trim())}</code></pre>`;
}

function parseMarkdownToHtml(content, sources) {
  const blocks = [];
  const parts = content.split(CODE_BLOCK);
  let textIdx = 0;

  for (let i = 0; i < parts.length; i++) {
    if (i % 3 === 0) {
      const text = parts[i];
      if (text) {
        const result = renderTextBlock(text, sources, textIdx);
        blocks.push(result.html);
        textIdx = result.nextIdx;
      }
    } else if (i % 3 === 1) {
      const lang = parts[i];
      i++;
      const code = parts[i];
      blocks.push(renderCodeBlock(lang, code));
    }
  }

  return blocks.join("");
}

export { parseMarkdownToHtml, escapeHtml };
