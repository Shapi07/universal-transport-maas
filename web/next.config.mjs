export default {
  output: process.env.BUILD_STANDALONE === "1" ? "standalone" : undefined,
  devIndicators: false,
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination:
          (process.env.LEZDEZHET_API_URL || "http://127.0.0.1:8000") +
          "/api/:path*",
      },
    ];
  },
};
