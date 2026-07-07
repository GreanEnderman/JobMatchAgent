import nextVitals from "eslint-config-next/core-web-vitals";

const config = [
  {
    ignores: [
      ".next/**",
      "build/**",
      "build-dev/**",
      "build-student/**",
      "match-build/**",
      "tmp-match-build/**",
      "node_modules/**"
    ]
  },
  ...nextVitals
];

export default config;
