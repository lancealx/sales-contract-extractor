import { describe, it, expect } from 'vitest'
import { readFileSync, existsSync } from 'fs'
import { resolve } from 'path'

const PROJECT_ROOT = resolve(__dirname, '../../..')

describe('Project Structure', () => {
  describe('Backend', () => {
    const backendRoot = resolve(PROJECT_ROOT, 'backend')

    it('has pyproject.toml with FastAPI', () => {
      const pyprojectPath = resolve(backendRoot, 'pyproject.toml')
      expect(existsSync(pyprojectPath)).toBe(true)
      
      const content = readFileSync(pyprojectPath, 'utf-8')
      expect(content).toContain('fastapi')
    })

    it('has src directory', () => {
      const srcPath = resolve(backendRoot, 'src')
      expect(existsSync(srcPath)).toBe(true)
    })
  })

  describe('Frontend', () => {
    const frontendRoot = resolve(PROJECT_ROOT, 'frontend')

    it('has package.json with React and Vite', () => {
      const packagePath = resolve(frontendRoot, 'package.json')
      expect(existsSync(packagePath)).toBe(true)
      
      const packageJson = JSON.parse(readFileSync(packagePath, 'utf-8'))
      expect(packageJson.dependencies).toHaveProperty('react')
      expect(packageJson.devDependencies).toHaveProperty('vite')
      expect(packageJson.devDependencies).toHaveProperty('typescript')
    })

    it('has vite.config.ts', () => {
      const viteConfigPath = resolve(frontendRoot, 'vite.config.ts')
      expect(existsSync(viteConfigPath)).toBe(true)
    })

    it('has index.html', () => {
      const indexPath = resolve(frontendRoot, 'index.html')
      expect(existsSync(indexPath)).toBe(true)
    })

    it('has src directory with main.tsx', () => {
      const mainPath = resolve(frontendRoot, 'src', 'main.tsx')
      expect(existsSync(mainPath)).toBe(true)
    })
  })

  describe('Shared Types', () => {
    const typesRoot = resolve(PROJECT_ROOT, 'packages', 'types')

    it('has package directory', () => {
      expect(existsSync(typesRoot)).toBe(true)
    })

    it('has index.ts with Contract type', () => {
      const indexPath = resolve(typesRoot, 'src', 'index.ts')
      expect(existsSync(indexPath)).toBe(true)
      
      const content = readFileSync(indexPath, 'utf-8')
      expect(content).toContain('export interface Contract')
      expect(content).toContain('export interface Party')
      expect(content).toContain('export interface Property')
    })
  })

  describe('Root Files', () => {
    it('has README.md', () => {
      const readmePath = resolve(PROJECT_ROOT, 'README.md')
      expect(existsSync(readmePath)).toBe(true)
      
      const content = readFileSync(readmePath, 'utf-8')
      expect(content).toContain('# Sales Contract Extractor')
    })

    it('has .env.example', () => {
      const envPath = resolve(PROJECT_ROOT, '.env.example')
      expect(existsSync(envPath)).toBe(true)
    })

    it('has .gitignore', () => {
      const gitignorePath = resolve(PROJECT_ROOT, '.gitignore')
      expect(existsSync(gitignorePath)).toBe(true)
    })
  })
})
