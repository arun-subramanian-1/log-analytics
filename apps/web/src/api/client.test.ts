import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

describe("api client", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
    localStorage.clear();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("login posts credentials and returns token payload", async () => {
    const mockResponse = {
      access_token: "tok-1",
      tenant_id: "default-tenant",
      roles: ["analyst"],
    };
    vi.mocked(fetch).mockResolvedValueOnce(
      new Response(JSON.stringify(mockResponse), { status: 200 }),
    );

    const { api } = await import("./client");
    const result = await api.login("user", "pass", "default-tenant");

    expect(result.access_token).toBe("tok-1");
    expect(fetch).toHaveBeenCalledWith(
      "/api/v1/auth/login",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("throws when response is not ok", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(new Response("bad credentials", { status: 401 }));

    const { api } = await import("./client");
    await expect(api.login("u", "p", "t")).rejects.toThrow("bad credentials");
  });

  it("attaches bearer token when present", async () => {
    localStorage.setItem("token", "abc");
    vi.mocked(fetch).mockResolvedValueOnce(new Response("[]", { status: 200 }));

    const { api } = await import("./client");
    await api.listCases();

    const init = vi.mocked(fetch).mock.calls[0][1] as RequestInit;
    expect((init.headers as Record<string, string>).Authorization).toBe("Bearer abc");
  });

  it("listCases passes filter query params", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(new Response("[]", { status: 200 }));

    const { api } = await import("./client");
    await api.listCases({ status: "open", product: "log-insights", error_id: "E1" });

    expect(fetch).toHaveBeenCalledWith(
      "/api/v1/cases?status=open&product=log-insights&error_id=E1",
      expect.any(Object),
    );
  });

  it("getOidcConfig fetches OIDC settings", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      new Response(JSON.stringify({ enabled: true, issuer: "https://idp" }), { status: 200 }),
    );

    const { api } = await import("./client");
    const cfg = await api.getOidcConfig();
    expect(cfg.enabled).toBe(true);
    expect(cfg.issuer).toBe("https://idp");
  });

  it("getCase and createCase call correct endpoints", async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            id: "c1",
            tenant_id: "t1",
            title: "VPN",
            status: "open",
            created_at: "2024-01-01",
            updated_at: "2024-01-02",
            collection_requests: [],
          }),
          { status: 200 },
        ),
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            id: "c2",
            tenant_id: "t1",
            title: "New",
            status: "open",
            created_at: "2024-01-01",
            updated_at: "2024-01-02",
          }),
          { status: 200 },
        ),
      );

    const { api } = await import("./client");
    const detail = await api.getCase("c1");
    expect(detail.id).toBe("c1");

    const created = await api.createCase("New case", "1.0.0");
    expect(created.title).toBe("New");
    expect(fetch).toHaveBeenLastCalledWith(
      "/api/v1/cases",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("uploadLogs posts multipart form", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      new Response(JSON.stringify({ batch_id: "b1" }), { status: 200 }),
    );

    const { api } = await import("./client");
    const file = new File(["log line"], "app.log", { type: "text/plain" });
    const result = await api.uploadLogs("case-1", file, "raw_text");

    expect(result.batch_id).toBe("b1");
    const [url, init] = vi.mocked(fetch).mock.calls[0];
    expect(url).toBe("/api/v1/cases/case-1/upload");
    expect(init?.method).toBe("POST");
    expect(init?.body).toBeInstanceOf(FormData);
  });

  it("listDevices and listPlaybooks return arrays", async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify([
            { id: "d1", hostname: "host", os: "windows", agent_version: "1.0" },
          ]),
          { status: 200 },
        ),
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify([
            {
              playbook_id: "pb1",
              title: "Auth",
              root_cause: "timeout",
              steps: [{ order: 1, title: "Fix", description: "retry" }],
            },
          ]),
          { status: 200 },
        ),
      );

    const { api } = await import("./client");
    expect((await api.listDevices())[0].hostname).toBe("host");
    expect((await api.listPlaybooks())[0].playbook_id).toBe("pb1");
  });

  it("diagnose builds query params", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          case_id: "c1",
          hypotheses: [],
          manifest: { customer_message: "hi", items: [] },
        }),
        { status: 200 },
      ),
    );

    const { api } = await import("./client");
    await api.diagnose("c1", "AUTH_TIMEOUT", "AuthService");

    expect(fetch).toHaveBeenCalledWith(
      "/api/v1/diagnose/c1?error_code=AUTH_TIMEOUT&module=AuthService",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("subscribeCaseEvents parses JSON messages and closes", async () => {
    localStorage.setItem("token", "sse-tok");
    const instances: MockEventSource[] = [];
    class MockEventSource {
      url: string;
      onmessage: ((e: MessageEvent) => void) | null = null;
      close = vi.fn();
      constructor(url: string) {
        this.url = url;
        instances.push(this);
      }
    }
    vi.stubGlobal("EventSource", MockEventSource);

    const onEvent = vi.fn();
    const { api } = await import("./client");
    const unsubscribe = api.subscribeCaseEvents("case-1", onEvent);

    expect(instances[0].url).toContain("/api/v1/cases/case-1/events?token=sse-tok");
    instances[0].onmessage?.({ data: '{"type":"resolution.matched"}' } as MessageEvent);
    expect(onEvent).toHaveBeenCalledWith({ type: "resolution.matched" });

    unsubscribe();
    expect(instances[0].close).toHaveBeenCalled();
  });
});
