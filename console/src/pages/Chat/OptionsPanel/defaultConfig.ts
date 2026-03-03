const defaultConfig = {
  theme: {
    colorPrimary: "#615CED",
    darkMode: false,
    prefix: "arena",
    leftHeader: {
      logo: "",
      title: "Arena AI Client",
    },
  },
  sender: {
    attachments: false,
    maxLength: 10000,
    disclaimer: "Works for you, grows with you",
  },
  welcome: {
    greeting: "你好，我是你的AI助手",
    description:
      "我可以帮你使用Arena平台、发送 WhatsApp 消息、分析 YouTube 视频等。",
    prompts: [
      {
        value: "查询主播联系方式",
      },
      {
        value: "能告诉我你有哪些能力吗？",
      },
    ],
  },
  api: {
    baseURL: "",
    token: "",
  },
} as const;

export default defaultConfig;

export type DefaultConfig = typeof defaultConfig;
