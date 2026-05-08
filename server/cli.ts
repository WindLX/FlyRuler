#!/usr/bin/env -S node --import tsx

import type { Server as HttpServer } from 'node:http'
import path from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'
import { defineCommand, runMain } from 'citty'
import { createPlotApplication } from './app.ts'
import pkg from '../version.json' with { type: 'json' }

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
const rootDir = path.resolve(__dirname, '..')
const { version } = pkg

const main = defineCommand({
  meta: {
    name: 'fly-ruler-plot',
    version,
    description: 'Start the FlyRuler Plot data visualization server',
  },
  args: {
    'data-dir': {
      type: 'string',
      description: 'Path to the data directory containing result files',
    },
    host: {
      type: 'string',
      description: 'Host to bind the server to',
      default: '127.0.0.1',
    },
    port: {
      type: 'string',
      description: 'Port to listen on',
      default: '5173',
    },
    dev: {
      type: 'boolean',
      description: 'Run in development mode with HMR',
      default: false,
    },
  },
  async run({ args }) {
    const dataDir = resolveDataDir(args['data-dir'])
    const port = Number(args.port)

    if (!Number.isInteger(port) || port <= 0) {
      throw new Error('port must be a positive integer')
    }

    const { httpServer, close } = await createPlotApplication({
      dataDir,
      rootDir,
      host: args.host,
      port,
      dev: args.dev,
    })

    const server = await listen(httpServer, port, args.host, args.dev, dataDir)

    let shuttingDown = false

    const shutdown = async (signal: NodeJS.Signals) => {
      if (shuttingDown) return
      shuttingDown = true

      process.off('SIGINT', shutdown)
      process.off('SIGTERM', shutdown)

      console.log(`\nReceived ${signal}, shutting down...`)

      const forceExit = setTimeout(() => {
        console.log('Forced shutdown after timeout.')
        process.exit(1)
      }, 5000)
      forceExit.unref()

      try {
        await close()
        server.close(() => {
          clearTimeout(forceExit)
          process.exit(0)
        })
      } catch {
        clearTimeout(forceExit)
        process.exit(1)
      }
    }

    process.on('SIGINT', shutdown)
    process.on('SIGTERM', shutdown)
  },
})

async function listen(
  server: HttpServer,
  port: number,
  host: string,
  dev: boolean,
  dataDir: string,
) {
  return await new Promise<typeof server>((resolve, reject) => {
    const onError = (error: NodeJS.ErrnoException) => {
      server.off('listening', onListening)
      reject(
        new Error(`Failed to listen on http://${host}:${port}: ${error.code ?? error.message}`),
      )
    }

    const onListening = () => {
      server.off('error', onError)
      const mode = dev ? 'development' : 'production'
      console.log(`FlyRuler Plot ${mode} server listening on http://${host}:${port}`)
      console.log(`Mounted data directory: ${dataDir}`)
      resolve(server)
    }

    server.once('error', onError)
    server.once('listening', onListening)
    server.listen(port, host)
  })
}

function resolveDataDir(explicitDataDir?: string): string {
  const candidate = explicitDataDir || process.env.DATA_DIR || 'results'
  return path.resolve(process.cwd(), candidate)
}

runMain(main)
