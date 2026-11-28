import fs from "node:fs";
import path from "node:path";
import type { NextConfig } from "next";

/**
 * Git worktrees may share one install through a symlinked `node_modules`.
 * Turbopack rejects symlinks that leave its root, so widen the root to the
 * nearest directory containing both the project and the real install.
 * Returns undefined (Next defaults) for a normal checkout.
 */
function sharedInstallRoot(): string | undefined {
  const projectDir = process.cwd();
  try {
    const realModules = fs.realpathSync(path.join(projectDir, "node_modules"));
    const realProject = fs.realpathSync(projectDir);
    if (realModules.startsWith(realProject + path.sep)) return undefined;
    let root = realProject;
    while (!realModules.startsWith(root + path.sep) && path.dirname(root) !== root) {
      root = path.dirname(root);
    }
    return root;
  } catch {
    return undefined;
  }
}

const installRoot = sharedInstallRoot();

const isVercel = Boolean(process.env.VERCEL || process.env.VERCEL_ENV);
const isStandalone = Boolean(process.env.OUTPUT_STANDALONE || process.env.DOCKER_BUILD);

const nextConfig: NextConfig = {
  /* config options here */
  reactCompiler: true,
  ...(installRoot
    ? { turbopack: { root: installRoot }, outputFileTracingRoot: installRoot }
    : {}),
  poweredByHeader: false,
  compress: true,
  experimental: {
    optimizePackageImports: ["lucide-react", "framer-motion", "recharts"],
  },
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          {
            key: "Permissions-Policy",
            value: "camera=(self), microphone=(), geolocation=()",
          },
        ],
      },
    ];
  },
  ...(isStandalone && !isVercel ? { output: "standalone" } : {}),
};

export default nextConfig;
