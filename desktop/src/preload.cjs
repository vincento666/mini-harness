/**
 * preload：把主进程给的一次性令牌写进 localStorage，赶在壳的模块脚本读它之前。
 * 壳只从 `minihns.web.token` 取 Bearer（shell/src/runtime/http.ts），所以这里写同一个键。
 *
 * 同时暴露最小的更新桥：渲染进程只拿到状态与四个动作，拿不到 ipcRenderer / Node。
 */

const TOKEN_PREFIX = '--minihns-token='

const tokenArgument = process.argv.find((argument) => argument.startsWith(TOKEN_PREFIX))

if (tokenArgument !== undefined) {
  window.localStorage.setItem('minihns.web.token', tokenArgument.slice(TOKEN_PREFIX.length))
}

const { contextBridge, ipcRenderer } = require('electron')

contextBridge.exposeInMainWorld('minihnsUpdater', {
  state: () => ipcRenderer.invoke('updater:state'),
  check: () => ipcRenderer.invoke('updater:check'),
  download: () => ipcRenderer.invoke('updater:download'),
  install: () => ipcRenderer.invoke('updater:install'),
  subscribe: (listener) => {
    const handler = (_event, state) => listener(state)
    ipcRenderer.on('updater:state', handler)
    return () => ipcRenderer.removeListener('updater:state', handler)
  },
})

/** 原生目录选择器：壳里「新建分组」用它挑项目目录，浏览器打开时没有这个桥。 */
contextBridge.exposeInMainWorld('minihnsDesktop', {
  pickDirectory: () => ipcRenderer.invoke('dialog:pick-directory'),
})
