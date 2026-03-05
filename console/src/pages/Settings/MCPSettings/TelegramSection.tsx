import { useState, useEffect, useCallback } from "react";
import { Button, Card, Input, Tag, message } from "@agentscope-ai/design";
import {
  telegramApi,
  type TelegramAuthStatus,
} from "../../../api/modules/telegram";
import { useTranslation } from "react-i18next";
import styles from "./index.module.less";

type AuthStep = "idle" | "credentials" | "waiting_code" | "waiting_password";

export default function TelegramSection() {
  const { t } = useTranslation();
  const [status, setStatus] = useState<TelegramAuthStatus | null>(null);
  const [step, setStep] = useState<AuthStep>("idle");
  const [loading, setLoading] = useState(false);
  const [logoutLoading, setLogoutLoading] = useState(false);

  const [apiId, setApiId] = useState("");
  const [apiHash, setApiHash] = useState("");
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");

  const fetchStatus = useCallback(async () => {
    try {
      const res = await telegramApi.getAuthStatus();
      setStatus(res);
    } catch {
      setStatus(null);
    }
  }, []);

  useEffect(() => {
    fetchStatus();
  }, [fetchStatus]);

  const handleStartAuth = async () => {
    if (!apiId || !apiHash || !phone) {
      message.warning(t("mcpSettings.telegram.fillAllFields"));
      return;
    }
    setLoading(true);
    try {
      const res = await telegramApi.startAuth({
        phone,
        apiId,
        apiHash,
      });
      if (res.success) {
        if (res.step === "waiting_code") {
          setStep("waiting_code");
          message.info(t("mcpSettings.telegram.codeSent"));
        } else if (res.step === "authenticated") {
          message.success(t("mcpSettings.telegram.authSuccess"));
          setStep("idle");
          fetchStatus();
        }
      } else {
        message.error(res.error || t("mcpSettings.telegram.authError"));
      }
    } catch (err) {
      message.error(
        err instanceof Error ? err.message : t("mcpSettings.telegram.authError"),
      );
    } finally {
      setLoading(false);
    }
  };

  const handleSubmitCode = async () => {
    if (!code) return;
    setLoading(true);
    try {
      const res = await telegramApi.submitCode({ code });
      if (res.success) {
        if (res.step === "waiting_password") {
          setStep("waiting_password");
          message.info(t("mcpSettings.telegram.needPassword"));
        } else if (res.step === "authenticated") {
          message.success(t("mcpSettings.telegram.authSuccess"));
          setStep("idle");
          resetForm();
          fetchStatus();
        }
      } else {
        message.error(res.error || t("mcpSettings.telegram.codeError"));
      }
    } catch (err) {
      message.error(
        err instanceof Error ? err.message : t("mcpSettings.telegram.codeError"),
      );
    } finally {
      setLoading(false);
    }
  };

  const handleSubmitPassword = async () => {
    if (!password) return;
    setLoading(true);
    try {
      const res = await telegramApi.submitPassword({ password });
      if (res.success && res.step === "authenticated") {
        message.success(t("mcpSettings.telegram.authSuccess"));
        setStep("idle");
        resetForm();
        fetchStatus();
      } else {
        message.error(
          res.error || t("mcpSettings.telegram.passwordError"),
        );
      }
    } catch (err) {
      message.error(
        err instanceof Error
          ? err.message
          : t("mcpSettings.telegram.passwordError"),
      );
    } finally {
      setLoading(false);
    }
  };

  const handleLogout = async () => {
    setLogoutLoading(true);
    try {
      await telegramApi.logout();
      message.success(t("mcpSettings.telegram.logoutSuccess"));
      await fetchStatus();
    } catch (err) {
      message.error(
        err instanceof Error
          ? err.message
          : t("mcpSettings.telegram.logoutFailed"),
      );
    } finally {
      setLogoutLoading(false);
    }
  };

  const resetForm = () => {
    setApiId("");
    setApiHash("");
    setPhone("");
    setCode("");
    setPassword("");
  };

  const authenticated = status?.authenticated ?? false;

  return (
    <Card className={styles.card} title={t("mcpSettings.telegram.title")}>
      {!status?.tgcli_installed && status !== null && (
        <div className={styles.statusRow}>
          <Tag color="warning">
            {t("mcpSettings.telegram.tgcliNotInstalled")}
          </Tag>
        </div>
      )}

      <div className={styles.statusRow}>
        <span>{t("mcpSettings.telegram.status")}</span>
        {authenticated ? (
          <Tag color="success">{t("mcpSettings.telegram.connected")}</Tag>
        ) : (
          <Tag color="default">{t("mcpSettings.telegram.notConnected")}</Tag>
        )}
      </div>

      {!authenticated && step === "idle" && (
        <div className={styles.actions}>
          <Button
            type="primary"
            onClick={() => setStep("credentials")}
            disabled={status !== null && !status.tgcli_installed}
          >
            {t("mcpSettings.telegram.login")}
          </Button>
        </div>
      )}

      {!authenticated && step === "credentials" && (
        <div style={{ marginTop: 16, display: "flex", flexDirection: "column", gap: 12 }}>
          <div className={styles.fieldRow}>
            <span className={styles.fieldLabel}>API ID</span>
            <Input
              value={apiId}
              onChange={(e) => setApiId(e.target.value)}
              placeholder={t("mcpSettings.telegram.apiIdPlaceholder")}
            />
          </div>
          <div className={styles.fieldRow}>
            <span className={styles.fieldLabel}>API Hash</span>
            <Input
              value={apiHash}
              onChange={(e) => setApiHash(e.target.value)}
              placeholder={t("mcpSettings.telegram.apiHashPlaceholder")}
            />
          </div>
          <div className={styles.fieldRow}>
            <span className={styles.fieldLabel}>
              {t("mcpSettings.telegram.phoneLabel")}
            </span>
            <Input
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder={t("mcpSettings.telegram.phonePlaceholder")}
            />
          </div>
          <div className={styles.actions}>
            <Button type="primary" loading={loading} onClick={handleStartAuth}>
              {t("mcpSettings.telegram.sendCode")}
            </Button>
            <Button
              onClick={() => {
                setStep("idle");
                resetForm();
              }}
            >
              {t("common.cancel")}
            </Button>
          </div>
        </div>
      )}

      {step === "waiting_code" && (
        <div style={{ marginTop: 16, display: "flex", flexDirection: "column", gap: 12 }}>
          <div className={styles.fieldRow}>
            <span className={styles.fieldLabel}>
              {t("mcpSettings.telegram.codeLabel")}
            </span>
            <Input
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder={t("mcpSettings.telegram.codePlaceholder")}
              onPressEnter={handleSubmitCode}
            />
          </div>
          <div className={styles.actions}>
            <Button type="primary" loading={loading} onClick={handleSubmitCode}>
              {t("mcpSettings.telegram.verifyCode")}
            </Button>
            <Button
              onClick={() => {
                setStep("idle");
                resetForm();
              }}
            >
              {t("common.cancel")}
            </Button>
          </div>
        </div>
      )}

      {step === "waiting_password" && (
        <div style={{ marginTop: 16, display: "flex", flexDirection: "column", gap: 12 }}>
          <div className={styles.fieldRow}>
            <span className={styles.fieldLabel}>
              {t("mcpSettings.telegram.passwordLabel")}
            </span>
            <Input.Password
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={t("mcpSettings.telegram.passwordPlaceholder")}
              onPressEnter={handleSubmitPassword}
            />
          </div>
          <div className={styles.actions}>
            <Button
              type="primary"
              loading={loading}
              onClick={handleSubmitPassword}
            >
              {t("mcpSettings.telegram.verifyPassword")}
            </Button>
            <Button
              onClick={() => {
                setStep("idle");
                resetForm();
              }}
            >
              {t("common.cancel")}
            </Button>
          </div>
        </div>
      )}

      {authenticated && (
        <div className={styles.actions}>
          <Button danger loading={logoutLoading} onClick={handleLogout}>
            {t("mcpSettings.telegram.logout")}
          </Button>
        </div>
      )}
    </Card>
  );
}
