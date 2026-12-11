import { useState } from "react";
import { Link, Outlet } from "react-router-dom";
import { Menu, X } from "lucide-react";
import Sidebar from "../components/Sidebar.jsx";
import ThemeToggle from "../components/ThemeToggle.jsx";
import HealthIndicator from "../components/HealthIndicator.jsx";
import { HealthProvider, useHealth } from "../context/HealthContext.jsx";

export default function AppLayout() {
  return (
    <HealthProvider>
      <Shell />
    </HealthProvider>
  );
}

function Shell() {
  const [open, setOpen] = useState(false);
  const health = useHealth();
  return (
    <div className="min-h-screen md:grid md:grid-cols-[15rem_1fr]">
      <aside
        className={`fixed inset-y-0 left-0 z-30 w-60 border-r border-line bg-panel transition-transform md:static md:translate-x-0 ${
          open ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-14 items-center justify-between border-b border-line px-4">
          <Link to="/" className="text-sm font-semibold tracking-tight">Research Assistant</Link>
          <button className="md:hidden" onClick={() => setOpen(false)} aria-label="Close menu"><X size={18} /></button>
        </div>
        <Sidebar onNavigate={() => setOpen(false)} />
      </aside>
      {open && <div className="fixed inset-0 z-20 bg-black/50 md:hidden" onClick={() => setOpen(false)} />}

      <div className="min-w-0">
        <header className="flex h-14 items-center justify-between border-b border-line px-4 md:px-8">
          <button className="btn md:hidden" onClick={() => setOpen(true)} aria-label="Open menu"><Menu size={16} /></button>
          <span className="hidden text-xs text-muted md:block">Research Assistant · paper discovery, retrieval and cited answers</span>
          <div className="flex items-center gap-4">
            <HealthIndicator {...health} />
            <ThemeToggle />
          </div>
        </header>
        <main className="mx-auto max-w-5xl px-4 py-8 md:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
