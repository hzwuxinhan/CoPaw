import { request } from "../request";
import { getApiUrl } from "../config";

export interface WhatsAppAuthStatus {
  authenticated: boolean;
  connected: boolean;
  wacli_installed: boolean;
  error?: string;
}

export const whatsappApi = {
  getAuthStatus: () =>
    request<WhatsAppAuthStatus>("/whatsapp/auth/status"),

  getQrStreamUrl: () => getApiUrl("/whatsapp/auth/qr"),

  logout: () =>
    request<{ ok: boolean }>("/whatsapp/auth/logout", { method: "POST" }),
};
