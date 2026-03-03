import { useState, useEffect, useCallback, useRef } from "react";
import { Button, Card, Tag, message } from "@agentscope-ai/design";
import { whatsappApi, type WhatsAppAuthStatus } from "../../../api/modules/whatsapp";
import { useTranslation } from "react-i18next";
import styles from "./index.module.less";

interface QRData {
  width: number;
  height: number;
  modules: boolean[][];
}

function QRCodeSVG({ data }: { data: QRData }) {
  const padding = 4;
  const viewBox = `0 0 ${data.width + padding * 2} ${data.height + padding * 2}`;

  return (
    <svg
      className={styles.qrSvg}
      viewBox={viewBox}
      width={280}
      height={280}
      shapeRendering="crispEdges"
    >
      <rect x={0} y={0} width={data.width + padding * 2} height={data.height + padding * 2} fill="#fff" />
      {data.modules.map((row, y) =>
        row.map((dark, x) =>
          dark ? (
            <rect key={`${y}-${x}`} x={x + padding} y={y + padding} width={1} height={1} fill="#000" />
          ) : null,
        ),
      )}
    </svg>
  );
}

export default function WhatsAppSection() {
  const { t } = useTranslation();
  const [status, setStatus] = useState<WhatsAppAuthStatus | null>(null);
  const [qrData, setQrData] = useState<QRData | null>(null);
  const [scanning, setScanning] = useState(false);
  const [logoutLoading, setLogoutLoading] = useState(false);
  const eventSourceRef = useRef<EventSource | null>(null);

  const fetchStatus = useCallback(async () => {
    try {
      const res = await whatsappApi.getAuthStatus();
      setStatus(res);
    } catch {
      setStatus(null);
    }
  }, []);

  useEffect(() => {
    fetchStatus();
    return () => {
      eventSourceRef.current?.close();
    };
  }, [fetchStatus]);

  const startQrAuth = () => {
    setScanning(true);
    setQrData(null);

    const url = whatsappApi.getQrStreamUrl();
    const es = new EventSource(url);
    eventSourceRef.current = es;

    es.addEventListener("qr", (e) => {
      try {
        const data: QRData = JSON.parse(e.data);
        setQrData(data);
      } catch { /* ignore parse errors */ }
    });

    es.addEventListener("authenticated", () => {
      message.success(t("mcpSettings.whatsapp.authSuccess"));
      setScanning(false);
      setQrData(null);
      es.close();
      fetchStatus();
    });

    es.addEventListener("timeout", () => {
      message.warning(t("mcpSettings.whatsapp.authTimeout"));
      setScanning(false);
      setQrData(null);
      es.close();
    });

    es.addEventListener("error", (e) => {
      const data = (e as MessageEvent).data;
      if (data) {
        try {
          const parsed = JSON.parse(data);
          message.error(parsed.error || t("mcpSettings.whatsapp.authError"));
        } catch {
          message.error(t("mcpSettings.whatsapp.authError"));
        }
      }
      setScanning(false);
      setQrData(null);
      es.close();
    });

    es.onerror = () => {
      if (es.readyState === EventSource.CLOSED) {
        setScanning(false);
      }
    };
  };

  const stopQrAuth = () => {
    eventSourceRef.current?.close();
    eventSourceRef.current = null;
    setScanning(false);
    setQrData(null);
  };

  const handleLogout = async () => {
    setLogoutLoading(true);
    try {
      await whatsappApi.logout();
      message.success(t("mcpSettings.whatsapp.logoutSuccess"));
      await fetchStatus();
    } catch (err) {
      message.error(err instanceof Error ? err.message : t("mcpSettings.whatsapp.logoutFailed"));
    } finally {
      setLogoutLoading(false);
    }
  };

  const authenticated = status?.authenticated ?? false;

  return (
    <Card className={styles.card} title={t("mcpSettings.whatsapp.title")}>
      {!status?.wacli_installed && status !== null && (
        <div className={styles.statusRow}>
          <Tag color="warning">{t("mcpSettings.whatsapp.wacliNotInstalled")}</Tag>
        </div>
      )}

      <div className={styles.statusRow}>
        <span>{t("mcpSettings.whatsapp.status")}</span>
        {authenticated ? (
          <Tag color="success">{t("mcpSettings.whatsapp.connected")}</Tag>
        ) : (
          <Tag color="default">{t("mcpSettings.whatsapp.notConnected")}</Tag>
        )}
      </div>

      {!authenticated && !scanning && (
        <div className={styles.actions}>
          <Button
            type="primary"
            onClick={startQrAuth}
            disabled={status !== null && !status.wacli_installed}
          >
            {t("mcpSettings.whatsapp.scanQr")}
          </Button>
        </div>
      )}

      {scanning && (
        <div className={styles.qrContainer}>
          {qrData ? (
            <>
              <QRCodeSVG data={qrData} />
              <span style={{ color: "#999", fontSize: 13 }}>
                {t("mcpSettings.whatsapp.scanHint")}
              </span>
            </>
          ) : (
            <span style={{ color: "#999" }}>{t("mcpSettings.whatsapp.waitingQr")}</span>
          )}
          <Button onClick={stopQrAuth}>{t("common.cancel")}</Button>
        </div>
      )}

      {authenticated && (
        <div className={styles.actions}>
          <Button danger loading={logoutLoading} onClick={handleLogout}>
            {t("mcpSettings.whatsapp.logout")}
          </Button>
        </div>
      )}
    </Card>
  );
}
