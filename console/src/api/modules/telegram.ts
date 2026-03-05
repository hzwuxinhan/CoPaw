import { request } from "../request";

export interface TelegramAuthStatus {
  authenticated: boolean;
  tgcli_installed: boolean;
  server_running: boolean;
  error?: string;
}

export interface TelegramAuthResponse {
  success: boolean;
  step?: "waiting_code" | "waiting_password" | "authenticated";
  message?: string;
  error?: string;
}

export const telegramApi = {
  getAuthStatus: () =>
    request<TelegramAuthStatus>("/telegram/auth/status"),

  startAuth: (data: { phone: string; apiId: string; apiHash: string }) =>
    request<TelegramAuthResponse>("/telegram/auth/start", {
      method: "POST",
      body: JSON.stringify({
        phone: data.phone,
        api_id: data.apiId,
        api_hash: data.apiHash,
      }),
    }),

  submitCode: (data: { code: string }) =>
    request<TelegramAuthResponse>("/telegram/auth/code", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  submitPassword: (data: { password: string }) =>
    request<TelegramAuthResponse>("/telegram/auth/password", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  logout: () =>
    request<{ ok: boolean }>("/telegram/auth/logout", { method: "POST" }),
};
