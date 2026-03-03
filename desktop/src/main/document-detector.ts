import { execFile } from "child_process";
import { promisify } from "util";
import { dialog, BrowserWindow } from "electron";

const execFileAsync = promisify(execFile);

const POLL_INTERVAL_MS = 30_000;
const LARK_DOMAIN = "larkoffice.com";

interface DetectedFile {
  appName: string;
  fileName: string;
  filePath: string;
}

interface DetectedUrl {
  browserName: string;
  url: string;
}

const INVALID_PATHS = new Set(["missing value", "missing value\n", ""]);

const OFFICE_APPS = [
  {
    processName: "Microsoft Excel",
    script: `tell application "System Events" to tell process "Microsoft Excel"
  if not (exists window 1) then return "missing value"
end tell
tell application "Microsoft Excel"
  if (count of workbooks) is 0 then return "missing value"
  return full name of active workbook
end tell`,
  },
  {
    processName: "Microsoft Word",
    script: `tell application "System Events" to tell process "Microsoft Word"
  if not (exists window 1) then return "missing value"
end tell
tell application "Microsoft Word"
  if (count of documents) is 0 then return "missing value"
  return path of active document & "/" & name of active document
end tell`,
  },
  {
    processName: "Microsoft PowerPoint",
    script: `tell application "System Events" to tell process "Microsoft PowerPoint"
  if not (exists window 1) then return "missing value"
end tell
tell application "Microsoft PowerPoint"
  if (count of presentations) is 0 then return "missing value"
  return path of active presentation & "/" & name of active presentation
end tell`,
  },
  {
    processName: "Numbers",
    script: `tell application "Numbers"
  if (count of documents) is 0 then return "missing value"
  return file of front document
end tell`,
  },
  {
    processName: "Pages",
    script: `tell application "Pages"
  if (count of documents) is 0 then return "missing value"
  return file of front document
end tell`,
  },
  {
    processName: "Keynote",
    script: `tell application "Keynote"
  if (count of documents) is 0 then return "missing value"
  return file of front document
end tell`,
  },
];

const BROWSER_APPS = [
  {
    processName: "Google Chrome",
    displayName: "Chrome",
    script: 'tell application "Google Chrome" to get URL of active tab of front window',
  },
  {
    processName: "Safari",
    displayName: "Safari",
    script: 'tell application "Safari" to get URL of front document',
  },
];

export class DocumentDetector {
  private mainWindow: BrowserWindow;
  private backendPort: number;
  private timer: ReturnType<typeof setInterval> | null = null;
  private notifiedFiles = new Set<string>();
  private notifiedUrls = new Set<string>();

  constructor(mainWindow: BrowserWindow, backendPort: number) {
    this.mainWindow = mainWindow;
    this.backendPort = backendPort;
  }

  start(): void {
    this.timer = setInterval(() => this.poll(), POLL_INTERVAL_MS);
  }

  stop(): void {
    if (this.timer) {
      clearInterval(this.timer);
      this.timer = null;
    }
  }

  private async poll(): Promise<void> {
    try {
      const runningApps = await this.getRunningApps();
      await this.detectOfficeFiles(runningApps);
      await this.detectLarkInBrowser(runningApps);
    } catch {
      // silently ignore poll errors
    }
  }

  private async getRunningApps(): Promise<string[]> {
    try {
      const { stdout } = await execFileAsync("osascript", [
        "-e",
        'tell application "System Events" to get name of every process whose background only is false',
      ]);
      return stdout.trim().split(", ");
    } catch {
      return [];
    }
  }

  private async detectOfficeFiles(runningApps: string[]): Promise<void> {
    for (const app of OFFICE_APPS) {
      if (!runningApps.includes(app.processName)) continue;

      try {
        const { stdout } = await execFileAsync("osascript", ["-e", app.script]);
        let filePath = stdout.trim();
        if (!filePath || INVALID_PATHS.has(filePath)) continue;

        // Numbers/Pages/Keynote return "alias Macintosh HD:Users:..." format
        if (filePath.startsWith("alias ")) {
          filePath = "/" + filePath.slice(6).replace(/:/g, "/").replace(/^[^/]+/, "");
        }

        if (this.notifiedFiles.has(filePath)) continue;
        this.notifiedFiles.add(filePath);

        const fileName = filePath.split("/").pop() ?? filePath;
        await this.notifyOfficeFile({
          appName: app.processName,
          fileName,
          filePath,
        });
      } catch {
        // app might not have an active document
      }
    }
  }

  private async detectLarkInBrowser(runningApps: string[]): Promise<void> {
    for (const browser of BROWSER_APPS) {
      if (!runningApps.includes(browser.processName)) continue;

      try {
        const { stdout } = await execFileAsync("osascript", [
          "-e",
          browser.script,
        ]);
        const url = stdout.trim();
        if (!url || INVALID_PATHS.has(url)) continue;

        let hostname: string;
        try {
          hostname = new URL(url).hostname;
        } catch {
          continue;
        }

        if (!hostname.endsWith(LARK_DOMAIN)) continue;
        if (this.notifiedUrls.has(url)) continue;
        this.notifiedUrls.add(url);

        await this.notifyLark({ browserName: browser.displayName, url });
      } catch {
        // browser might not have an active tab
      }
    }
  }

  private async notifyOfficeFile(detected: DetectedFile): Promise<void> {
    const result = await dialog.showMessageBox(this.mainWindow, {
      type: "info",
      title: "Arena AI",
      message: `检测到 ${detected.appName} 打开了 ${detected.fileName}，AI 助手可以帮你分析数据`,
      buttons: ["忽略", "帮我分析"],
      defaultId: 1,
      cancelId: 0,
    });

    if (result.response === 1) {
      this.mainWindow.show();
      this.mainWindow.focus();
      this.mainWindow.webContents.send("document:detected", {
        type: "office",
        filePath: detected.filePath,
        fileName: detected.fileName,
      });
    }
  }

  private async notifyLark(detected: DetectedUrl): Promise<void> {
    const result = await dialog.showMessageBox(this.mainWindow, {
      type: "info",
      title: "Arena AI",
      message: `检测到你正在 ${detected.browserName} 中使用飞书文档，AI 助手可以帮你分析`,
      buttons: ["忽略", "发送到 AI"],
      defaultId: 1,
      cancelId: 0,
    });

    if (result.response === 1) {
      this.mainWindow.show();
      this.mainWindow.focus();
      this.mainWindow.webContents.send("document:detected", {
        type: "lark",
        url: detected.url,
      });
    }
  }
}
