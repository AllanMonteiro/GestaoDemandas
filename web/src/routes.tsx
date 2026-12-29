import { lazy, Suspense } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';

import { Forbidden, NotFound } from './pages/ErrorPages';

const Configuracoes = lazy(() => import('./pages/Configuracoes'));
const Home = lazy(() => import('./pages/Home'));
const DemandasList = lazy(() => import('./pages/DemandasList'));
const DemandaForm = lazy(() => import('./pages/DemandaForm'));
const DemandaDetail = lazy(() => import('./pages/DemandaDetail'));
const DemandasDashboard = lazy(() => import('./pages/DemandasDashboard'));
const DemandasKanban = lazy(() => import('./pages/DemandasKanban'));
const DemandasCalendario = lazy(() => import('./pages/DemandasCalendario'));
const Direcionadores = lazy(() => import('./pages/Direcionadores'));
const Login = lazy(() => import('./pages/Login'));
const Organograma = lazy(() => import('./pages/Organograma'));
const Projetos = lazy(() => import('./pages/Projetos'));

type Props = {
  isAuthenticated: boolean;
  onLogin: () => Promise<void>;
  refreshConfiguracaoNoHeader: () => Promise<void>;
};

type ProtectedProps = {
  isAuthenticated: boolean;
  children: JSX.Element;
};

function ProtectedRoute({ isAuthenticated, children }: ProtectedProps) {
  if (!isAuthenticated) return <Navigate to="/login" replace />;
  return children;
}

export default function AppRoutes({ isAuthenticated, onLogin, refreshConfiguracaoNoHeader }: Props) {
  return (
    <Suspense fallback={<div className="card loading-card">Carregando...</div>}>
      <Routes>
        <Route
          path="/login"
          element={isAuthenticated ? <Navigate to="/" replace /> : <Login onLogin={onLogin} />}
        />

        <Route
          path="/"
          element={
            <ProtectedRoute isAuthenticated={isAuthenticated}>
              <Home />
            </ProtectedRoute>
          }
        />

        {/* Demandas Module */}
        <Route
          path="/demandas"
          element={
            <ProtectedRoute isAuthenticated={isAuthenticated}>
              <DemandasList />
            </ProtectedRoute>
          }
        />
        <Route
          path="/demandas/nova"
          element={
            <ProtectedRoute isAuthenticated={isAuthenticated}>
              <DemandaForm />
            </ProtectedRoute>
          }
        />
        <Route
          path="/demandas/:id"
          element={
            <ProtectedRoute isAuthenticated={isAuthenticated}>
              <DemandaDetail />
            </ProtectedRoute>
          }
        />
        <Route
          path="/demandas/:id/editar"
          element={
            <ProtectedRoute isAuthenticated={isAuthenticated}>
              <DemandaForm />
            </ProtectedRoute>
          }
        />
        <Route
          path="/demandas-dashboard"
          element={
            <ProtectedRoute isAuthenticated={isAuthenticated}>
              <DemandasDashboard />
            </ProtectedRoute>
          }
        />

        <Route
          path="/projetos"
          element={
            <ProtectedRoute isAuthenticated={isAuthenticated}>
              <Projetos />
            </ProtectedRoute>
          }
        />
        <Route
          path="/organograma"
          element={
            <ProtectedRoute isAuthenticated={isAuthenticated}>
              <Organograma />
            </ProtectedRoute>
          }
        />
        <Route
          path="/direcionadores"
          element={
            <ProtectedRoute isAuthenticated={isAuthenticated}>
              <Direcionadores />
            </ProtectedRoute>
          }
        />

        <Route
          path="/configuracoes"
          element={
            <ProtectedRoute isAuthenticated={isAuthenticated}>
              <Configuracoes refreshConfiguracaoNoHeader={refreshConfiguracaoNoHeader} />
            </ProtectedRoute>
          }
        />

        <Route
          path="/demandas-kanban"
          element={
            <ProtectedRoute isAuthenticated={isAuthenticated}>
              <DemandasKanban />
            </ProtectedRoute>
          }
        />
        <Route
          path="/demandas-calendario"
          element={
            <ProtectedRoute isAuthenticated={isAuthenticated}>
              <DemandasCalendario />
            </ProtectedRoute>
          }
        />
        <Route path="/403" element={<Forbidden />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Suspense>
  );
}
