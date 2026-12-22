import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

/** The part of the proxy used below. Its own types need @types/node, which nothing else here uses. */
interface ProxyEvents {
  on(
    event: "proxyRes",
    listener: (
      fromBackend: { complete: boolean; on(event: "close", listener: () => void): void },
      request: unknown,
      toBrowser: { destroy(): void },
    ) => void,
  ): void;
}

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // Forward API calls to the FastAPI backend.
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        // Without this, a progress stream stays open and silent when the backend stops,
        // so the page never learns that it lost the connection.
        configure: (proxy) =>
          (proxy as unknown as ProxyEvents).on("proxyRes", (fromBackend, _request, toBrowser) =>
            fromBackend.on("close", () => {
              if (!fromBackend.complete) toBrowser.destroy();
            }),
          ),
      },
    },
  },
});
