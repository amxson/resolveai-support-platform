import { spawnSync } from 'node:child_process'

const types = spawnSync(process.execPath, ['node_modules/typescript/bin/tsc', '-b'], { stdio: 'inherit' })
if (types.status !== 0) process.exit(types.status ?? 1)

const build = spawnSync(process.execPath, ['node_modules/vite/bin/vite.js', 'build'], {
  stdio: 'inherit',
  env: { ...process.env, VITE_APP_MODE: 'demo', VITE_HOSTED_DEMO: 'true', VITE_PRIVATE_API_BASE_URL: '/api' },
})
process.exit(build.status ?? 1)

