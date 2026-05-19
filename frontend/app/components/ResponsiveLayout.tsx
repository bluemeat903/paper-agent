'use client';

import React, { createContext, useContext, useState, useEffect, ReactNode } from 'react';
import { Menu, X } from 'lucide-react';

interface ResponsiveContextType {
  isMobile: boolean;
  isTablet: boolean;
  isDesktop: boolean;
  sidebarOpen: boolean;
  setSidebarOpen: (open: boolean) => void;
  toggleSidebar: () => void;
}

const ResponsiveContext = createContext<ResponsiveContextType | undefined>(undefined);

export function useResponsive() {
  const context = useContext(ResponsiveContext);
  if (!context) {
    throw new Error('useResponsive must be used within a ResponsiveProvider');
  }
  return context;
}

export function ResponsiveProvider({ children }: { children: ReactNode }) {
  const [screenSize, setScreenSize] = useState<'mobile' | 'tablet' | 'desktop'>('desktop');
  const [sidebarOpen, setSidebarOpen] = useState(false);

  useEffect(() => {
    const updateScreenSize = () => {
      const width = window.innerWidth;
      if (width < 768) {
        setScreenSize('mobile');
        setSidebarOpen(false); // Auto-close sidebar on mobile
      } else if (width < 1024) {
        setScreenSize('tablet');
      } else {
        setScreenSize('desktop');
        setSidebarOpen(true); // Auto-open sidebar on desktop
      }
    };

    updateScreenSize();
    window.addEventListener('resize', updateScreenSize);
    return () => window.removeEventListener('resize', updateScreenSize);
  }, []);

  const toggleSidebar = () => {
    setSidebarOpen(!sidebarOpen);
  };

  const value = {
    isMobile: screenSize === 'mobile',
    isTablet: screenSize === 'tablet',
    isDesktop: screenSize === 'desktop',
    sidebarOpen,
    setSidebarOpen,
    toggleSidebar,
  };

  return (
    <ResponsiveContext.Provider value={value}>
      {children}
    </ResponsiveContext.Provider>
  );
}

// Responsive sidebar component
interface ResponsiveSidebarProps {
  children: ReactNode;
  className?: string;
  mobileClassName?: string;
  desktopClassName?: string;
}

export function ResponsiveSidebar({
  children,
  className = '',
  mobileClassName = '',
  desktopClassName = ''
}: ResponsiveSidebarProps) {
  const { isMobile, isDesktop, sidebarOpen, setSidebarOpen } = useResponsive();

  if (isMobile) {
    return (
      <>
        {/* Mobile sidebar overlay */}
        {sidebarOpen && (
          <div
            className="fixed inset-0 bg-black/50 z-40 lg:hidden"
            onClick={() => setSidebarOpen(false)}
          />
        )}

        {/* Mobile sidebar */}
        <div
          className={`
            fixed top-0 left-0 z-50 w-72 h-full bg-card border-r border-border transform transition-transform duration-300 ease-in-out lg:hidden
            ${sidebarOpen ? 'translate-x-0' : '-translate-x-full'}
            ${mobileClassName}
            ${className}
          `}
        >
          <div className="flex flex-col h-full">
            {children}
          </div>
        </div>
      </>
    );
  }

  if (isDesktop) {
    return (
      <aside
        className={`
          w-72 bg-card border-r border-border min-h-screen sticky top-0
          ${desktopClassName}
          ${className}
        `}
      >
        <div className="flex flex-col h-full">
          {children}
        </div>
      </aside>
    );
  }

  return null;
}

// Responsive main content area
export function ResponsiveMain({
  children,
  className = ''
}: {
  children: ReactNode;
  className?: string;
}) {
  const { isMobile, isDesktop } = useResponsive();

  return (
    <main
      className={`
        flex-1 min-w-0
        ${isMobile ? 'w-full' : ''}
        ${isDesktop ? 'ml-0' : ''}
        ${className}
      `}
    >
      {children}
    </main>
  );
}

// Mobile menu toggle button
export function MobileMenuToggle() {
  const { toggleSidebar, sidebarOpen } = useResponsive();

  return (
    <button
      onClick={toggleSidebar}
      className="btn btn-ghost btn-sm lg:hidden"
      aria-label="Toggle menu"
    >
      {sidebarOpen ? (
        <X className="w-5 h-5" />
      ) : (
        <Menu className="w-5 h-5" />
      )}
    </button>
  );
}

// Responsive grid component
interface ResponsiveGridProps {
  children: ReactNode;
  cols?: {
    mobile?: number;
    tablet?: number;
    desktop?: number;
    wide?: number;
  };
  gap?: number | string;
  className?: string;
}

export function ResponsiveGrid({
  children,
  cols = { mobile: 1, tablet: 2, desktop: 3, wide: 4 },
  gap = 6,
  className = ''
}: ResponsiveGridProps) {
  const gridClasses = [
    'grid',
    `gap-${gap}`,
    cols.mobile && `grid-cols-${cols.mobile}`,
    cols.tablet && `md:grid-cols-${cols.tablet}`,
    cols.desktop && `lg:grid-cols-${cols.desktop}`,
    cols.wide && `xl:grid-cols-${cols.wide}`,
    className
  ].filter(Boolean).join(' ');

  return (
    <div className={gridClasses}>
      {children}
    </div>
  );
}

// Responsive container component
interface ResponsiveContainerProps {
  children: ReactNode;
  size?: 'sm' | 'md' | 'lg' | 'xl' | 'full';
  className?: string;
}

export function ResponsiveContainer({
  children,
  size = 'xl',
  className = ''
}: ResponsiveContainerProps) {
  const sizeClasses = {
    sm: 'max-w-2xl',
    md: 'max-w-4xl',
    lg: 'max-w-6xl',
    xl: 'max-w-7xl',
    full: 'max-w-full'
  };

  return (
    <div className={`
      container mx-auto px-4 sm:px-6 lg:px-8
      ${sizeClasses[size]}
      ${className}
    `}>
      {children}
    </div>
  );
}

// Responsive text component
interface ResponsiveTextProps {
  children: ReactNode;
  size?: 'xs' | 'sm' | 'base' | 'lg' | 'xl' | '2xl' | '3xl' | '4xl' | '5xl';
  weight?: 'normal' | 'medium' | 'semibold' | 'bold';
  className?: string;
  as?: keyof JSX.IntrinsicElements;
}

export function ResponsiveText({
  children,
  size = 'base',
  weight = 'normal',
  className = '',
  as: Component = 'p'
}: ResponsiveTextProps) {
  const sizeClasses = {
    xs: 'text-xs sm:text-sm',
    sm: 'text-sm sm:text-base',
    base: 'text-base sm:text-lg',
    lg: 'text-lg sm:text-xl',
    xl: 'text-xl sm:text-2xl',
    '2xl': 'text-2xl sm:text-3xl',
    '3xl': 'text-3xl sm:text-4xl',
    '4xl': 'text-4xl sm:text-5xl',
    '5xl': 'text-5xl sm:text-6xl'
  };

  const weightClasses = {
    normal: 'font-normal',
    medium: 'font-medium',
    semibold: 'font-semibold',
    bold: 'font-bold'
  };

  return (
    <Component
      className={`
        ${sizeClasses[size]}
        ${weightClasses[weight]}
        ${className}
      `}
    >
      {children}
    </Component>
  );
}

// Responsive spacing utility
export function useResponsiveSpacing() {
  const { isMobile, isTablet, isDesktop } = useResponsive();

  return {
    padding: {
      section: isMobile ? 'py-12' : isTablet ? 'py-16' : 'py-20',
      content: isMobile ? 'px-4' : isTablet ? 'px-6' : 'px-8',
      card: isMobile ? 'p-4' : isTablet ? 'p-6' : 'p-8'
    },
    margin: {
      section: isMobile ? 'mb-8' : isTablet ? 'mb-12' : 'mb-16',
      item: isMobile ? 'mb-4' : isTablet ? 'mb-6' : 'mb-8'
    },
    gap: {
      grid: isMobile ? 'gap-4' : isTablet ? 'gap-6' : 'gap-8',
      flex: isMobile ? 'gap-2' : isTablet ? 'gap-4' : 'gap-6'
    }
  };
}

// Responsive breakpoints hook
export function useBreakpoint() {
  const [breakpoint, setBreakpoint] = useState<'xs' | 'sm' | 'md' | 'lg' | 'xl' | '2xl'>('lg');

  useEffect(() => {
    const updateBreakpoint = () => {
      const width = window.innerWidth;
      if (width < 640) setBreakpoint('xs');
      else if (width < 768) setBreakpoint('sm');
      else if (width < 1024) setBreakpoint('md');
      else if (width < 1280) setBreakpoint('lg');
      else if (width < 1536) setBreakpoint('xl');
      else setBreakpoint('2xl');
    };

    updateBreakpoint();
    window.addEventListener('resize', updateBreakpoint);
    return () => window.removeEventListener('resize', updateBreakpoint);
  }, []);

  return breakpoint;
}