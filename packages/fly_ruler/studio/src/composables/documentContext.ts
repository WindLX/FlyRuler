import { hasInjectionContext, inject, type InjectionKey } from 'vue'

export const documentContextKey: InjectionKey<string> = Symbol('studio-document-context')
export function currentDocumentStoreId(): string {
  return hasInjectionContext() ? inject(documentContextKey, 'studio:default') : 'studio:default'
}
