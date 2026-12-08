import { ArrowRight, Brackets, CodeXml, Layers3, RotateCcw, Search } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { Problem } from '../api'

const icons = new Map([
  ['array-boundary', Brackets],
  ['binary-search', Search],
  ['nested-loops', Layers3],
  ['recursion', RotateCcw],
])

export function ProblemGrid({ problems, completed = [] }: { problems: Problem[]; completed?: string[] }) {
  return (
    <ul className="problem-grid">
      {problems.map((problem) => {
        const Icon = icons.get(problem.category) ?? CodeXml
        return (
          <li key={problem.id}>
            <Link className="problem-card" to={`/practice/${problem.id}`}>
              <span className="card-top">
                <span className="problem-icon" data-category={problem.category}>
                  <Icon size={21} aria-hidden="true" />
                </span>
                <span className="difficulty">{problem.difficulty}{completed.includes(problem.id) && ' · 已完成'}</span>
              </span>
              <h3>{problem.title}</h3>
              <p>{problem.description}</p>
              <span className="card-link">開啟練習室 <ArrowRight size={15} aria-hidden="true" /></span>
            </Link>
          </li>
        )
      })}
    </ul>
  )
}
