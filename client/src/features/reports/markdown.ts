/**
 * Lecture du Markdown simple des résumés : titres, listes, paragraphes et gras.
 *
 * Le texte devient des données, jamais du HTML : rien de ce qu'il contient ne
 * peut être exécuté.
 */

export interface Span {
  readonly text: string;
  readonly bold: boolean;
}

export type Block =
  | { readonly kind: "heading" | "paragraph"; readonly spans: readonly Span[] }
  | { readonly kind: "list"; readonly items: readonly (readonly Span[])[] };

export function parseMarkdown(source: string): readonly Block[] {
  const blocks: Block[] = [];
  let items: (readonly Span[])[] | null = null;
  for (const raw of source.split("\n")) {
    const line = raw.trim();
    const bullet = /^[-*] +(.+)$/.exec(line);
    if (bullet?.[1] !== undefined) {
      if (items === null) {
        items = [];
        blocks.push({ kind: "list", items });
      }
      items.push(parseSpans(bullet[1]));
      continue;
    }
    if (line === "") {
      continue;
    }
    items = null;
    const heading = /^#+ *(.*)$/.exec(line);
    blocks.push(
      heading === null
        ? { kind: "paragraph", spans: parseSpans(line) }
        : { kind: "heading", spans: parseSpans(heading[1] ?? "") },
    );
  }
  return blocks;
}

/** Sépare le gras, écrit entre deux paires d'étoiles, du reste de la ligne. */
function parseSpans(line: string): readonly Span[] {
  return line
    .split(/(\*\*.+?\*\*)/)
    .filter((part) => part !== "")
    .map((part) =>
      /^\*\*.+\*\*$/.test(part)
        ? { text: part.slice(2, -2), bold: true }
        : { text: part, bold: false },
    );
}
