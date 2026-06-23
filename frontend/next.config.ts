import type { NextConfig } from "next";
import { config } from "dotenv";
import { resolve } from "path";

// Laad root .env voor lokale dev; op Clever Cloud staan vars al in process.env
config({ path: resolve(__dirname, "../.env"), override: false });

const nextConfig: NextConfig = {
  async rewrites() {
    return [
      {
        source: "/api/backend/:path*",
        destination: `${process.env.NEXT_PUBLIC_API_URL}/:path*`,
      },
    ];
  },
};

export default nextConfig;
