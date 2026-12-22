/** @type {import("next").NextConfig} */
const config = {
  agentRules: false,
  experimental: { agentUpgrade: false },
  async rewrites() {
    if (process.env.VERCEL_ENV) {
      return [];
    }
    const api = process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000";
    return [
      {
        source: "/api/v1/:path*",
        destination: new URL("/api/v1/:path*", api).href,
      },
    ];
  },
};

export default config;
