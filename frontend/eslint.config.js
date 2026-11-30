// `npm run lint` finds mistakes; `npm run format` sets the layout (Prettier). Both run in CI.
import js from "@eslint/js";
import globals from "globals";
import reactHooks from "eslint-plugin-react-hooks";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist", "node_modules", "test-results", "playwright-report"] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  {
    files: ["**/*.{ts,tsx}"],
    languageOptions: { globals: { ...globals.browser, ...globals.node } },
    plugins: { "react-hooks": reactHooks },
    rules: {
      "react-hooks/rules-of-hooks": "error",
      "react-hooks/exhaustive-deps": "warn",
      // Server payloads are typed where they are used; `any` is a choice here, not an accident.
      "@typescript-eslint/no-explicit-any": "off",
      // `cond ? a() : b()` and `x && y()` are used as statements throughout.
      "@typescript-eslint/no-unused-expressions": "off",
    },
  },
);
