#!/usr/bin/env -S deno run --allow-read --allow-net --allow-write --allow-ffi

import { parseArgs } from '@std/cli/parse-args'
import { bold, cyan, gray, green, red, yellow } from '@std/fmt/colors'
import { resolve } from '@std/path'
import { createPlotApplication } from './app.ts'
import pkg from '../version.json' with { type: 'json' }

const { version } = pkg

const args = parseArgs(Deno.args, {
  string: ['data-dir', 'host', 'port'],
  boolean: ['dev', 'help', 'version'],
  alias: { h: 'help', v: 'version' },
  default: {
    host: '127.0.0.1',
    port: '8000',
    dev: false,
  },
})

if (args.version) {
  console.log(bold(`fly-ruler-plot v${version}`))
  Deno.exit(0)
}

if (args.help) {
  console.log(`
${bold(cyan('fly-ruler-plot'))} ${gray(`v${version}`)}

${bold('Usage:')} fly-ruler-plot ${gray('[options]')}

${bold(cyan('Options:'))}
  ${yellow('--data-dir')} <path>  Path to the data directory containing result files
  ${yellow('--host')}     <host>  Host to bind the server to ${gray('(default: 127.0.0.1)')}
  ${yellow('--port')}     <port>  Port to listen on ${gray('(default: 8000)')}
  ${yellow('--dev')}              Run in development mode
  ${yellow('--version')}, ${yellow('-v')}      Show version
  ${yellow('--help')}, ${yellow('-h')}         Show this help message
`)
  Deno.exit(0)
}

const dataDir = resolveDataDir(args['data-dir'])
const port = Number(args.port)

if (!Number.isInteger(port) || port <= 0) {
  console.error(`${red('✗ Error:')} port must be a positive integer`)
  Deno.exit(1)
}

const rootDir = resolve(import.meta.dirname!, '..')

const { app, close } = await createPlotApplication({
  dataDir,
  rootDir,
  host: args.host,
  port,
  dev: args.dev,
})

const controller = new AbortController()

const server = Deno.serve(
  {
    hostname: args.host,
    port,
    signal: controller.signal,
    onListen({ hostname, port }) {
      const mode = args.dev ? 'development' : 'production'
      console.log(`\n${green('✓')} FlyRuler Plot ${cyan(mode)} server running`)
      console.log(`  ${gray('URL:')}    http://${hostname}:${port}`)
      console.log(`  ${gray('Data:')}    ${dataDir}\n`)
    },
  },
  app.fetch,
)

let shuttingDown = false

const shutdown = async (signal: string) => {
  if (shuttingDown) return
  shuttingDown = true

  console.log(`\n${yellow('⚠')} Received ${signal}, shutting down...`)

  const forceExit = setTimeout(() => {
    console.log(`${red('✗')} Forced shutdown after timeout.`)
    Deno.exit(1)
  }, 5000)

  try {
    controller.abort()
    await server.finished
    await close()
    clearTimeout(forceExit)
    console.log(`${green('✓')} Shutdown complete.`)
    Deno.exit(0)
  } catch {
    clearTimeout(forceExit)
    Deno.exit(1)
  }
}

Deno.addSignalListener('SIGINT', () => shutdown('SIGINT'))
Deno.addSignalListener('SIGTERM', () => shutdown('SIGTERM'))

function resolveDataDir(explicitDataDir?: string): string {
  const candidate = explicitDataDir || Deno.env.get('DATA_DIR') || 'results'
  return resolve(Deno.cwd(), candidate)
}
