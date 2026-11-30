/// <reference types="vite/client" />
/** docs/ARCHITECTURE.md: screens never talk to the server themselves, and api files never depend on screens. */
import { describe, expect, it } from "vitest";

const read = (files: Record<string, unknown>) => Object.entries(files as Record<string, string>);
const screens = read(import.meta.glob("./**/*.tsx", { query: "?raw", import: "default", eager: true })).filter(
  ([f]) => !f.includes(".test."),
);
const apis = read(import.meta.glob("./features/*/api.ts", { query: "?raw", import: "default", eager: true }));

describe("layers", () => {
  it("components call the server only through a feature's api.ts", () => {
    const direct = screens
      .filter(([, src]) =>
        /import\s*\{[^}]*\b(api|request)\b[^}]*\}\s*from\s*["']@\/shared\/api\/client["']|import\(["']@\/shared\/api\/client["']\)/.test(
          src,
        ),
      )
      .map(([f]) => f);
    expect(screens.length).toBeGreaterThan(40);
    expect(direct).toEqual([]);
  });
  it("api files import no components", () => {
    const upward = apis.filter(([, src]) => /from\s+["'](\.\/|@\/features\/\w+\/)[A-Z]/.test(src)).map(([f]) => f);
    expect(apis.length).toBeGreaterThan(8);
    expect(upward).toEqual([]);
  });
});
