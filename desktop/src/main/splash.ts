import { BrowserWindow } from "electron";

let splashWindow: BrowserWindow | null = null;

const SPLASH_HTML = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Arena AI Client</title>
  <style>
    * { margin: 0; padding: 0; box-sizing: border-box; }

    body {
      width: 420px;
      height: 320px;
      display: flex;
      align-items: center;
      justify-content: center;
      background: transparent;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto,
        "Helvetica Neue", Arial, "Noto Sans", sans-serif;
      -webkit-app-region: drag;
      user-select: none;
      overflow: hidden;
    }

    .container {
      width: 388px;
      height: 288px;
      background: #ffffff;
      border-radius: 12px;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 20px;
      box-shadow: 0px 4px 6px 0px rgba(0, 0, 0, 0.08),
                  0 12px 40px rgba(97, 92, 237, 0.10);
      border: 1px solid #e6e8ee;
      position: relative;
      overflow: hidden;
    }

    .container::before {
      content: '';
      position: absolute;
      top: 0;
      left: 0;
      right: 0;
      height: 3px;
      background: linear-gradient(90deg, #615CED, #9189FA, #615CED);
      background-size: 200% 100%;
      animation: gradientSlide 2s ease-in-out infinite;
    }

    @keyframes gradientSlide {
      0% { background-position: 0% 50%; }
      50% { background-position: 100% 50%; }
      100% { background-position: 0% 50%; }
    }


    .logo-row {
      display: flex;
      align-items: center;
    }

    .logo {
      height: 40px;
      width: auto;
    }

    .status-row {
      display: flex;
      align-items: center;
      gap: 10px;
      margin-top: 4px;
    }

    .spinner {
      width: 16px;
      height: 16px;
      border: 2px solid rgba(97, 92, 237, 0.15);
      border-top-color: #615CED;
      border-radius: 50%;
      animation: spin 0.8s linear infinite;
    }

    @keyframes spin {
      to { transform: rotate(360deg); }
    }

    #status {
      font-size: 13px;
      color: rgba(38, 36, 76, 0.45);
      letter-spacing: 0.2px;
    }
  </style>
</head>
<body>
  <div class="container">
    <div class="logo-row">
      <svg class="logo" viewBox="0 0 124 28" fill="none" xmlns="http://www.w3.org/2000/svg">
        <g fill="#1a1a1a" clip-path="url(#iconArenaNewIcon_svg__a)">
          <path d="M40.008 28H24.017c0-6.632-5.376-12.008-12.009-12.008V0c15.464 0 28 12.536 28 28M12.008 15.991V28H6.005a6.004 6.004 0 1 1-.001-12.008h6.004M80.365 10.636a8.653 8.653 0 0 0-8.654 8.654 8.653 8.653 0 0 0 8.654 8.655 8.66 8.66 0 0 0 7.94-5.207h-3.383a5.717 5.717 0 0 1-10.155-2.298h14.177q.075-.565.075-1.15a8.654 8.654 0 0 0-8.654-8.654m-5.531 7.218a5.715 5.715 0 0 1 11.062 0H74.833M104.656 17.291v10.651q0 .002-.003.003h-2.778q-.002 0-.003-.003V17.914c0-2.38-1.885-4.369-4.264-4.408a4.34 4.34 0 0 0-4.412 4.337v10.1q0 .002-.003.003h-2.778q-.002 0-.003-.003V10.5q0-.002.003-.003h2.778q.001 0 .003.003v2.189c.446-.38.578-.586 1.45-1.132 2.715-1.533 5.791-1.12 7.945.882a6.4 6.4 0 0 1 1.746 2.725c.211.655.318 1.44.318 2.128zM71.612 10.901v2.94c-1.45-.456-3.182-.543-4.538.229a4.37 4.37 0 0 0-2.121 2.968q-.075.399-.075.805v10.1q0 .002-.003.003h-2.777q-.002 0-.003-.003V10.5q0-.002.003-.003h2.777l.003.003v2.189c.447-.38.578-.586 1.45-1.132 1.725-.974 3.596-1.163 5.284-.657zM56.934 12.696a8.654 8.654 0 1 0 0 13.19v2.06h2.873V10.496h-2.873zm0 7.717a5.715 5.715 0 1 1-11.207-2.243 5.715 5.715 0 0 1 11.207 2.242zM120.299 12.696a8.654 8.654 0 1 0 0 13.19v2.06h2.874V10.496h-2.874zm0 7.717a5.715 5.715 0 1 1-11.206-2.244 5.715 5.715 0 0 1 11.206 2.243z"/>
        </g>
        <defs>
          <clipPath id="iconArenaNewIcon_svg__a"><path fill="#fff" d="M0 0h123.173v28H0z"/></clipPath>
        </defs>
      </svg>
    </div>
    <div class="status-row">
      <div class="spinner"></div>
      <span id="status">Starting</span>
    </div>
  </div>
</body>
</html>`;

/**
 * Create and show the splash window.
 * Resolves once the HTML has finished loading so callers can be sure
 * status updates are visible before starting heavy work.
 */
export function showSplash(): Promise<BrowserWindow> {
  return new Promise((resolve) => {
    splashWindow = new BrowserWindow({
      width: 420,
      height: 320,
      frame: false,
      transparent: true,
      hasShadow: false,
      resizable: false,
      center: true,
      alwaysOnTop: true,
      skipTaskbar: true,
      webPreferences: {
        nodeIntegration: false,
        contextIsolation: true,
      },
    });

    splashWindow.loadURL(
      `data:text/html;charset=utf-8,${encodeURIComponent(SPLASH_HTML)}`,
    );

    splashWindow.webContents.on("did-finish-load", () => {
      resolve(splashWindow!);
    });

    splashWindow.on("closed", () => {
      splashWindow = null;
    });
  });
}

export function updateSplashStatus(message: string): void {
  if (splashWindow && !splashWindow.isDestroyed()) {
    splashWindow.webContents.executeJavaScript(
      `document.getElementById('status')&&(document.getElementById('status').textContent=${JSON.stringify(message)})`,
    );
  }
}

export function closeSplash(): void {
  if (splashWindow && !splashWindow.isDestroyed()) {
    splashWindow.close();
    splashWindow = null;
  }
}
