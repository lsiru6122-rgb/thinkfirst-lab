import { useEffect, useRef } from 'react'
import type { Diagnostic, SyntaxIssue } from '../api'
import * as monaco from 'monaco-editor/editor/editor.api.js'
import EditorWorker from 'monaco-editor/editor/editor.worker.js?worker'
import 'monaco-editor/languages/definitions/python/register.js'
import 'monaco-editor/editor/contrib/toggleTabFocusMode/browser/toggleTabFocusMode.js'

globalThis.MonacoEnvironment = { getWorker: () => new EditorWorker() }

monaco.editor.defineTheme('thinkfirst-dark', {
  base: 'vs-dark',
  inherit: true,
  rules: [
    { token: 'keyword', foreground: 'BAA8FA' },
    { token: 'number', foreground: 'F9C88D' },
    { token: 'comment', foreground: '8CA4BD' },
    { token: 'string', foreground: '83DECA' },
  ],
  colors: {
    'editor.background': '#111e30',
    'editor.foreground': '#e4edf7',
    'editorLineNumber.foreground': '#8095ae',
    'editorLineNumber.activeForeground': '#e4edf7',
    'editor.lineHighlightBackground': '#1b2c42',
    'editor.selectionBackground': '#27566b',
    'editorCursor.foreground': '#62dfc2',
  },
})

export type EditorLocation = { line: number; column: number }

export default function PythonEditor({
  value, onChange, readonly, diagnostics, syntax, location, traceLine,
}: {
  value: string
  onChange: (value: string) => void
  readonly: boolean
  diagnostics: Diagnostic[]
  syntax: SyntaxIssue | null
  location?: EditorLocation
  traceLine?: number
}) {
  const mount = useRef<HTMLDivElement>(null)
  const editor = useRef<monaco.editor.IStandaloneCodeEditor>()
  const initialValue = useRef(value)

  useEffect(() => {
    const element = mount.current
    if (!element) return

    const instance = monaco.editor.create(element, {
      value: initialValue.current,
      language: 'python',
      theme: 'thinkfirst-dark',
      ariaLabel: 'Python 程式碼編輯器',
      ariaRequired: false,
      automaticLayout: true,
      tabIndex: 0,
      tabSize: 4,
      insertSpaces: true,
      tabFocusMode: true,
      minimap: { enabled: false },
      lineNumbersMinChars: 3,
      padding: { top: 13, bottom: 13 },
      scrollBeyondLastLine: false,
      overviewRulerLanes: 0,
      renderLineHighlight: 'line',
      fontFamily: 'ui-monospace, SFMono-Regular, Consolas, monospace',
      fontSize: 13,
      lineHeight: 21,
      wordWrap: 'on',
      unicodeHighlight: { ambiguousCharacters: false, invisibleCharacters: true },
    })
    editor.current = instance
    const model = instance.getModel()
    const subscription = instance.onDidChangeModelContent(() => onChange(instance.getValue()))

    return () => {
      subscription.dispose()
      instance.dispose()
      model?.dispose()
      editor.current = undefined
    }
  }, [onChange])

  useEffect(() => {
    const instance = editor.current
    if (instance && value !== instance.getValue()) instance.setValue(value)
  }, [value])

  useEffect(() => {
    editor.current?.updateOptions({ readOnly: readonly })
  }, [readonly])

  useEffect(() => {
    const model = editor.current?.getModel()
    if (!model) return
    const warnings = diagnostics.map(({ line, column, reason }) => ({
      startLineNumber: line,
      endLineNumber: line,
      startColumn: column,
      endColumn: model.getLineMaxColumn(line),
      severity: monaco.MarkerSeverity.Warning,
      message: reason,
    }))
    if (syntax?.line) {
      const line = Math.min(syntax.line, model.getLineCount())
      const column = Math.max(1, syntax.column ?? 1)
      warnings.push({
        startLineNumber: line,
        endLineNumber: line,
        startColumn: column,
        endColumn: Math.max(column + 1, model.getLineMaxColumn(line)),
        severity: monaco.MarkerSeverity.Error,
        message: syntax.message,
      })
    }
    monaco.editor.setModelMarkers(model, 'thinkfirst', warnings)
  }, [diagnostics, syntax])

  useEffect(() => {
    const instance = editor.current
    if (instance && location) {
      instance.revealLineInCenterIfOutsideViewport(location.line)
      instance.setPosition({ lineNumber: location.line, column: location.column })
      instance.focus()
    }
  }, [location])

  useEffect(() => {
    const instance = editor.current
    if (!instance || !traceLine) return
    const highlighted = instance.createDecorationsCollection([{
      range: new monaco.Range(traceLine, 1, traceLine, 1),
      options: { isWholeLine: true, className: 'trace-editor-line' },
    }])
    return () => highlighted.clear()
  }, [traceLine])

  return <div className="code-editor" ref={mount} />
}
