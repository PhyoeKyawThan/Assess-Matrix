const http = require("node:http");
const { getDefaultConfig } = require("expo/metro-config");

const config = getDefaultConfig(__dirname);
const enhance = config.server.enhanceMiddleware;

// Keep cookie requests same-origin with the local Expo web server.
config.server.enhanceMiddleware = (middleware, server) => {
  const next = enhance ? enhance(middleware, server) : middleware;
  return (request, response, callback) => {
    if (!request.url?.startsWith("/api/v2/")) {
      return next(request, response, callback);
    }
    const upstream = http.request(
      {
        hostname: "127.0.0.1",
        port: 8000,
        path: request.url,
        method: request.method,
        headers: { ...request.headers, host: "localhost:8000" },
      },
      (result) => {
        response.writeHead(result.statusCode ?? 502, result.headers);
        result.pipe(response);
      },
    );
    upstream.on("error", () => {
      response.writeHead(502);
      response.end("Local Django API unavailable");
    });
    request.pipe(upstream);
  };
};

module.exports = config;
