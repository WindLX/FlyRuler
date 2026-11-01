import { assert, test } from 'vitest'
import { leafName, relativePortRef, syntheticLeafName } from '../../src/utils/path.ts'

test('path helpers derive concise graph labels', () => {
  assert.deepEqual(
    leafName('Root.inner_loop.controller.longitudinal_attitude'),
    'longitudinal_attitude',
  )
  assert.deepEqual(
    syntheticLeafName('Root.inner_loop._expr_effect_energy_height_63'),
    'energy_height_63',
  )
  assert.deepEqual(syntheticLeafName('Root.inner_loop._expr_connect_12'), 'connect_12')
})

test('relativePortRef keeps connection endpoints unambiguous', () => {
  const systemPath = 'Root.inner_loop.inner_loop'
  assert.deepEqual(
    relativePortRef('Root.inner_loop.inner_loop::command', systemPath),
    'system::command',
  )
  assert.deepEqual(
    relativePortRef('Root.inner_loop.inner_loop.plant.actuator::position', systemPath),
    'plant.actuator::position',
  )
  assert.deepEqual(relativePortRef('External.sensor::value', systemPath), 'External.sensor::value')
})
