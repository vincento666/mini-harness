---
Status: accepted
---

# Web 壳用 React，投影核心保持框架无关

Web 壳 S0 采用 **React 18 + Vite + TypeScript strict + Tailwind + Zustand**（PRD §8.1 默认栈）；同时把事件投影、传输与连接状态压进框架无关的 `shell/src/core/` 与 `shell/src/runtime/`，React 只做渲染与意图派发。硬约束写在 [shell/ARCHITECTURE.md](../../shell/ARCHITECTURE.md) 并由 `scripts/shell-gates.sh` 扫描：core 禁止框架/DOM/副作用，副作用只在 runtime，store 只是适配器。

**Considered Options**：① 把 reducer 与连接逻辑放进 React hooks（少两层目录，但投影不可单测、换 UI 要重写状态逻辑，否）；② core 与 store 都用 Zustand/React 类型（写起来顺手，但状态层与框架焊死，否）；③ UI 与核心彻底分离，store 只做适配（多一层目录与手动订阅，但投影可单测、换 UI 只重写组件与适配层，采用）。

**Consequences**：换 UI 栈时 `core/`、`runtime/`、fixtures、差分与验证契约原样保留，只重写 `components/`、`stores/` 与组件测试；代价是多一层订阅与适配代码，且必须靠门禁扫描守住边界——否则一次组件内 `fetch` 就会让「可替换」失效。
