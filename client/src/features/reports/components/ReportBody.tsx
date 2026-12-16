/** Affiche le texte d'un résumé, mis en forme. */
import { useMemo } from "react";

import { parseMarkdown, type Span } from "../markdown";

function Spans({ spans }: { readonly spans: readonly Span[] }) {
  return spans.map((span, index) =>
    span.bold ? (
      <strong key={index} className="text-ink-bright font-bold">
        {span.text}
      </strong>
    ) : (
      span.text
    ),
  );
}

export function ReportBody({ source }: { readonly source: string }) {
  const blocks = useMemo(() => parseMarkdown(source), [source]);
  return (
    <div className="flex max-w-[75ch] flex-col gap-3 text-[19px] leading-[1.5]">
      {blocks.map((block, index) => {
        if (block.kind === "list") {
          return (
            <ul key={index} className="marker:text-copper flex list-disc flex-col gap-1 pl-6">
              {block.items.map((item, position) => (
                <li key={position}>
                  <Spans spans={item} />
                </li>
              ))}
            </ul>
          );
        }
        return block.kind === "heading" ? (
          <h3
            key={index}
            className="font-display text-copper-light mt-3 text-[15px] font-bold tracking-[2px]"
          >
            <Spans spans={block.spans} />
          </h3>
        ) : (
          <p key={index}>
            <Spans spans={block.spans} />
          </p>
        );
      })}
    </div>
  );
}
