/**
 * 工作区紧凑布局的组件测试：对比篮空/非空共用同一主体，提示区不脱离工作区。
 */
import { createPinia, setActivePinia } from 'pinia'
import { mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it } from 'vitest'

import BaseToastRegion from '@/components/base/BaseToastRegion.vue'
import CompareBasketPanel from '@/components/workspace/CompareBasketPanel.vue'
import { i18n } from '@/i18n'
import { useSeriesStore } from '@/stores/seriesStore'

describe('compact workspace layout', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('uses one compact body for both empty and populated baskets', async () => {
    const wrapper = mount(CompareBasketPanel, {
      global: { plugins: [i18n] },
    })

    expect(wrapper.get('[data-testid="basket-body"]').classes()).toContain('basket-body')
    expect(wrapper.get('[data-testid="basket-empty"]').classes()).toContain('basket-empty')

    useSeriesStore().addToBasket([{ sourceId: 'sample', batch: 0, column: 'y:value' }])
    await wrapper.vm.$nextTick()

    expect(wrapper.find('[data-testid="basket-empty"]').exists()).toBe(false)
    expect(wrapper.find('.basket-row').exists()).toBe(true)
  })

  it('renders notifications in a lower workspace overlay without teleporting', () => {
    const wrapper = mount(BaseToastRegion, {
      props: {
        toasts: [{ id: 'notice', title: 'Saved', tone: 'success' }],
      },
      global: { plugins: [i18n] },
    })

    const region = wrapper.get('[data-testid="toast-region"]')
    expect(region.classes()).toContain('absolute')
    expect(region.classes()).toContain('bottom-2')
    expect(document.body.textContent).not.toContain('Saved')
  })
})
