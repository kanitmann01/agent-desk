// The outcome contract (spec 030): every call site of a busy primitive
// under frontend/src names its failure with `failed` or says its end is not
// news with `quiet`, so each wait's outcome is a decision, not an accident.
// The scan parses the source with the TypeScript compiler, so a call spread
// over several lines is still one call site.
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import ts from 'typescript';
import { describe, expect, it } from 'vitest';

const here = dirname(fileURLToPath(import.meta.url));
const srcRoot = resolve(here, '..');

// The primitive definitions themselves call each other by design.
const DEFINITION_FILES = new Set([
  'components/useBusy.ts',
  'components/feedback.tsx',
  'dashboard/pending.tsx',
  'memory/feedback.tsx',
]);

interface Site {
  file: string;
  line: number;
  kind: string;
  name: string;
}

function listSources(dir: string, base: string): string[] {
  const found: string[] = [];
  for (const entry of readdirSync(dir)) {
    const full = join(dir, entry);
    const rel = base ? `${base}/${entry}` : entry;
    if (statSync(full).isDirectory()) {
      found.push(...listSources(full, rel));
    } else if (/\.(tsx?|jsx?)$/.test(entry) && !rel.startsWith('test/')) {
      found.push(rel);
    }
  }
  return found;
}

function hasOutcomeAttribute(attributes: readonly ts.JsxAttributeLike[]): boolean {
  return attributes.some((attribute) => {
    if (!ts.isJsxAttribute(attribute)) return false;
    const name = attribute.name.getText();
    return name === 'failed' || name === 'quiet';
  });
}

function hasOutcomeArgument(args: readonly ts.Expression[]): boolean {
  return args.some((arg) => {
    if (!ts.isObjectLiteralExpression(arg)) return false;
    return arg.properties.some((property) => {
      const name = property.name?.getText();
      return name === 'failed' || name === 'quiet';
    });
  });
}

/** Every primitive call site in one file, with whether it names an outcome. */
function scanFile(rel: string, source: ts.SourceFile): { missing: Site[]; seen: number } {
  const missing: Site[] = [];
  let seen = 0;
  const visit = (node: ts.Node): void => {
    if (ts.isCallExpression(node) && ts.isIdentifier(node.expression)) {
      const name = node.expression.text;
      if (name === 'useBusy' || name === 'usePhase' || name === 'useFaceWait') {
        seen += 1;
        const line = source.getLineAndCharacterOfPosition(node.getStart()).line + 1;
        if (!hasOutcomeArgument(node.arguments)) {
          missing.push({ file: rel, line, kind: 'call', name });
        }
      }
    }
    if (ts.isJsxOpeningElement(node) || ts.isJsxSelfClosingElement(node)) {
      const tag = node.tagName.getText();
      const isPrimitive = tag === 'PhaseLine' || tag === 'PendingBody' || tag === 'PendingShape'
        || tag === 'WaitLine' || tag === 'WaitButton';
      const isButtonPending = tag === 'Button'
        && node.attributes.properties.some(
          (property) => ts.isJsxAttribute(property) && property.name.getText() === 'pending',
        );
      if (isPrimitive || isButtonPending) {
        seen += 1;
        const line = source.getLineAndCharacterOfPosition(node.getStart()).line + 1;
        if (!hasOutcomeAttribute(node.attributes.properties)) {
          missing.push({ file: rel, line, kind: 'jsx', name: tag });
        }
      }
    }
    ts.forEachChild(node, visit);
  };
  visit(source);
  return { missing, seen };
}

describe('every busy primitive call site names its outcome', () => {
  const files = listSources(srcRoot, '').filter((rel) => !DEFINITION_FILES.has(rel));

  it('finds the call sites at all (the scanner is not silently matching nothing)', () => {
    expect(files.length).toBeGreaterThan(30);
  });

  it('covers both Memory islands, including their own wait line and wait button', () => {
    for (const rel of ['memory/MemoryGraph.tsx', 'memory/loop/MemoryLoop.tsx']) {
      const source = ts.createSourceFile(
        rel,
        readFileSync(join(srcRoot, rel), 'utf8'),
        ts.ScriptTarget.Latest,
        true,
        ts.ScriptKind.TSX,
      );
      expect(scanFile(rel, source).seen, rel).toBeGreaterThan(1);
    }
  });

  it('sets failed or quiet at every useBusy(, usePhase(, useFaceWait(, PhaseLine, PendingBody, PendingShape, WaitLine, WaitButton and shared Button pending call site', () => {
    const missing: Site[] = [];
    let seen = 0;
    for (const rel of files) {
      const source = ts.createSourceFile(
        rel,
        readFileSync(join(srcRoot, rel), 'utf8'),
        ts.ScriptTarget.Latest,
        true,
        rel.endsWith('.tsx') ? ts.ScriptKind.TSX : ts.ScriptKind.TS,
      );
      const result = scanFile(rel, source);
      missing.push(...result.missing);
      seen += result.seen;
    }
    // The codebase has dozens of wait call sites; a low count means the
    // scanner broke, not that the waits vanished.
    expect(seen).toBeGreaterThan(40);
    const report = missing
      .map((site) => `${site.file}:${site.line} ${site.kind} ${site.name} sets neither failed nor quiet`)
      .join('\n');
    expect(report, `${missing.length} call site(s) set neither failed nor quiet:\n${report}`).toBe('');
  });
});
