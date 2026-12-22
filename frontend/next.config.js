/** @type {import('next').NextConfig} */
// Backend base URL for the /api proxy.
// Local dev: defaults to the FastAPI server on 127.0.0.1:8000.
// Production (e.g. Vercel): set API_PROXY_TARGET to the deployed backend
// URL, e.g. https://mediconnect-backend.onrender.com
const API_PROXY_TARGET = process.env.API_PROXY_TARGET || "http://127.0.0.1:8000";

const nextConfig = {
  // The dev-tools indicator overlay can sit over page content and intercept
  // clicks (e.g. the Analyze button); disable it in development.
  devIndicators: false,
  async rewrites() {
    // Proxy API calls to the FastAPI backend
    return [
      {
        source: "/api/:path*",
        destination: `${API_PROXY_TARGET}/api/:path*`,
      },
    ];
  },
};

module.exports = nextConfig;
