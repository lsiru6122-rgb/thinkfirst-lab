import { useEffect, useState } from 'react'

export type Problem = {
  id: string
  title: string
  category: string
  description: string
  difficulty: '入門' | '基礎' | '進階'
}

type Remote<T> = { status: 'loading' } | { status: 'error' } | { status: 'ready'; data: T }

export function useEndpoint<T>(path: string) {
  const [result, setResult] = useState<Remote<T>>({ status: 'loading' })

  useEffect(() => {
    const controller = new AbortController()
    async function load() {
      try {
        const response = await fetch(path, { signal: controller.signal })
        if (!response.ok) throw new Error(`HTTP ${response.status}`)
        const data = (await response.json()) as T
        if (!controller.signal.aborted) setResult({ status: 'ready', data })
      } catch {
        if (!controller.signal.aborted) setResult({ status: 'error' })
      }
    }
    void load()
    return () => controller.abort()
  }, [path])

  return result
}

export function useProblems() {
  return useEndpoint<Problem[]>('/api/problems')
}
