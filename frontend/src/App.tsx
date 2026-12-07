import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { Header } from './components/Header';
import { ChangeImpactPage } from './pages/ChangeImpactPage';
import { CodeAnalysisPage } from './pages/CodeAnalysisPage';
import { DependenciesPage } from './pages/DependenciesPage';
import { LandingPage } from './pages/LandingPage';
import { OverviewPage } from './pages/OverviewPage';

export function App() {
  return (
    <BrowserRouter>
      <div className="min-h-screen bg-slate-50 text-slate-900">
        <Header />
        <main>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/repo/:repositoryId" element={<OverviewPage />} />
            <Route path="/repo/:repositoryId/code" element={<CodeAnalysisPage />} />
            <Route path="/repo/:repositoryId/dependencies" element={<DependenciesPage />} />
            <Route path="/repo/:repositoryId/impact" element={<ChangeImpactPage />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}

export default App;
