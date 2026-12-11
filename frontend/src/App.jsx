import { Route, Routes } from "react-router-dom";
import AppLayout from "./layouts/AppLayout.jsx";
import Landing from "./pages/Landing.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Search from "./pages/Search.jsx";
import ReadingList from "./pages/ReadingList.jsx";
import ResearchAssistant from "./pages/ResearchAssistant.jsx";
import PdfLibrary from "./pages/PdfLibrary.jsx";
import Settings from "./pages/Settings.jsx";
import Placeholder from "./pages/Placeholder.jsx";
import NotFound from "./pages/NotFound.jsx";
import { PLACEHOLDER_PAGES } from "./utils/navigation.js";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route element={<AppLayout />}>
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/search" element={<Search />} />
        <Route path="/reading-list" element={<ReadingList />} />
        <Route path="/assistant" element={<ResearchAssistant />} />
        <Route path="/library" element={<PdfLibrary />} />
        {PLACEHOLDER_PAGES.map((page) => (
          <Route key={page.path} path={page.path} element={<Placeholder {...page} />} />
        ))}
        <Route path="/settings" element={<Settings />} />
      </Route>
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}
