import { request } from "../request";
import type { ToolDepStatus, ToolInstallResult } from "../types";

export const toolsApi = {
  getToolDeps: () => request<ToolDepStatus[]>("/tools/deps"),

  getSkillDeps: (skillName: string) =>
    request<ToolDepStatus[]>(`/tools/deps/${encodeURIComponent(skillName)}`),

  installToolDep: (toolId: string) =>
    request<ToolInstallResult>("/tools/deps/install", {
      method: "POST",
      body: JSON.stringify({ tool_id: toolId }),
    }),
};
