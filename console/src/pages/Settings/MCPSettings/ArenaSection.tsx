import { useState, useEffect, useCallback } from "react";
import { Button, Card, Select, Input, Tag, message } from "@agentscope-ai/design";
import { arenaApi } from "../../../api/modules/arena";
import { useTranslation } from "react-i18next";
import styles from "./index.module.less";

declare global {
  interface Window {
    electronAPI?: {
      arenaLogin: () => Promise<string | null>;
    };
  }
}

interface Tenant {
  tenant_id: string;
  tenant_name: string;
}

export default function ArenaSection() {
  const { t } = useTranslation();

  const [loggedIn, setLoggedIn] = useState(false);
  const [arenaName, setArenaName] = useState("");
  const [cookieInput, setCookieInput] = useState("");
  const [showCookieInput, setShowCookieInput] = useState(false);
  const [authLoading, setAuthLoading] = useState(false);

  const [tenants, setTenants] = useState<Tenant[]>([]);
  const [currentTenantId, setCurrentTenantId] = useState<string>("");
  const [tenantLoading, setTenantLoading] = useState(false);

  const [xTtEnv, setXTtEnv] = useState("");
  const [configSaving, setConfigSaving] = useState(false);

  const fetchAuthStatus = useCallback(async () => {
    try {
      const res = await arenaApi.getAuthStatus();
      setLoggedIn(res.logged_in);
      setArenaName((res as { arena_name?: string }).arena_name ?? "");
    } catch {
      setLoggedIn(false);
      setArenaName("");
    }
  }, []);

  const fetchTenants = useCallback(async () => {
    try {
      const res = await arenaApi.getTenants();
      const raw = Array.isArray(res) ? res : (res as { tenants?: Tenant[] })?.tenants;
      const list = Array.isArray(raw) ? raw : [];
      setTenants(list.map((t) => ({ tenant_id: t.tenant_id ?? "", tenant_name: t.tenant_name ?? "" })));
    } catch {
      setTenants([]);
    }
  }, []);

  const fetchCurrentTenant = useCallback(async () => {
    try {
      const t = await arenaApi.getCurrentTenant();
      setCurrentTenantId(t.tenant_id ?? "");
    } catch {
      setCurrentTenantId("");
    }
  }, []);

  const fetchConfig = useCallback(async () => {
    try {
      const cfg = await arenaApi.getConfig();
      setXTtEnv(cfg.x_tt_env ?? "");
    } catch {
      /* config may not exist yet */
    }
  }, []);

  useEffect(() => {
    fetchAuthStatus();
    fetchTenants();
    fetchCurrentTenant();
    fetchConfig();
  }, [fetchAuthStatus, fetchTenants, fetchCurrentTenant, fetchConfig]);

  const handleLogin = async () => {
    if (window.electronAPI?.arenaLogin) {
      setAuthLoading(true);
      try {
        const cookie = await window.electronAPI.arenaLogin();
        if (cookie) {
          await arenaApi.setCookie(cookie);
          message.success(t("mcpSettings.arena.loginSuccess"));
          await fetchAuthStatus();
          fetchTenants();
        }
      } catch (err) {
        message.error(err instanceof Error ? err.message : t("mcpSettings.arena.loginFailed"));
      } finally {
        setAuthLoading(false);
      }
    } else {
      setShowCookieInput(true);
    }
  };

  const handleCookieSubmit = async () => {
    if (!cookieInput.trim()) return;
    setAuthLoading(true);
    try {
      await arenaApi.setCookie(cookieInput.trim());
      message.success(t("mcpSettings.arena.cookieSuccess"));
      setCookieInput("");
      setShowCookieInput(false);
      await fetchAuthStatus();
      fetchTenants();
    } catch (err) {
      message.error(err instanceof Error ? err.message : t("mcpSettings.arena.cookieFailed"));
    } finally {
      setAuthLoading(false);
    }
  };

  const handleLogout = async () => {
    try {
      await arenaApi.clearCookie();
      message.success(t("mcpSettings.arena.logoutSuccess"));
      setLoggedIn(false);
      setArenaName("");
      setTenants([]);
      setCurrentTenantId("");
    } catch (err) {
      message.error(err instanceof Error ? err.message : t("mcpSettings.arena.logoutFailed"));
    }
  };

  const handleTenantChange = async (value: string) => {
    const tenant = tenants.find((t) => t.tenant_id === value);
    if (!tenant) return;
    setTenantLoading(true);
    try {
      await arenaApi.setTenant(tenant.tenant_id, tenant.tenant_name);
      setCurrentTenantId(tenant.tenant_id);
      message.success(`${t("mcpSettings.arena.tenantSwitched")} ${tenant.tenant_name}`);
    } catch (err) {
      message.error(err instanceof Error ? err.message : t("mcpSettings.arena.tenantFailed"));
    } finally {
      setTenantLoading(false);
    }
  };

  const handleSaveConfig = async () => {
    setConfigSaving(true);
    try {
      await arenaApi.saveConfig({ x_tt_env: xTtEnv });
      message.success(t("mcpSettings.configSaved"));
    } catch (err) {
      message.error(err instanceof Error ? err.message : t("mcpSettings.configFailed"));
    } finally {
      setConfigSaving(false);
    }
  };

  return (
    <>
      <Card className={styles.card} title={t("mcpSettings.arena.authTitle")}>
        <div className={styles.statusRow}>
          <span>{t("mcpSettings.arena.loginStatus")}</span>
          {loggedIn ? (
            <Tag color="success">{t("mcpSettings.arena.loggedIn")} — {arenaName}</Tag>
          ) : (
            <Tag color="default">{t("mcpSettings.arena.notLoggedIn")}</Tag>
          )}
        </div>
        <div className={styles.actions}>
          {!loggedIn && (
            <Button type="primary" loading={authLoading} onClick={handleLogin}>
              {t("mcpSettings.arena.login")}
            </Button>
          )}
          {loggedIn && (
            <Button danger onClick={handleLogout}>
              {t("mcpSettings.arena.logout")}
            </Button>
          )}
        </div>
        {showCookieInput && !loggedIn && (
          <div className={styles.cookieInputRow}>
            <Input.TextArea
              placeholder={t("mcpSettings.arena.cookiePlaceholder")}
              value={cookieInput}
              onChange={(e) => setCookieInput(e.target.value)}
              rows={3}
              style={{ flex: 1 }}
            />
            <div className={styles.cookieActions}>
              <Button type="primary" loading={authLoading} onClick={handleCookieSubmit}>
                {t("common.confirm")}
              </Button>
              <Button onClick={() => setShowCookieInput(false)}>{t("common.cancel")}</Button>
            </div>
          </div>
        )}
      </Card>

      <Card className={styles.card} title={t("mcpSettings.arena.tenantTitle")}>
        <div className={styles.fieldRow}>
          <span className={styles.fieldLabel}>{t("mcpSettings.arena.currentTenant")}</span>
          <Select
            style={{ width: 320 }}
            placeholder={t("mcpSettings.arena.selectTenant")}
            value={currentTenantId || undefined}
            loading={tenantLoading}
            onChange={handleTenantChange}
            options={tenants.map((t) => ({ label: t.tenant_name, value: t.tenant_id }))}
            disabled={!loggedIn || tenants.length === 0}
          />
        </div>
      </Card>

      <Card className={styles.card} title={t("mcpSettings.arena.configTitle")}>
        <div className={styles.fieldRow}>
          <span className={styles.fieldLabel}>x-tt-env</span>
          <Input
            style={{ width: 320 }}
            placeholder={t("mcpSettings.arena.ttEnvPlaceholder")}
            value={xTtEnv}
            onChange={(e) => setXTtEnv(e.target.value)}
          />
        </div>
        <div className={styles.actions}>
          <Button type="primary" loading={configSaving} onClick={handleSaveConfig}>
            {t("common.save")}
          </Button>
        </div>
      </Card>
    </>
  );
}
