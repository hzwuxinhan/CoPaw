import { useState, useEffect, useCallback } from "react";
import { Button, Card, Input, message } from "@agentscope-ai/design";
import { arenaApi } from "../../../api/modules/arena";
import { useTranslation } from "react-i18next";
import styles from "./index.module.less";

export default function YouTubeSection() {
  const { t } = useTranslation();
  const [youtubeApiKey, setYoutubeApiKey] = useState("");
  const [saving, setSaving] = useState(false);

  const fetchConfig = useCallback(async () => {
    try {
      const cfg = await arenaApi.getConfig();
      setYoutubeApiKey(cfg.youtube_api_key ?? "");
    } catch {
      /* config may not exist yet */
    }
  }, []);

  useEffect(() => {
    fetchConfig();
  }, [fetchConfig]);

  const handleSave = async () => {
    setSaving(true);
    try {
      await arenaApi.saveConfig({ youtube_api_key: youtubeApiKey });
      message.success(t("mcpSettings.configSaved"));
    } catch (err) {
      message.error(err instanceof Error ? err.message : t("mcpSettings.configFailed"));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card className={styles.card} title={t("mcpSettings.youtube.title")}>
      <div className={styles.fieldRow}>
        <span className={styles.fieldLabel}>API Key</span>
        <Input
          style={{ width: 320 }}
          placeholder={t("mcpSettings.youtube.apiKeyPlaceholder")}
          value={youtubeApiKey}
          onChange={(e) => setYoutubeApiKey(e.target.value)}
        />
      </div>
      <div className={styles.actions}>
        <Button type="primary" loading={saving} onClick={handleSave}>
          {t("common.save")}
        </Button>
      </div>
    </Card>
  );
}
