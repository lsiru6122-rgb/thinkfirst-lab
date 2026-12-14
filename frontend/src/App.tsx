import { Route, Routes } from 'react-router-dom'
import { Shell } from './components/Shell'
import { HistoryPage } from './pages/Records'
import { TeacherPage } from './pages/Teacher'
import { HomePage } from './pages/Home'
import { PracticePage } from './pages/Practice'
import { NotFoundPage, ProblemsPage } from './pages/Problems'

export function App() {
  return (
    <Routes>
      <Route element={<Shell />}>
        <Route index element={<HomePage />} />
        <Route path="problems" element={<ProblemsPage />} />
        <Route path="practice/:id" element={<PracticePage />} />
        <Route path="history" element={<HistoryPage />} />
        <Route path="teacher" element={<TeacherPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}
