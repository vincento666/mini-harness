// electron-builder 配置：目前只钉三端图标与产物目录，打包入口（Electron 主进程）尚未接入。
//
// 图标母版与产物都在 build/：
//   icon.svg       母版（1024 画布、Apple 网格、824 内容区）
//   icon.icns      macOS（16–1024）
//   icon.ico       Windows（16/32/48/64/128/256）
//   icon.png       Linux（1024）
// 重新生成：python3 build/build-icons.py

module.exports = {
  appId: "dev.minihns.app",
  productName: "mini-harness",
  directories: {
    buildResources: "build",
    output: "dist",
  },
  mac: {
    icon: "icon.icns",
    category: "public.app-category.developer-tools",
    target: ["dmg", "zip"],
  },
  win: {
    icon: "icon.ico",
    target: ["nsis"],
  },
  linux: {
    icon: "icon.png",
    category: "Development",
    target: ["AppImage", "deb"],
  },
};
