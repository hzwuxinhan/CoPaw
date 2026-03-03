import { request } from "../request";

export const arenaApi = {
  getAuthStatus: () =>
    request<{ logged_in: boolean; username?: string }>("/arena/auth/status"),

  setCookie: (cookie: string) =>
    request("/arena/auth/cookie", {
      method: "POST",
      body: JSON.stringify({ cookie }),
    }),

  clearCookie: () =>
    request("/arena/auth/cookie", { method: "DELETE" }),

  getTenants: () =>
    request<{ tenant_id: string; tenant_name: string }[]>("/arena/tenants"),

  getCurrentTenant: () =>
    request<{ tenant_id: string; tenant_name: string }>("/arena/tenant"),

  setTenant: (tenant_id: string, tenant_name: string) =>
    request("/arena/tenant", {
      method: "PUT",
      body: JSON.stringify({ tenant_id, tenant_name }),
    }),

  getConfig: () =>
    request<{ x_tt_env?: string; youtube_api_key?: string }>("/arena/config"),

  saveConfig: (config: { x_tt_env?: string; youtube_api_key?: string }) =>
    request("/arena/config", {
      method: "POST",
      body: JSON.stringify(config),
    }),
};
