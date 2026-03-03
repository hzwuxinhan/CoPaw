import { useCallback, useEffect, useState } from "react";
import { message } from "@agentscope-ai/design";
import api from "../../../api";
import type { MCPClientInfo, BuiltinMCPInfo } from "../../../api/types";
import { useTranslation } from "react-i18next";

export function useMCP() {
  const { t } = useTranslation();
  const [clients, setClients] = useState<MCPClientInfo[]>([]);
  const [builtinServers, setBuiltinServers] = useState<BuiltinMCPInfo[]>([]);
  const [loading, setLoading] = useState(false);

  const loadClients = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.listMCPClients();
      setClients(data);
    } catch (error) {
      console.error("Failed to load MCP clients:", error);
      message.error(t("mcp.loadError"));
    } finally {
      setLoading(false);
    }
  }, [t]);

  const loadBuiltinServers = useCallback(async () => {
    try {
      const data = await api.listBuiltinMCPServers();
      setBuiltinServers(data);
    } catch (error) {
      console.error("Failed to load built-in MCP servers:", error);
    }
  }, []);

  useEffect(() => {
    loadClients();
    loadBuiltinServers();
  }, [loadClients, loadBuiltinServers]);

  const installBuiltinServer = useCallback(
    async (key: string) => {
      try {
        await api.installBuiltinMCPServer(key);
        message.success(t("mcp.installSuccess"));
        await loadClients();
        await loadBuiltinServers();
        return true;
      } catch (error: any) {
        const errorMsg = error?.message || t("mcp.installError");
        message.error(errorMsg);
        return false;
      }
    },
    [t, loadClients, loadBuiltinServers],
  );

  const createClient = useCallback(
    async (
      key: string,
      clientData: {
        name: string;
        description?: string;
        command: string;
        enabled?: boolean;
        transport?: "stdio" | "streamable_http" | "sse";
        url?: string;
        headers?: Record<string, string>;
        args?: string[];
        env?: Record<string, string>;
        cwd?: string;
      },
    ) => {
      try {
        await api.createMCPClient({
          client_key: key,
          client: clientData,
        });
        message.success(t("mcp.createSuccess"));
        await loadClients();
        await loadBuiltinServers();
        return true;
      } catch (error: any) {
        const errorMsg = error?.message || t("mcp.createError");
        message.error(errorMsg);
        return false;
      }
    },
    [t, loadClients, loadBuiltinServers],
  );

  const updateClient = useCallback(
    async (
      key: string,
      updates: {
        name?: string;
        description?: string;
        command?: string;
        enabled?: boolean;
        transport?: "stdio" | "streamable_http" | "sse";
        url?: string;
        headers?: Record<string, string>;
        args?: string[];
        env?: Record<string, string>;
        cwd?: string;
      },
    ) => {
      try {
        await api.updateMCPClient(key, updates);
        message.success(t("mcp.updateSuccess"));
        await loadClients();
        return true;
      } catch (error: any) {
        const errorMsg = error?.message || t("mcp.updateError");
        message.error(errorMsg);
        return false;
      }
    },
    [t, loadClients],
  );

  const toggleEnabled = useCallback(
    async (client: MCPClientInfo) => {
      try {
        await api.toggleMCPClient(client.key);
        message.success(
          client.enabled ? t("mcp.disableSuccess") : t("mcp.enableSuccess"),
        );
        await loadClients();
      } catch (error) {
        message.error(t("mcp.toggleError"));
      }
    },
    [t, loadClients],
  );

  const deleteClient = useCallback(
    async (client: MCPClientInfo) => {
      try {
        await api.deleteMCPClient(client.key);
        message.success(t("mcp.deleteSuccess"));
        await loadClients();
        await loadBuiltinServers();
      } catch (error) {
        message.error(t("mcp.deleteError"));
      }
    },
    [t, loadClients, loadBuiltinServers],
  );

  return {
    clients,
    builtinServers,
    loading,
    createClient,
    updateClient,
    toggleEnabled,
    deleteClient,
    installBuiltinServer,
  };
}
