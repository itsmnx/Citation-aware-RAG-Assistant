import { Link } from "react-router-dom";

export default function NotFound() {
  return (
    <div className="grid min-h-screen place-items-center px-6 text-center">
      <div>
        <p className="font-mono text-sm text-muted">404</p>
        <h1 className="mt-2 text-xl font-semibold">Page not found</h1>
        <Link to="/dashboard" className="btn mt-6">Go to dashboard</Link>
      </div>
    </div>
  );
}
