import { cp, mkdir, readdir, realpath } from 'node:fs/promises'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const repo = resolve(dirname(fileURLToPath(import.meta.url)), '..')
if (!process.argv[2]) throw new Error('Pass an empty staging directory.')
const stage = resolve(process.argv[2])
await mkdir(stage, { recursive: true })
if ((await readdir(stage)).length) throw new Error('The staging directory must be empty.')

const web = [
  'src', 'public', 'package.json', 'package-lock.json', 'index.html', 'workspace.html',
  'vercel.json', 'vite.config.ts', 'tsconfig.json', 'tsconfig.app.json', 'tsconfig.node.json',
  'scripts/build-hosted.mjs',
]
const sourceRoot = await realpath(repo)
for (const source of web) {
  await cp(join(sourceRoot, 'frontend', source), join(stage, source), { recursive: true })
}
await cp(join(sourceRoot, 'backend/app'), join(stage, 'app'), {
  recursive: true,
  filter: (source) => !source.endsWith('__pycache__') && !source.endsWith('.pyc'),
})
await cp(join(sourceRoot, 'backend/api/demo.py'), join(stage, 'api/demo.py'))
await cp(join(sourceRoot, 'backend/requirements-demo-hosted.txt'), join(stage, 'requirements.txt'))
