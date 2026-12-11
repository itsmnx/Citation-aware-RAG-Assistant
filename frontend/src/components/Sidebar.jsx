import { NavLink } from "react-router-dom";
import { NAV_ITEMS } from "../utils/navigation.js";

export default function Sidebar({ onNavigate }) {
  return (
    <nav className="flex flex-col gap-1 p-3" aria-label="Main">
      {NAV_ITEMS.map(({ path, label, icon: Icon }) => (
        <NavLink
          key={path}
          to={path}
          onClick={onNavigate}
          className={({ isActive }) =>
            `flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors ${
              isActive ? "bg-line/70 text-ink font-medium" : "text-muted hover:bg-line/40 hover:text-ink"
            }`
          }
        >
          <Icon size={16} />
          {label}
        </NavLink>
      ))}
    </nav>
  );
}
