import { NavLink, Outlet } from "react-router-dom";
import { BarChart3, BookOpenCheck, FileSearch, GitFork, LayoutDashboard, LogOut } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { cn } from "../lib/utils";
import { Badge } from "./ui/Badge";
import { Button } from "./ui/Button";

const navItems = [
  { to: "/", label: "Ask", icon: BookOpenCheck },
  { to: "/dashboard", label: "Dashboard", icon: BarChart3 },
  { to: "/search", label: "Search", icon: FileSearch },
  { to: "/graph", label: "Graph", icon: GitFork },
  { to: "/admin/notes", label: "Admin Notes", icon: LayoutDashboard, roles: ["reviewer", "admin"] },
];

export function Layout() {
  const { logout, user } = useAuth();
  const visibleNavItems = navItems.filter((item) => !item.roles || (user && item.roles.includes(user.role)));

  return (
    <div className="min-h-screen bg-background text-foreground">
      <aside className="fixed inset-y-0 left-0 hidden w-64 border-r border-border bg-white lg:block">
        <div className="flex h-16 items-center border-b border-border px-5">
          <div>
            <div className="text-sm font-semibold uppercase tracking-wide text-primary">Thai FDA</div>
            <h1 className="text-base font-semibold">Knowledge Graph</h1>
          </div>
        </div>
        <nav className="space-y-1 p-3">
          {visibleNavItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/"}
              className={({ isActive }) =>
                cn(
                  "flex h-10 items-center gap-3 rounded-md px-3 text-sm font-medium text-muted-foreground transition hover:bg-muted hover:text-foreground",
                  isActive && "bg-teal-50 text-primary",
                )
              }
            >
              <item.icon className="h-4 w-4" aria-hidden="true" />
              {item.label}
            </NavLink>
          ))}
        </nav>
      </aside>

      <div className="lg:pl-64">
        <header className="sticky top-0 z-20 border-b border-border bg-white/95 backdrop-blur">
          <div className="flex min-h-16 flex-col gap-3 px-4 py-3 md:px-6 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <div className="text-xs font-semibold uppercase tracking-wide text-primary lg:hidden">Thai FDA</div>
              <h2 className="text-lg font-semibold">Thai FDA Knowledge Graph</h2>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {user ? (
                <>
                  <Badge tone={user.role === "admin" ? "green" : user.role === "reviewer" ? "yellow" : "blue"}>
                    {user.role}
                  </Badge>
                  <span className="hidden max-w-64 truncate text-sm text-muted-foreground md:inline">{user.email}</span>
                  <Button type="button" variant="ghost" className="h-9 px-3" onClick={logout} title="Logout">
                    <LogOut className="h-4 w-4" aria-hidden="true" />
                  </Button>
                </>
              ) : null}
            </div>
            <nav className="flex flex-wrap gap-1 lg:hidden">
              {visibleNavItems.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === "/"}
                  className={({ isActive }) =>
                    cn(
                      "flex h-10 items-center justify-center rounded-md text-muted-foreground transition hover:bg-muted hover:text-foreground",
                      isActive && "bg-teal-50 text-primary",
                    )
                  }
                  title={item.label}
                >
                  <item.icon className="h-4 w-4" aria-hidden="true" />
                </NavLink>
              ))}
            </nav>
          </div>
        </header>
        <main className="mx-auto w-full max-w-7xl px-4 py-5 md:px-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
