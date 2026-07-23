import { parseMarkdownToHtml } from "../services/markdown";

export default function Markdown({ content, sources }) {
  const html = parseMarkdownToHtml(content, sources);

  return (
    <div
      className="markdown-body"
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}
