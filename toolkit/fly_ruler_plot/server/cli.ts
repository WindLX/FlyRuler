#!/usr/bin/env -S node --import tsx

import type { Server as HttpServer } from 'node:http'
import path from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'
import { parseArgs } from 'node:util'
import { createPlotApplication } from './app.ts'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
const rootDir = path.resolve(__dirname, '..')

async function main(): Promise<void> {
  const [command, ...restArgs] = process.argv.slice(2)

  if (!command || command === 'serve') {
    await serve(restArgs)
    return
  }

  if (command === '--help' || command === '-h' || command === 'help') {
    printHelp()
    return
  }

  throw new Error(`Unknown command: ${command}`)
}

async function serve(args: string[]): Promise<void> {
  const normalizedArgs = stripPassthroughMarker(args)

  const { values } = parseArgs({
    args: normalizedArgs,
    options: {
      'data-dir': { type: 'string' },
      host: { type: 'string', default: '127.0.0.1' },
      port: { type: 'string', default: '5173' },
      dev: { type: 'boolean', default: false },
    },
    allowPositionals: true,
  })

  const dataDir = resolveDataDir(values['data-dir'])
  const port = Number(values.port)

  if (!Number.isInteger(port) || port <= 0) {
    throw new Error('port must be a positive integer')
  }

  const { httpServer, close } = await createPlotApplication({
    dataDir,
    rootDir,
    host: values.host,
    port,
    dev: values.dev,
  })

  const server = await listen(httpServer, port, values.host, values.dev, dataDir)

  const shutdown = (signal: NodeJS.Signals) => {
    console.log(`\nReceived ${signal}, shutting down...`)
    server.close(async () => {
      await close()
      process.exit(0)
    })
  }

  process.on('SIGINT', shutdown)
  process.on('SIGTERM', shutdown)
}

function stripPassthroughMarker(args: string[]): string[] {
  return args.filter((arg) => arg !== '--')
}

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

function printHelp(): void {
  console.log(`Usage:
  node --import tsx server/cli.ts serve --data-dir <path> [--host 127.0.0.1] [--port 5173] [--dev]

Examples:
  pnpm dev -- --data-dir ./plot_demo_data
  pnpm build && pnpm start -- --data-dir ./plot_demo_data`)
}

main().catch((error: unknown) => {
  console.error(error instanceof Error ? error.message : error)
  process.exit(1)
})
