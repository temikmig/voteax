import nextVitals from "eslint-config-next/core-web-vitals";
import nextTypescript from "eslint-config-next/typescript";
import prettier from "eslint-config-prettier/flat";

const layers = ["app", "features", "entities", "shared"];

const config = [
  ...nextVitals,
  ...nextTypescript,
  prettier,
  ...layers.slice(1).map((layer, index) => ({
    files: [`src/${layer}/**/*.{ts,tsx}`],
    rules: {
      "import/no-restricted-paths": [
        "error",
        {
          zones: layers.slice(0, index + 1).map((higherLayer) => ({
            target: `./src/${layer}`,
            from: `./src/${higherLayer}`,
          })),
        },
      ],
    },
  })),
  {
    files: ["src/**/*.{ts,tsx}"],
    rules: {
      "import/no-cycle": "error",
      "no-restricted-imports": [
        "error",
        {
          patterns: [
            {
              group: ["@/features/*/**", "@/entities/*/**"],
              message: "Используйте публичный экспорт модуля.",
            },
          ],
        },
      ],
    },
  },
  { ignores: [".next/**", "next-env.d.ts"] },
];

export default config;
