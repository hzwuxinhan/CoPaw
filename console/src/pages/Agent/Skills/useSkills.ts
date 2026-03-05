import { useState, useEffect, useCallback } from "react";
import { message, Modal } from "@agentscope-ai/design";
import api from "../../../api";
import type { SkillSpec, ToolDepStatus } from "../../../api/types";

export function useSkills() {
  const [skills, setSkills] = useState<SkillSpec[]>([]);
  const [loading, setLoading] = useState(false);
  const [importing, setImporting] = useState(false);
  const [toolDeps, setToolDeps] = useState<ToolDepStatus[]>([]);
  const [installingTools, setInstallingTools] = useState<Set<string>>(
    new Set(),
  );

  const fetchToolDeps = useCallback(async () => {
    try {
      const data = await api.getToolDeps();
      if (data) {
        setToolDeps(data);
      }
    } catch (error) {
      console.error("Failed to load tool deps", error);
    }
  }, []);

  const fetchSkills = async () => {
    setLoading(true);
    try {
      const data = await api.listSkills();
      if (data) {
        setSkills(data);
      }
    } catch (error) {
      console.error("Failed to load skills", error);
      message.error("Failed to load skills");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let mounted = true;

    const loadData = async () => {
      if (!mounted) return;
      await Promise.all([fetchSkills(), fetchToolDeps()]);
    };

    loadData();

    return () => {
      mounted = false;
    };
  }, [fetchToolDeps]);

  const createSkill = async (name: string, content: string) => {
    try {
      await api.createSkill(name, content);
      message.success("Created successfully");
      await fetchSkills();
      return true;
    } catch (error) {
      console.error("Failed to save skill", error);
      message.error("Failed to save");
      return false;
    }
  };

  const importFromHub = async (input: string) => {
    const text = (input || "").trim();
    if (!text) {
      message.warning("Please provide a hub skill URL");
      return false;
    }
    if (!text.startsWith("http://") && !text.startsWith("https://")) {
      message.warning(
        "Please enter a valid URL starting with http:// or https://",
      );
      return false;
    }
    try {
      setImporting(true);
      const payload = { bundle_url: text, enable: true, overwrite: false };
      const result = await api.installHubSkill(payload);
      if (result?.installed) {
        message.success(`Imported skill: ${result.name}`);
        await fetchSkills();
        return true;
      }
      message.error("Import failed");
      return false;
    } catch (error) {
      console.error("Failed to import skill from hub", error);
      message.error("Import failed");
      return false;
    } finally {
      setImporting(false);
    }
  };

  const toggleEnabled = async (skill: SkillSpec) => {
    try {
      if (skill.enabled) {
        await api.disableSkill(skill.name);
        setSkills((prev) =>
          prev.map((s) =>
            s.name === skill.name ? { ...s, enabled: false } : s,
          ),
        );
        message.success("Disabled successfully");
      } else {
        await api.enableSkill(skill.name);
        setSkills((prev) =>
          prev.map((s) =>
            s.name === skill.name ? { ...s, enabled: true } : s,
          ),
        );
        message.success("Enabled successfully");
      }
      return true;
    } catch (error) {
      console.error("Failed to toggle skill", error);
      message.error("Operation failed");
      return false;
    }
  };

  const deleteSkill = async (skill: SkillSpec) => {
    const confirmed = await new Promise<boolean>((resolve) => {
      Modal.confirm({
        title: "Confirm Delete",
        content: `Are you sure you want to delete skill "${skill.name}"? This action cannot be undone.`,
        okText: "Delete",
        okType: "danger",
        cancelText: "Cancel",
        onOk: () => resolve(true),
        onCancel: () => resolve(false),
      });
    });

    if (!confirmed) return false;

    try {
      const result = await api.deleteSkill(skill.name);
      if (result.deleted) {
        message.success("Deleted successfully");
        await fetchSkills();
        return true;
      } else {
        message.error("Failed to delete skill");
        return false;
      }
    } catch (error) {
      console.error("Failed to delete skill", error);
      message.error("Failed to delete skill");
      return false;
    }
  };

  const installTool = async (toolId: string) => {
    setInstallingTools((prev) => new Set(prev).add(toolId));
    try {
      const result = await api.installToolDep(toolId);
      if (result?.success) {
        message.success(`Installed successfully`);
        await fetchToolDeps();
      } else {
        message.error(result?.error || "Installation failed");
      }
    } catch (error) {
      console.error("Failed to install tool", error);
      message.error("Installation failed");
    } finally {
      setInstallingTools((prev) => {
        const next = new Set(prev);
        next.delete(toolId);
        return next;
      });
    }
  };

  const getSkillDeps = useCallback(
    (skillName: string): ToolDepStatus[] => {
      return toolDeps.filter((dep) => dep.skill_names.includes(skillName));
    },
    [toolDeps],
  );

  return {
    skills,
    loading,
    importing,
    toolDeps,
    installingTools,
    createSkill,
    importFromHub,
    toggleEnabled,
    deleteSkill,
    installTool,
    getSkillDeps,
  };
}
