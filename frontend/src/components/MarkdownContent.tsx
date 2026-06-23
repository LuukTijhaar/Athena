"use client";

import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { oneLight } from "react-syntax-highlighter/dist/esm/styles/prism";
import s from "./MarkdownContent.module.css";

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  const copy = () => {
    navigator.clipboard.writeText(text).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    });
  };
  return (
    <button className={s.copyBtn} onClick={copy} title="Kopiëren">
      {copied ? "✓" : "⎘"}
    </button>
  );
}

interface Props {
  content: string;
}

export default function MarkdownContent({ content }: Props) {
  return (
    <div className={s.root}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          code({ node, className, children, ...props }) {
            const match = /language-(\w+)/.exec(className ?? "");
            const raw = String(children).replace(/\n$/, "");
            const isBlock = raw.includes("\n") || match;

            if (isBlock) {
              return (
                <div className={s.codeBlock}>
                  <div className={s.codeHeader}>
                    <span className={s.codeLang}>{match?.[1] ?? "code"}</span>
                    <CopyButton text={raw} />
                  </div>
                  <SyntaxHighlighter
                    style={oneLight}
                    language={match?.[1] ?? "text"}
                    PreTag="div"
                    customStyle={{ margin: 0, borderRadius: "0 0 6px 6px", fontSize: "0.8rem", background: "#f8fafc" }}
                  >
                    {raw}
                  </SyntaxHighlighter>
                </div>
              );
            }

            return <code className={s.inlineCode} {...props}>{children}</code>;
          },
          blockquote({ children }) {
            return <blockquote className={s.blockquote}>{children}</blockquote>;
          },
          table({ children }) {
            return <div className={s.tableWrap}><table className={s.table}>{children}</table></div>;
          },
          a({ href, children }) {
            return <a href={href} target="_blank" rel="noreferrer" className={s.link}>{children}</a>;
          },
          p({ children }) {
            return <p className={s.p}>{children}</p>;
          },
          ul({ children }) {
            return <ul className={s.ul}>{children}</ul>;
          },
          ol({ children }) {
            return <ol className={s.ol}>{children}</ol>;
          },
          h1({ children }) { return <h1 className={s.h1}>{children}</h1>; },
          h2({ children }) { return <h2 className={s.h2}>{children}</h2>; },
          h3({ children }) { return <h3 className={s.h3}>{children}</h3>; },
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
