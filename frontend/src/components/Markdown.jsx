const CODE_BLOCK = /```(\w*)\n([\s\S]*?)```/g;
const INLINE_CODE = /`([^`]+)`/g;
const BOLD = /\*\*(.+?)\*\*/g;
const SOURCE_CITE = /\[Source\s*(\d+)\]/g;
const LINK = /\[([^\]]+)\]\(([^)]+)\)/g;

function renderLine(line, i, sources) {
  if (!line.trim()) return null;

  let html = line
    .replace(INLINE_CODE, '<code>$1</code>')
    .replace(BOLD, '<strong>$1</strong>')
    .replace(LINK, '<a href="$2" target="_blank" rel="noreferrer">$1</a>');

  if (sources) {
    html = html.replace(SOURCE_CITE, (_, num) => {
      const s = sources.find((s) => s.number === parseInt(num));
      if (s) {
        return `<a href="${s.url}" target="_blank" rel="noreferrer" class="source-badge" title="${s.title}">[${num}]</a>`;
      }
      return `[${num}]`;
    });
  }

  return html;
}

export default function Markdown({ content, sources }) {
  const blocks = [];
  const parts = content.split(CODE_BLOCK);

  let i = 0;
  let textIdx = 0;
  while (i < parts.length) {
    if (i % 3 === 0) {
      const text = parts[i];
      if (text) {
        const lines = text.split("\n");
        let inList = false;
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
            const liContent = renderLine(
              (listMatch ? listMatch[2] : numMatch[2]),
              textIdx++,
              sources
            );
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
            const rendered = renderLine(line, textIdx++, sources);
            if (rendered) {
              blocks.push(`<p>${rendered}</p>`);
            }
          }
        }
        if (inList) {
          blocks.push("</li></ul>");
        }
      }
      i++;
    } else if (i % 3 === 1) {
      const lang = parts[i];
      i++;
      const code = parts[i];
      i++;
      blocks.push(
        `<pre><code${lang ? ` class="lang-${lang}"` : ""}>${escapeHtml(code.trim())}</code></pre>`
      );
    }
  }

  return (
    <div
      className="markdown-body"
      dangerouslySetInnerHTML={{ __html: blocks.join("") }}
    />
  );
}

function escapeHtml(str) {
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}
