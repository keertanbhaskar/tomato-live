import { afterEach, expect, it, vi } from "vitest";

afterEach(() => {
  vi.resetModules();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

it("uses the configured API origin and removes a trailing slash", async () => {
  vi.stubEnv("VITE_API_BASE_URL", "https://api.example.test/");
  const fetchMock = vi.fn().mockResolvedValue({
    ok: true,
    json: async () => ({ checks: {} }),
  });
  vi.stubGlobal("fetch", fetchMock);

  const { getHealth } = await import("./api.js");
  await getHealth();

  expect(fetchMock).toHaveBeenCalledWith("https://api.example.test/api/health");
});

it("keeps same-origin API paths when no API origin is configured", async () => {
  vi.stubEnv("VITE_API_BASE_URL", "");
  const fetchMock = vi.fn().mockResolvedValue({
    ok: true,
    json: async () => ({ checks: {} }),
  });
  vi.stubGlobal("fetch", fetchMock);

  const { getHealth } = await import("./api.js");
  await getHealth();

  expect(fetchMock).toHaveBeenCalledWith("/api/health");
});
