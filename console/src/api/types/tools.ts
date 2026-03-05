export interface ToolDepStatus {
  id: string;
  label: string;
  description: string;
  installed: boolean;
  skill_names: string[];
}

export interface ToolInstallResult {
  id: string;
  success: boolean;
  installed: boolean;
  error?: string;
}
