import { describe, it, expect } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { decode } from '../src/api'
import { useView } from '../src/stores/view'

describe('binary and presentation', () => {
  it('decodes little endian pairs including gaps', () => {
    const buffer = new ArrayBuffer(32),
      data = new DataView(buffer)
    data.setFloat64(0, 3, true)
    data.setFloat64(8, 7, true)
    data.setFloat64(16, NaN, true)
    data.setFloat64(24, NaN, true)
    expect(decode(buffer)[0]).toEqual([3, 7])
    expect(decode(buffer)[1]![0]).toBeNaN()
    expect(() => decode(new ArrayBuffer(3))).toThrow()
  })
  it('moves existing curves without changing identity or styles', () => {
    setActivePinia(createPinia())
    const store = useView()
    store.data = {
      version: 1,
      encoding: 'float64-le-xy',
      curves: { a: { points: 2, xmin: 0, xmax: 1, positive_xmin: 1, positive_xmax: 1 } },
      presentation: {
        columns: 1,
        curves: {
          a: {
            label: 'A',
            color: '#123456',
            width: 2,
            line: 'solid',
            marker: false,
            step: null,
            visible: true,
            axis: 'left',
          },
        },
        panels: [
          {
            id: 'one',
            curves: ['a'],
            title: 'One',
            x_label: '',
            y_label: '',
            right_label: '',
            x_link: 'time',
            legend: true,
            height: 340,
            x_min: null,
            x_max: null,
            y_min: null,
            y_max: null,
            right_min: null,
            right_max: null,
            x_scale: 'linear',
            y_scale: 'linear',
          },
        ],
      },
    }
    store.split('a')
    expect(store.data.presentation.panels[0]!.curves).toEqual([])
    expect(store.data.presentation.panels[1]!.curves).toEqual(['a'])
    expect(store.data.presentation.curves.a!.color).toBe('#123456')
    store.zoom(store.data.presentation.panels[1]!, [0.2, 0.8])
    store.merge('panel-1', 'one')
    expect(store.ranges['panel-1']).toBeUndefined()
    expect(store.data.presentation.panels).toHaveLength(1)
    expect(store.data.presentation.panels[0]!.curves).toEqual(['a'])
    store.split('a')
    expect(store.data.presentation.panels[1]!.id).toBe('panel-1')
    expect(store.ranges['panel-1']).toBeUndefined()
  })
})
