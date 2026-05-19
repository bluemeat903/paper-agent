'use client';

import React, { createContext, useContext, useState, useEffect, ReactNode } from 'react';
import { Moon, Sun } from 'lucide-react';

type Theme = 'dark' | 'light' | 'system';

interface ThemeContextType {
  theme: Theme;
  setTheme: (theme: Theme) => void;
  resolvedTheme: 'dark' | 'light';
}

const ThemeContext = createContext<ThemeContextType | undefined>(undefined);

export function useTheme() {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error('useTheme must be used within a ThemeProvider');
  }
  return context;
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setTheme] = useState<Theme>('system');
  const [resolvedTheme, setResolvedTheme] = useState<'dark' | 'light'>('light');
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
    // Load theme from localStorage
    try {
      const savedTheme = localStorage.getItem('theme') as Theme;
      if (savedTheme && ['light', 'dark', 'system'].includes(savedTheme)) {
        setTheme(savedTheme);
      }
    } catch (error) {
      console.error('Failed to load theme from localStorage:', error);
    }
  }, []);

  useEffect(() => {
    if (!mounted) return;

    // Save theme to localStorage
    try {
      localStorage.setItem('theme', theme);
    } catch (error) {
      console.error('Failed to save theme to localStorage:', error);
    }

    // Apply theme to document
    try {
      const root = window.document.documentElement;
      root.classList.remove('light', 'dark');

      if (theme === 'system') {
        const systemTheme = window.matchMedia('(prefers-color-scheme: dark)').matches
          ? 'dark'
          : 'light';
        root.classList.add(systemTheme);
        setResolvedTheme(systemTheme);
      } else {
        root.classList.add(theme);
        setResolvedTheme(theme);
      }
    } catch (error) {
      console.error('Failed to apply theme:', error);
    }
  }, [theme, mounted]);

  // Listen for system theme changes
  useEffect(() => {
    if (!mounted) return;

    try {
      const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)');

      const handleChange = () => {
        if (theme === 'system') {
          const systemTheme = mediaQuery.matches ? 'dark' : 'light';
          const root = window.document.documentElement;
          root.classList.remove('light', 'dark');
          root.classList.add(systemTheme);
          setResolvedTheme(systemTheme);
        }
      };

      mediaQuery.addEventListener('change', handleChange);
      return () => mediaQuery.removeEventListener('change', handleChange);
    } catch (error) {
      console.error('Failed to setup media query listener:', error);
    }
  }, [theme, mounted]);

  return (
    <ThemeContext.Provider value={{ theme, setTheme, resolvedTheme }}>
      {children}
    </ThemeContext.Provider>
  );
}

// Simple theme toggle button
export function DarkModeToggle() {
  const { theme, setTheme, resolvedTheme } = useTheme();
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  const toggleTheme = () => {
    if (theme === 'light') {
      setTheme('dark');
    } else if (theme === 'dark') {
      setTheme('system');
    } else {
      setTheme('light');
    }
  };

  const getIcon = () => {
    if (theme === 'light') {
      return <Sun className="w-4 h-4" />;
    } else if (theme === 'dark') {
      return <Moon className="w-4 h-4" />;
    } else {
      // System theme
      return resolvedTheme === 'dark' ?
        <Moon className="w-4 h-4" /> :
        <Sun className="w-4 h-4" />;
    }
  };

  const getLabel = () => {
    if (theme === 'light') return '浅色模式';
    if (theme === 'dark') return '深色模式';
    return `系统模式 (${resolvedTheme === 'dark' ? '深色' : '浅色'})`;
  };

  // Don't render during SSR to avoid hydration mismatch
  if (!mounted) {
    return (
      <button
        className="btn btn-ghost btn-sm"
        disabled
        aria-label="Loading theme"
      >
        <Sun className="w-4 h-4 opacity-0" />
      </button>
    );
  }

  return (
    <button
      onClick={toggleTheme}
      className="btn btn-ghost btn-sm"
      title={getLabel()}
      aria-label={getLabel()}
    >
      {getIcon()}
    </button>
  );
}

// Advanced theme selector dropdown
export function ThemeSelector() {
  const { theme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  const themes = [
    { value: 'light' as Theme, label: '浅色模式', icon: Sun },
    { value: 'dark' as Theme, label: '深色模式', icon: Moon },
    { value: 'system' as Theme, label: '跟随系统', icon: ({ className }: { className?: string }) => (
      <svg className={className} fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9.75 17L9 20l-1 1h8l-1-1-.75-3M3 13h18M5 17h14a2 2 0 002-2V5a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" />
      </svg>
    )},
  ];

  // Don't render during SSR to avoid hydration mismatch
  if (!mounted) {
    return (
      <div className="relative group">
        <button className="btn btn-ghost btn-sm flex items-center gap-2" disabled>
          <Sun className="w-4 h-4 opacity-0" />
          <span className="hidden sm:inline opacity-0">加载中</span>
        </button>
      </div>
    );
  }

  const currentTheme = themes.find(t => t.value === theme);
  const CurrentIcon = currentTheme?.icon;

  return (
    <div className="relative group">
      <button className="btn btn-ghost btn-sm flex items-center gap-2">
        {CurrentIcon && <CurrentIcon className="w-4 h-4" />}
        <span className="hidden sm:inline">{currentTheme?.label}</span>
      </button>

      <div className="absolute right-0 mt-1 w-48 bg-card border border-border rounded-lg shadow-lg opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all z-50">
        {themes.map((themeOption) => {
          const Icon = themeOption.icon;
          return (
            <button
              key={themeOption.value}
              onClick={() => setTheme(themeOption.value)}
              className={`
                w-full px-4 py-2 text-left text-sm flex items-center gap-3
                hover:bg-accent hover:text-accent-foreground
                transition-colors
                ${theme === themeOption.value ? 'bg-accent text-accent-foreground' : 'text-foreground'}
              `}
            >
              <Icon className="w-4 h-4" />
              {themeOption.label}
            </button>
          );
        })}
      </div>
    </div>
  );
}

// Hook for theme-aware styling
export function useThemeAware() {
  const { resolvedTheme } = useTheme();

  return {
    isDark: resolvedTheme === 'dark',
    isLight: resolvedTheme === 'light',
    theme: resolvedTheme,
    // Theme-aware utilities
    colors: {
      background: resolvedTheme === 'dark' ? 'hsl(var(--background))' : 'hsl(var(--background))',
      foreground: resolvedTheme === 'dark' ? 'hsl(var(--foreground))' : 'hsl(var(--foreground))',
      muted: resolvedTheme === 'dark' ? 'hsl(var(--muted))' : 'hsl(var(--muted))',
      border: resolvedTheme === 'dark' ? 'hsl(var(--border))' : 'hsl(var(--border))',
    },
    // Theme-aware classes
    classes: {
      card: resolvedTheme === 'dark' ? 'bg-gray-900 border-gray-800' : 'bg-white border-gray-200',
      input: resolvedTheme === 'dark' ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-300',
      text: resolvedTheme === 'dark' ? 'text-gray-100' : 'text-gray-900',
      subtext: resolvedTheme === 'dark' ? 'text-gray-400' : 'text-gray-600',
    }
  };
}

// Theme-aware component wrapper
export function ThemeAware({
  children,
  className = ''
}: {
  children: React.ReactNode;
  className?: string;
}) {
  const { isDark } = useThemeAware();

  return (
    <div className={`transition-colors duration-200 ${isDark ? 'dark' : ''} ${className}`}>
      {children}
    </div>
  );
}

// Initialize theme on app mount
export function ThemeInitializer() {
  const { theme, setTheme } = useTheme();

  useEffect(() => {
    // This ensures the theme is properly set on initial load
    const root = document.documentElement;

    // Remove any existing theme classes
    root.classList.remove('light', 'dark');

    // Apply the correct theme
    if (theme === 'system') {
      const systemTheme = window.matchMedia('(prefers-color-scheme: dark)').matches
        ? 'dark'
        : 'light';
      root.classList.add(systemTheme);
    } else {
      root.classList.add(theme);
    }

    // Add transition class for smooth theme switching
    root.style.setProperty('--color-transition', 'background-color 0.3s ease, color 0.3s ease, border-color 0.3s ease');
  }, [theme]);

  return null;
}