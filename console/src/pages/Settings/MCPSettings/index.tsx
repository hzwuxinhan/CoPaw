import { useState, useEffect, useCallback } from "react";
import { useTranslation } from "react-i18next";
import { mcpApi } from "../../../api/modules/mcp";
import type { MCPClientInfo } from "../../../api/types";
import ArenaSection from "./ArenaSection";
import TelegramSection from "./TelegramSection";
import WhatsAppSection from "./WhatsAppSection";
import YouTubeSection from "./YouTubeSection";
import styles from "./index.module.less";

export default function MCPSettingsPage() {
  const { t } = useTranslation();
  const [clients, setClients] = useState<MCPClientInfo[]>([]);
  const [loading, setLoading] = useState(true);

  const loadClients = useCallback(async () => {
    try {
      const list = await mcpApi.listMCPClients();
      setClients(list);
    } catch {
      setClients([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadClients();
  }, [loadClients]);

  const enabledKeys = new Set(
    clients.filter((c) => c.enabled).map((c) => c.key),
  );

  const hasArena = enabledKeys.has("arena_api");
  const hasTelegram = enabledKeys.has("telegram");
  const hasWhatsApp = enabledKeys.has("whatsapp");
  const hasYouTube = enabledKeys.has("youtube");
  const hasAny = hasArena || hasTelegram || hasWhatsApp || hasYouTube;

  if (loading) {
    return (
      <div className={styles.page}>
        <div className={styles.section}>
          <h2 className={styles.sectionTitle}>{t("mcpSettings.title")}</h2>
          <p className={styles.sectionDesc}>{t("mcpSettings.description")}</p>
        </div>
        <div className={styles.emptyState}>{t("common.loading")}</div>
      </div>
    );
  }

  return (
    <div className={styles.page}>
      <div className={styles.section}>
        <h2 className={styles.sectionTitle}>{t("mcpSettings.title")}</h2>
        <p className={styles.sectionDesc}>{t("mcpSettings.description")}</p>
      </div>

      {!hasAny && (
        <div className={styles.emptyState}>
          {t("mcpSettings.noServices")}
        </div>
      )}

      {hasArena && (
        <div className={styles.mcpGroup}>
          <div className={styles.mcpGroupHeader}>
            <h3 className={styles.mcpGroupTitle}>{t("mcpSettings.group.arena")}</h3>
            <p className={styles.mcpGroupDesc}>{t("mcpSettings.group.arenaDesc")}</p>
          </div>
          <ArenaSection />
        </div>
      )}

      {hasTelegram && (
        <div className={styles.mcpGroup}>
          <div className={styles.mcpGroupHeader}>
            <h3 className={styles.mcpGroupTitle}>{t("mcpSettings.group.telegram")}</h3>
            <p className={styles.mcpGroupDesc}>{t("mcpSettings.group.telegramDesc")}</p>
          </div>
          <TelegramSection />
        </div>
      )}

      {hasWhatsApp && (
        <div className={styles.mcpGroup}>
          <div className={styles.mcpGroupHeader}>
            <h3 className={styles.mcpGroupTitle}>{t("mcpSettings.group.whatsapp")}</h3>
            <p className={styles.mcpGroupDesc}>{t("mcpSettings.group.whatsappDesc")}</p>
          </div>
          <WhatsAppSection />
        </div>
      )}

      {hasYouTube && (
        <div className={styles.mcpGroup}>
          <div className={styles.mcpGroupHeader}>
            <h3 className={styles.mcpGroupTitle}>{t("mcpSettings.group.youtube")}</h3>
            <p className={styles.mcpGroupDesc}>{t("mcpSettings.group.youtubeDesc")}</p>
          </div>
          <YouTubeSection />
        </div>
      )}
    </div>
  );
}
