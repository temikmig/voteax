const config = {
  extends: ["stylelint-config-standard"],
  plugins: ["stylelint-order"],
  rules: {
    "order/properties-order": [
      [
        "max-width",
        "margin",
        "margin-inline",
        "padding",
        "background",
        "color",
        "font-family",
      ],
      { unspecified: "ignore" },
    ],
    "declaration-property-value-disallowed-list": {
      "/^(background(-color)?|color)$/": ["/^#/"],
    },
  },
};

export default config;
