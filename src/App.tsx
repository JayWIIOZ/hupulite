import { useEffect } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { BoxscorePage } from "./pages/BoxscorePage";
import { NewsDetailPage } from "./pages/NewsDetail";
import { NewsListPage } from "./pages/NewsList";
import { ScoresPage } from "./pages/Scores";
import { setupTauriShell } from "./tauriShell";
import "./App.css";

function App() {
  useEffect(() => {
    void setupTauriShell();
  }, []);

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Layout />}>
          <Route index element={<NewsListPage />} />
          <Route path="news/:tid" element={<NewsDetailPage />} />
          <Route path="scores" element={<ScoresPage />} />
          <Route path="scores/box/:gameId" element={<BoxscorePage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App;
