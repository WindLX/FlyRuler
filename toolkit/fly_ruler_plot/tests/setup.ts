import { Storage } from 'happy-dom'

Object.defineProperty(window, 'localStorage', {
  configurable: true,
  value: new Storage(),
})
