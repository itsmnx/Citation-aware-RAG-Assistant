import { Construction } from "lucide-react";
import PageHeader from "../components/PageHeader.jsx";

// Navigation target for a module that is not built yet. Shows no mock data.
export default function Placeholder({ title, phase }) {
  return (
    <>
      <PageHeader title={title} />
      <div className="card flex items-center gap-3 p-6">
        <Construction size={18} className="shrink-0 text-muted" />
        <p className="text-sm">Not implemented yet. This module is planned for <span className="font-medium">Phase {phase}</span>.</p>
      </div>
    </>
  );
}
