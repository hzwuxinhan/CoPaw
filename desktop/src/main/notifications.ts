import { Notification, BrowserWindow } from "electron";
import http from "http";

let reconnectTimer: ReturnType<typeof setTimeout> | null = null;

export function subscribeToBackendEvents(
  port: number,
  mainWindow: BrowserWindow,
): void {
  const connect = () => {
    const req = http.get(
      `http://127.0.0.1:${port}/api/arena/events`,
      { headers: { Accept: "text/event-stream" } },
      (res) => {
        let buffer = "";

        res.on("data", (chunk: Buffer) => {
          buffer += chunk.toString();
          const parts = buffer.split("\n\n");
          buffer = parts.pop() ?? "";

          for (const part of parts) {
            if (part.startsWith(":")) continue;
            const dataLine = part
              .split("\n")
              .find((l) => l.startsWith("data: "));
            if (!dataLine) continue;

            try {
              const event = JSON.parse(dataLine.slice(6));
              showNotification(event, mainWindow);
            } catch {
              // ignore malformed events
            }
          }
        });

        res.on("close", () => {
          reconnectTimer = setTimeout(connect, 3000);
        });

        res.on("error", () => {
          reconnectTimer = setTimeout(connect, 3000);
        });
      },
    );

    req.on("error", () => {
      reconnectTimer = setTimeout(connect, 3000);
    });
  };

  connect();
}

export function stopNotificationSubscription(): void {
  if (reconnectTimer) {
    clearTimeout(reconnectTimer);
    reconnectTimer = null;
  }
}

function showNotification(
  event: { type?: string; title?: string; body?: string },
  mainWindow: BrowserWindow,
): void {
  if (!event.title || !Notification.isSupported()) return;

  const n = new Notification({
    title: event.title,
    body: event.body ?? "",
  });

  n.on("click", () => {
    mainWindow.show();
    mainWindow.focus();
  });

  n.show();
}
