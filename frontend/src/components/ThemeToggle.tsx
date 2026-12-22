import { Moon, Sun } from "lucide-react";
import { useTheme } from "../lib/useTheme";

export default function ThemeToggle() {
  const { theme, toggleTheme } = useTheme();
  const label = `Switch to ${theme === "dark" ? "light" : "dark"} theme`;
  const Icon = theme === "dark" ? Sun : Moon;
  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-label={label}
      title={label}
      className="fixed right-4 bottom-4 z-20 grid size-11 cursor-pointer place-items-center rounded-full border border-rule bg-surface text-ink-soft shadow-md transition-colors hover:text-ink sm:right-6 sm:bottom-6 print:hidden"
    >
      <Icon className="size-[1.15rem]" aria-hidden="true" />
    </button>
  );
}
