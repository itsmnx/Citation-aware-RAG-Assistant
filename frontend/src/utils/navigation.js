import { Bookmark, BookOpen, FileText, LayoutDashboard, Lightbulb, MessageSquare, Search, Settings } from "lucide-react";

export const NAV_ITEMS = [
  { path: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { path: "/search", label: "Academic Search", icon: Search },
  { path: "/reading-list", label: "Reading List", icon: Bookmark },
  { path: "/assistant", label: "Research Assistant", icon: MessageSquare },
  { path: "/library", label: "PDF Library", icon: FileText },
  { path: "/analysis", label: "Paper Analysis", icon: BookOpen },
  { path: "/insights", label: "Research Insights", icon: Lightbulb },
  { path: "/settings", label: "Settings", icon: Settings },
];

// Routes whose modules belong to later phases.
export const PLACEHOLDER_PAGES = [
  { path: "/analysis", title: "Paper Analysis", phase: "7" },
  { path: "/insights", title: "Research Insights", phase: "7" },
];
