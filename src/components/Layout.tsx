import { NavLink, Outlet } from "react-router-dom";

export function Layout() {
  return (
    <div className="app-shell">
      <nav className="nav">
        <span className="brand">HupuLite</span>
        <NavLink to="/" end className="nav-link">
          资讯
        </NavLink>
        <NavLink to="/scores" className="nav-link">
          比分
        </NavLink>
      </nav>
      <main className="main">
        <Outlet />
      </main>
    </div>
  );
}
