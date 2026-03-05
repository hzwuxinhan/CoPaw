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
    attachments: true,
    maxLength: 10000,
    disclaimer: "Works for you, grows with you",
  },
  welcome: {
    greeting: "你好，我是你的本地工作伴侣",
    description:
      "我可以帮你处理本地文件、分析数据、推进日常任务。点击下方「Work in folder」选择一个文件夹，我就能直接在里面帮你工作。",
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
