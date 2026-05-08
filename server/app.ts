import { createServer as createHttpServer } from 'node:http'
import { readFile } from 'node:fs/promises'
import path from 'node:path'
import express, { type NextFunction, type Request, type Response } from 'express'
import { createServer as createViteServer, type ViteDevServer } from 'vite'
import { createDataAccess } from './data.ts'
import { createWorkspaceStore } from './workspace.ts'

type PlotApplicationOptions = {
  dataDir: string
  rootDir: string
  host: string
  port: number
  dev?: boolean
}

export async function createPlotApplication({
  dataDir,
  rootDir,
  host,
  port,
  dev = false,
}: PlotApplicationOptions) {
  const app = express()
  const httpServer = createHttpServer(app)
  const dataAccess = await createDataAccess(dataDir)
  const workspaceStore = createWorkspaceStore(rootDir, dataDir)
  let vite: ViteDevServer | undefined

  app.use(express.json())

  app.get('/api/health', (_request: Request, response: Response) => {
    response.json({
      status: 'ok',
      data_dir: dataAccess.dataDir,
    })
  })

  app.get('/api/catalog', async (_request: Request, response: Response, next: NextFunction) => {
    try {
      response.json(await dataAccess.listFiles())
    } catch (error) {
      next(error)
    }
  })

  app.get(
    '/api/catalog/:sourceId',
    async (request: Request, response: Response, next: NextFunction) => {
      try {
        const sourceId = Array.isArray(request.params.sourceId)
          ? request.params.sourceId[0]
          : request.params.sourceId

        if (!sourceId) {
          throw new Error('Source id is required')
        }

        response.json(await dataAccess.getStructure(sourceId))
      } catch (error) {
        next(error)
      }
    },
  )

  app.post(
    '/api/series/query',
    async (request: Request, response: Response, next: NextFunction) => {
      try {
        response.json(await dataAccess.querySeries(request.body))
      } catch (error) {
        next(error)
      }
    },
  )

  app.get('/api/workspace', async (_request: Request, response: Response, next: NextFunction) => {
    try {
      response.json(await workspaceStore.load())
    } catch (error) {
      next(error)
    }
  })

  app.put('/api/workspace', async (request: Request, response: Response, next: NextFunction) => {
    try {
      await workspaceStore.save(request.body)
      response.json({ status: 'ok' as const })
    } catch (error) {
      next(error)
    }
  })

  app.get('/api/files', async (_request: Request, response: Response, next: NextFunction) => {
    try {
      response.json(await dataAccess.listFiles())
    } catch (error) {
      next(error)
    }
  })

  app.get(
    '/api/structure/:filename',
    async (request: Request, response: Response, next: NextFunction) => {
      try {
        const filename = Array.isArray(request.params.filename)
          ? request.params.filename[0]
          : request.params.filename

        if (!filename) {
          throw new Error('Filename is required')
        }

        response.json(await dataAccess.getStructure(filename))
      } catch (error) {
        next(error)
      }
    },
  )

  app.post('/api/data', async (request: Request, response: Response, next: NextFunction) => {
    try {
      response.json(await dataAccess.queryData(request.body))
    } catch (error) {
      next(error)
    }
  })

  if (dev) {
    vite = await createViteServer({
      root: rootDir,
      server: {
        middlewareMode: true,
        hmr: {
          server: httpServer,
          host,
          clientPort: port,
          port,
        },
      },
      appType: 'spa',
    })
    app.use(vite.middlewares)
  } else {
    const distDir = path.join(rootDir, 'dist')
    app.use(express.static(distDir))
    app.get(/^(?!\/api).*/, async (_request: Request, response: Response, next: NextFunction) => {
      try {
        response
          .status(200)
          .type('html')
          .send(await readFile(path.join(distDir, 'index.html'), 'utf8'))
      } catch (error) {
        next(error)
      }
    })
  }

  app.use(
    (
      error: Error & { statusCode?: number },
      _request: Request,
      response: Response,
      _next: NextFunction,
    ) => {
      response.status(error.statusCode ?? 500).json({
        detail: error.message || 'Internal server error',
      })
    },
  )

  return {
    httpServer,
    dataDir: dataAccess.dataDir,
    async close() {
      if (vite) {
        await vite.close()
      }
      await dataAccess.close()
    },
  }
}
