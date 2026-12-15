import js from "@eslint/js";
import reactHooks from "eslint-plugin-react-hooks";
import globals from "globals";
import tseslint from "typescript-eslint";

import mosaic from "./eslint-rules/index.js";

export default tseslint.config(
  { ignores: ["dist", "node_modules", "src/api/schema.d.ts", ".uxtmp"] },
  {
    files: ["**/*.{ts,tsx}"],
    extends: [js.configs.recommended, ...tseslint.configs.strictTypeChecked],
    languageOptions: {
      ecmaVersion: 2023,
      globals: globals.browser,
      parserOptions: { projectService: true, tsconfigRootDir: import.meta.dirname },
    },
    plugins: { "react-hooks": reactHooks, mosaic },
    rules: {
      ...reactHooks.configs.recommended.rules,
      "@typescript-eslint/restrict-template-expressions": ["error", { allowNumber: true }],
    },
  },
  {
    // 07: data views render numbers only through <Figure>. Screens live in src/views; data
    // components (map, charts, tables) in src/components/{map,data,charts}. Shell chrome
    // (banner, header, footer copy such as "CC BY 4.0") is not a data view.
    files: ["src/views/**/*.tsx", "src/components/{map,data,charts}/**/*.tsx"],
    ignores: ["src/**/*.test.tsx"],
    rules: { "mosaic/no-raw-numbers": "error" },
  },
  {
    files: ["**/*.js", "**/*.mjs"],
    extends: [js.configs.recommended],
    languageOptions: { globals: { ...globals.node } },
  },
);
