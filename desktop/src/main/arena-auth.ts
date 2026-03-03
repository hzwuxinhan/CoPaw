import { BrowserWindow, session, net } from "electron";

const ARENA_URL = "https://arena.tiktok-row.net";
const LOGIN_DONE_SENTINEL = "__ARENA_LOGIN_DONE__";

const INJECT_LOGIN_BUTTON_JS = `
(function() {
  if (document.getElementById('arena-login-done-btn')) return;
  const btn = document.createElement('button');
  btn.id = 'arena-login-done-btn';
  btn.textContent = '登录完成';
  Object.assign(btn.style, {
    position: 'fixed',
    top: '16px',
    right: '16px',
    zIndex: '2147483647',
    padding: '10px 24px',
    fontSize: '14px',
    fontWeight: '600',
    color: '#fff',
    backgroundColor: '#1677ff',
    border: 'none',
    borderRadius: '8px',
    cursor: 'pointer',
    boxShadow: '0 2px 8px rgba(0,0,0,0.15)',
    transition: 'background-color 0.2s',
  });
  btn.addEventListener('mouseenter', () => { btn.style.backgroundColor = '#4096ff'; });
  btn.addEventListener('mouseleave', () => { btn.style.backgroundColor = '#1677ff'; });
  btn.addEventListener('click', () => { document.title = '${LOGIN_DONE_SENTINEL}'; });
  document.body.appendChild(btn);
})();
`;

export function openArenaLoginWindow(backendPort: number): Promise<string | null> {
  return new Promise((resolve) => {
    let resolved = false;

    const loginSession = session.fromPartition("persist:arena-login");

    loginSession.cookies.get({}).then((cookies) => {
      return Promise.all(
        cookies.map((c) => {
          const url = `http${c.secure ? "s" : ""}://${c.domain?.replace(/^\./, "") ?? ""}${c.path ?? "/"}`;
          return loginSession.cookies.remove(url, c.name);
        }),
      );
    }).then(() => {
      const win = new BrowserWindow({
        width: 1100,
        height: 750,
        center: true,
        title: "Arena Login",
        show: false,
        webPreferences: {
          session: loginSession,
          contextIsolation: true,
          nodeIntegration: false,
        },
      });

      win.once("ready-to-show", () => {
        win.show();
      });

      win.webContents.on("did-finish-load", () => {
        win.webContents.executeJavaScript(INJECT_LOGIN_BUTTON_JS).catch((err) => {
          console.error("[arena-auth] Failed to inject login button:", err);
        });
      });

      win.webContents.on("page-title-updated", async (_event, title) => {
        if (title !== LOGIN_DONE_SENTINEL) return;

        try {
          const cookies = await loginSession.cookies.get({});
          const cookieString = cookies.map((c) => `${c.name}=${c.value}`).join("; ");

          await net.fetch(`http://127.0.0.1:${backendPort}/api/arena/auth/cookie`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ cookie: cookieString }),
          });

          resolved = true;
          resolve(cookieString);
        } catch (err) {
          console.error("[arena-auth] Failed to send cookie to backend:", err);
          resolved = true;
          resolve(null);
        } finally {
          win.close();
        }
      });

      win.on("closed", () => {
        if (!resolved) {
          resolved = true;
          resolve(null);
        }
      });

      win.loadURL(ARENA_URL).catch((err) => {
        console.error("[arena-auth] Failed to load Arena URL:", err);
        if (!resolved) {
          resolved = true;
          resolve(null);
        }
        win.close();
      });
    }).catch((err) => {
      console.error("[arena-auth] Failed to clear cookies:", err);
      if (!resolved) {
        resolved = true;
        resolve(null);
      }
    });
  });
}
