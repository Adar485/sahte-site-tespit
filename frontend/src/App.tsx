import { lazy, Suspense } from 'react';
import { Route, Routes } from 'react-router-dom';
import { Layout } from './components/Layout';
import { AnalyzePage } from './pages/AnalyzePage';
import { HistoryPage } from './pages/HistoryPage';
import { NotFoundPage } from './pages/NotFoundPage';
import { ResultPage } from './pages/ResultPage';

const Showcase3DPage = lazy(() =>
  import('./pages/Showcase3DPage').then((mod) => ({ default: mod.Showcase3DPage })),
);

function ShowcaseFallback() {
  return (
    <div className="flex h-dvh w-full items-center justify-center bg-[#040812] text-sm font-semibold tracking-wider text-white/75 uppercase">
      3D Sahne Yükleniyor…
    </div>
  );
}

export default function App() {
  return (
    <Routes>
      <Route
        path="3d"
        element={
          <Suspense fallback={<ShowcaseFallback />}>
            <Showcase3DPage />
          </Suspense>
        }
      />
      <Route element={<Layout />}>
        <Route index element={<AnalyzePage />} />
        <Route path="analiz/:id" element={<ResultPage />} />
        <Route path="gecmis" element={<HistoryPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
