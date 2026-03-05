import {
  AgentScopeRuntimeWebUI,
  IAgentScopeRuntimeWebUIOptions,
} from "@agentscope-ai/chat";
import { useEffect, useMemo, useRef, useState } from "react";
import { Modal, Button, Result } from "antd";
import { ExclamationCircleOutlined, SettingOutlined } from "@ant-design/icons";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import sessionApi from "./sessionApi";
import { useLocalStorageState } from "ahooks";
import defaultConfig, { DefaultConfig } from "./OptionsPanel/defaultConfig";
import Weather from "./Weather";
import {
  AttachmentTriggerWithFolder,
  WorkingFolderTag,
} from "./WorkingFolderPicker";
import { getApiUrl, getApiToken } from "../../api/config";
import { providerApi } from "../../api/modules/provider";
import "./index.module.less";

type OptionsConfig = DefaultConfig;

async function uploadFileToConsole(
  file: File,
): Promise<{ file_url: string; file_name: string; file_size: number }> {
  const formData = new FormData();
  formData.append("file", file);
  const headers: Record<string, string> = {};
  const token = getApiToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  const resp = await fetch(getApiUrl("/console/upload"), {
    method: "POST",
    headers,
    body: formData,
  });
  if (!resp.ok) throw new Error(`Upload failed: ${resp.status}`);
  return resp.json();
}

export default function ChatPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const chatRef = useRef<any>(null);
  const [showModelPrompt, setShowModelPrompt] = useState(false);
  const [workingFolder, setWorkingFolder] = useState<string | null>(null);
  const workingFolderRef = useRef<string | null>(null);
  workingFolderRef.current = workingFolder;
  const [optionsConfig] = useLocalStorageState<OptionsConfig>(
    "agent-scope-runtime-webui-options",
    {
      defaultValue: defaultConfig,
      listenStorageChange: true,
    },
  );

  const handleConfigureModel = () => {
    setShowModelPrompt(false);
    navigate("/models");
  };

  const handleSkipConfiguration = () => {
    setShowModelPrompt(false);
  };

  useEffect(() => {
    const pending = window.__pendingDocumentAnalysis;
    if (!pending) return;

    delete window.__pendingDocumentAnalysis;

    const ext = pending.fileName.split(".").pop()?.toLowerCase() ?? "";
    const mimeMap: Record<string, string> = {
      xlsx: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
      xls: "application/vnd.ms-excel",
      csv: "text/csv",
      doc: "application/msword",
      docx: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
      ppt: "application/vnd.ms-powerpoint",
      pptx: "application/vnd.openxmlformats-officedocument.presentationml.presentation",
      pdf: "application/pdf",
    };
    const fileType = mimeMap[ext] || "application/octet-stream";

    const fileList = [
      {
        uid: `detected_${Date.now()}`,
        name: pending.fileName,
        type: fileType,
        size: 0,
        status: "done" as const,
        response: { url: pending.fileUrl },
      },
    ];

    const timer = setTimeout(() => {
      chatRef.current?.input?.submit({
        query: `请帮我分析这个文件: ${pending.fileName}`,
        fileList,
      });
    }, 500);

    return () => clearTimeout(timer);
  });

  const options = useMemo(() => {
    const handleModelError = () => {
      setShowModelPrompt(true);
      return new Response(
        JSON.stringify({
          error: "Model not configured",
          message: "Please configure a model first",
        }),
        {
          status: 400,
          headers: { "Content-Type": "application/json" },
        },
      );
    };

    const customFetch = async (data: {
      input: any[];
      biz_params?: any;
    }): Promise<Response> => {
      try {
        const activeModels = await providerApi.getActiveModels();

        if (
          !activeModels?.active_llm?.provider_id ||
          !activeModels?.active_llm?.model
        ) {
          return handleModelError();
        }
      } catch (error) {
        console.error("Failed to check model configuration:", error);
        return handleModelError();
      }

      const { input, biz_params } = data;

      const lastMessage = input[input.length - 1];
      const session = lastMessage?.session || {};

      const session_id = window.currentSessionId || session?.session_id || "";
      const user_id = window.currentUserId || session?.user_id || "default";
      const channel = window.currentChannel || session?.channel || "console";

      const requestBody = {
        input: input.slice(-1),
        session_id,
        user_id,
        channel,
        stream: true,
        ...(workingFolderRef.current
          ? { working_folder: workingFolderRef.current }
          : {}),
        ...biz_params,
      };

      const headers: HeadersInit = {
        "Content-Type": "application/json",
      };

      const token = getApiToken();
      if (token) {
        (headers as Record<string, string>).Authorization = `Bearer ${token}`;
      }

      const url = optionsConfig?.api?.baseURL || getApiUrl("/agent/process");
      return fetch(url, {
        method: "POST",
        headers,
        body: JSON.stringify(requestBody),
      });
    };

    return {
      ...optionsConfig,
      sender: {
        ...optionsConfig?.sender,
        beforeUI: workingFolder ? (
          <WorkingFolderTag
            value={workingFolder}
            onChange={setWorkingFolder}
          />
        ) : undefined,
        attachments: optionsConfig?.sender?.attachments
          ? {
              customRequest(options: any) {
                const file: File = options.file;
                uploadFileToConsole(file)
                  .then((result) => {
                    options.onProgress({ percent: 100 });
                    options.onSuccess({ url: result.file_url });
                  })
                  .catch((err: Error) => {
                    options.onError(err);
                  });
              },
              trigger: ({
                disabled,
              }: {
                disabled?: boolean;
              }) => (
                <AttachmentTriggerWithFolder
                  disabled={disabled}
                  folderValue={workingFolder}
                  onFolderChange={setWorkingFolder}
                />
              ),
            }
          : undefined,
      },
      session: {
        multiple: true,
        api: sessionApi,
      },
      theme: {
        ...optionsConfig.theme,
      },
      api: {
        ...optionsConfig.api,
        fetch: customFetch,
        cancel(data: { session_id: string }) {
          console.log(data);
        },
      },
      customToolRenderConfig: {
        "weather search mock": Weather,
      },
    } as unknown as IAgentScopeRuntimeWebUIOptions;
  }, [optionsConfig, workingFolder]);

  return (
    <div style={{ height: "100%", width: "100%" }}>
      <AgentScopeRuntimeWebUI ref={chatRef} options={options} />

      <Modal open={showModelPrompt} closable={false} footer={null} width={480}>
        <Result
          icon={<ExclamationCircleOutlined style={{ color: "#faad14" }} />}
          title={t("modelConfig.promptTitle")}
          subTitle={t("modelConfig.promptMessage")}
          extra={[
            <Button key="skip" onClick={handleSkipConfiguration}>
              {t("modelConfig.skipButton")}
            </Button>,
            <Button
              key="configure"
              type="primary"
              icon={<SettingOutlined />}
              onClick={handleConfigureModel}
            >
              {t("modelConfig.configureButton")}
            </Button>,
          ]}
        />
      </Modal>
    </div>
  );
}
