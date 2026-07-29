import { useMemo } from "react";
import DOMPurify from "dompurify";
import { parseMarkdownToHtml } from "../services/markdown";

export default function Markdown({ content, sources }) {
  const html = useMemo(
    () => DOMPurify.sanitize(parseMarkdownToHtml(content, sources)),
    [content, sources]
  );

  return (
    <div
      className="markdown-body"
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}
