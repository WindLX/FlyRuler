// 本文件职责：共享 UI 层没有自己的 node_modules，因此直接复用 Graph 的 ESLint 配置，
// 保证共享组件与两端遵守同一套规则。
export { default } from '../graph/eslint.config.js'
