/**
 * preload：把主进程给的一次性令牌写进 localStorage，赶在壳的模块脚本读它之前。
 * 壳只从 `minihns.web.token` 取 Bearer（shell/src/runtime/http.ts），所以这里写同一个键。
 */

const TOKEN_PREFIX = '--minihns-token='

const tokenArgument = process.argv.find((argument) => argument.startsWith(TOKEN_PREFIX))

if (tokenArgument !== undefined) {
  window.localStorage.setItem('minihns.web.token', tokenArgument.slice(TOKEN_PREFIX.length))
}
