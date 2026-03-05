/// <reference types="vite/client" />

declare module "*.less" {
  const classes: { [key: string]: string };
  export default classes;
}

interface Window {
  currentSessionId?: string;
  currentUserId?: string;
  currentChannel?: string;
  electronAPI?: {
    platform: string;
    getVersion: () => Promise<string>;
    openExternal: (url: string) => Promise<void>;
    arenaLogin: () => Promise<string | null>;
    selectFolder: () => Promise<string | null>;
    onDocumentDetected: (
      cb: (
        _event: unknown,
        data: { type: string; filePath?: string; fileName?: string; url?: string },
      ) => void,
    ) => () => void;
  };
  __pendingDocumentAnalysis?: {
    fileName: string;
    fileUrl: string;
  };
}
