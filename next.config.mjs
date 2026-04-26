/** @type {import('next').NextConfig} */

const PYTHON_API = process.env.PYTHON_API_URL || "";

const nextConfig = {
  images: {
    remotePatterns: [
      { protocol: "https", hostname: "**" },
      { protocol: "http", hostname: "**" },
    ],
  },
  // When PYTHON_API_URL is set (e.g. http://127.0.0.1:8000), all /api/* calls
  // are transparently proxied to the Python FastAPI backend instead of the
  // built-in Next.js API routes.
  ...(PYTHON_API && {
    async rewrites() {
      return {
        beforeFiles: [
          {
            source: "/api/:path*",
            destination: `${PYTHON_API}/api/:path*`,
          },
        ],
      };
    },
  }),
};

export default nextConfig;
