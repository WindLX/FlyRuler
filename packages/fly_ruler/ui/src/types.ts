// 模块职责：共享 UI 层的公共类型。放在独立 `.ts` 里而不是组件的 `<script setup>` 中，
// 因为 `<script setup>` 不能向外导出类型。

/** 浮层提示的文案集合，由消费方按当前语言提供。 */
export interface ToastLabels {
  /** 信息语气标签。 */
  info: string
  /** 成功语气标签。 */
  success: string
  /** 警告语气标签。 */
  warning: string
  /** 危险语气标签。 */
  danger: string
  /** 关闭按钮的无障碍标签。 */
  close: string
}

/** 元信息卡片的同行小标签。 */
export interface MetaChip {
  /** 标签文本。 */
  text: string
  /** 是否用等宽字体展示，例如类型与量纲。 */
  mono?: boolean
  /** 语气，`warning` 用于形如下标流形这类需要强调的标签。 */
  tone?: 'default' | 'warning'
}

/** 顶栏按钮与语言标签的文案集合，由消费方按当前语言提供。 */
export interface AppTopBarLabels {
  /** 刷新按钮文案。 */
  reload: string
  /** 左栏开关文案。 */
  overview: string
  /** 右栏开关文案。 */
  inspector: string
  /** 深色主题按钮文案。 */
  dark: string
  /** 浅色主题按钮文案。 */
  light: string
  /** 语言选择标签文案。 */
  language: string
}

/** 顶栏语言下拉的一个选项。 */
export interface AppTopBarLocale {
  /** 语言代码，例如 `zh-CN`。 */
  value: string
  /** 语言名称。 */
  label: string
}
