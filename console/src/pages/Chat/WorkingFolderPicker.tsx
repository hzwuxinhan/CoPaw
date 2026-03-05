import { Tooltip, Tag } from "antd";
import { FolderOpenOutlined, CloseCircleFilled } from "@ant-design/icons";
import { IconButton } from "@agentscope-ai/design";
import { SparkAttachmentLine } from "@agentscope-ai/icons";
import { useTranslation } from "react-i18next";

interface WorkingFolderPickerProps {
  value: string | null;
  onChange: (folder: string | null) => void;
}

function folderDisplayName(fullPath: string): string {
  const parts = fullPath.replace(/\/+$/, "").split("/");
  return parts[parts.length - 1] || fullPath;
}

async function selectFolder(): Promise<string | null> {
  if (!window.electronAPI?.selectFolder) return null;
  return (await window.electronAPI.selectFolder()) || null;
}

/**
 * Custom trigger placed inside the Upload component.
 * The folder button uses stopPropagation to prevent the Upload file dialog.
 */
export function AttachmentTriggerWithFolder({
  disabled,
  folderValue,
  onFolderChange,
}: {
  disabled?: boolean;
  folderValue: string | null;
  onFolderChange: (folder: string | null) => void;
}) {
  const showFolder = !!window.electronAPI?.selectFolder;

  const handleFolderClick = async (e: React.MouseEvent) => {
    e.stopPropagation();
    e.preventDefault();
    const folder = await selectFolder();
    if (folder) onFolderChange(folder);
  };

  return (
    <span style={{ display: "inline-flex", gap: 8, alignItems: "center" }}>
      {showFolder && (
        <Tooltip
          title={
            folderValue
              ? folderValue
              : undefined
          }
          placement="top"
        >
          <span
            onClick={handleFolderClick}
            style={{ display: "inline-flex" }}
          >
            <IconButton
              disabled={disabled}
              icon={
                <FolderOpenOutlined
                  style={folderValue ? { color: "#615CED" } : undefined}
                />
              }
              bordered={false}
            />
          </span>
        </Tooltip>
      )}
      <IconButton
        disabled={disabled}
        icon={<SparkAttachmentLine />}
        bordered={false}
      />
    </span>
  );
}

/**
 * Compact tag shown above the input when a folder is selected.
 */
export function WorkingFolderTag({
  value,
  onChange,
}: WorkingFolderPickerProps) {
  if (!value) return null;

  return (
    <Tag
      icon={<FolderOpenOutlined />}
      closable
      closeIcon={<CloseCircleFilled />}
      onClose={(e) => {
        e.preventDefault();
        onChange(null);
      }}
      style={{ cursor: "default", maxWidth: 260, margin: "0 0 4px 0" }}
    >
      <Tooltip title={value} placement="top">
        <span
          style={{
            display: "inline-block",
            maxWidth: 200,
            overflow: "hidden",
            textOverflow: "ellipsis",
            whiteSpace: "nowrap",
            verticalAlign: "bottom",
          }}
        >
          {folderDisplayName(value)}
        </span>
      </Tooltip>
    </Tag>
  );
}

export default function WorkingFolderPicker({
  value,
  onChange,
}: WorkingFolderPickerProps) {
  const { t } = useTranslation();

  if (!window.electronAPI?.selectFolder) return null;

  const handleSelect = async () => {
    const folder = await window.electronAPI!.selectFolder();
    if (folder) onChange(folder);
  };

  if (!value) {
    return (
      <Tag
        style={{ cursor: "pointer", userSelect: "none" }}
        icon={<FolderOpenOutlined />}
        onClick={handleSelect}
      >
        {t("workingFolder.select", "Work in folder")}
      </Tag>
    );
  }

  return (
    <Tooltip title={value} placement="top">
      <Tag
        icon={<FolderOpenOutlined />}
        closable
        closeIcon={<CloseCircleFilled />}
        onClose={(e) => {
          e.preventDefault();
          onChange(null);
        }}
        style={{ cursor: "default", maxWidth: 260 }}
      >
        <span
          style={{
            display: "inline-block",
            maxWidth: 200,
            overflow: "hidden",
            textOverflow: "ellipsis",
            whiteSpace: "nowrap",
            verticalAlign: "bottom",
          }}
        >
          {folderDisplayName(value)}
        </span>
      </Tag>
    </Tooltip>
  );
}
