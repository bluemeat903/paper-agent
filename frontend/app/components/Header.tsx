'use client';

import React from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { Sparkles, Upload, PenTool, FileText, TrendingUp, Home, ArrowLeft, LogIn, Bookmark } from 'lucide-react';
import { DarkModeToggle, ThemeSelector } from './DarkModeToggle';
import { useUser } from '../stores/user';
import UserDropdown from './auth/UserDropdown';

interface HeaderProps {
  title?: string;
  showBackButton?: boolean;
  backUrl?: string;
  actions?: React.ReactNode;
}

export default function Header({
  title = 'Paper Agent',
  showBackButton = false,
  backUrl = '/',
  actions
}: HeaderProps) {
  const pathname = usePathname();

  const isActive = (path: string) => pathname === path;

  const mainNavigation = (
    <div className="flex items-center gap-2">
      <Link
        href="/"
        className={`btn btn-ghost group transition-all duration-300 relative ${
          isActive('/')
            ? 'bg-gradient-to-r from-blue-500/20 to-indigo-500/20 dark:from-blue-400/30 dark:to-indigo-400/30 text-blue-700 dark:text-blue-300 scale-105 shadow-md'
            : 'hover:scale-105'
        }`}
      >
        <Home className={`w-4 h-4 group-hover:scale-110 transition-transform ${isActive('/') ? 'text-blue-600 dark:text-blue-400' : ''}`} />
        <span className="hidden sm:inline">首页</span>
        {isActive('/') && (
          <span className="absolute bottom-0 left-1/2 -translate-x-1/2 w-3/4 h-0.5 bg-gradient-to-r from-blue-600 to-indigo-600 dark:from-blue-400 dark:to-indigo-400 rounded-full animate-pulse"></span>
        )}
      </Link>
      <Link
        href="/papers"
        className={`btn btn-ghost group transition-all duration-300 relative ${
          isActive('/papers')
            ? 'bg-gradient-to-r from-purple-500/20 to-pink-500/20 dark:from-purple-400/30 dark:to-pink-400/30 text-purple-700 dark:text-purple-300 scale-105 shadow-md'
            : 'hover:scale-105'
        }`}
      >
        <FileText className={`w-4 h-4 group-hover:scale-110 group-hover:rotate-6 transition-transform ${isActive('/papers') ? 'text-purple-600 dark:text-purple-400' : ''}`} />
        <span className="hidden sm:inline">论文浏览</span>
        {isActive('/papers') && (
          <span className="absolute bottom-0 left-1/2 -translate-x-1/2 w-3/4 h-0.5 bg-gradient-to-r from-purple-600 to-pink-600 dark:from-purple-400 dark:to-pink-400 rounded-full animate-pulse"></span>
        )}
      </Link>
      <Link
        href="/trending"
        className={`btn btn-ghost group transition-all duration-300 relative ${
          isActive('/trending')
            ? 'bg-gradient-to-r from-orange-500/20 to-red-500/20 dark:from-orange-400/30 dark:to-red-400/30 text-orange-700 dark:text-orange-300 scale-105 shadow-md'
            : 'hover:scale-105'
        }`}
      >
        <TrendingUp className={`w-4 h-4 group-hover:scale-110 group-hover:translate-y-[-2px] transition-transform ${isActive('/trending') ? 'text-orange-600 dark:text-orange-400' : ''}`} />
        <span className="hidden sm:inline">热门论文</span>
        {isActive('/trending') && (
          <span className="absolute bottom-0 left-1/2 -translate-x-1/2 w-3/4 h-0.5 bg-gradient-to-r from-orange-600 to-red-600 dark:from-orange-400 dark:to-red-400 rounded-full animate-pulse"></span>
        )}
      </Link>
      <Link
        href="/favorites"
        className={`btn btn-ghost group transition-all duration-300 relative ${
          isActive('/favorites')
            ? 'bg-gradient-to-r from-rose-500/20 to-pink-500/20 dark:from-rose-400/30 dark:to-pink-400/30 text-rose-700 dark:text-rose-300 scale-105 shadow-md'
            : 'hover:scale-105'
        }`}
      >
        <Bookmark className={`w-4 h-4 group-hover:scale-110 group-hover:animate-pulse transition-transform ${isActive('/favorites') ? 'text-rose-600 dark:text-rose-400' : ''}`} />
        <span className="hidden sm:inline">我的收藏</span>
        {isActive('/favorites') && (
          <span className="absolute bottom-0 left-1/2 -translate-x-1/2 w-3/4 h-0.5 bg-gradient-to-r from-rose-600 to-pink-600 dark:from-rose-400 dark:to-pink-400 rounded-full animate-pulse"></span>
        )}
      </Link>
      <Link
        href="/upload"
        className={`btn btn-ghost group transition-all duration-300 relative ${
          isActive('/upload')
            ? 'bg-gradient-to-r from-green-500/20 to-emerald-500/20 dark:from-green-400/30 dark:to-emerald-400/30 text-green-700 dark:text-green-300 scale-105 shadow-md'
            : 'hover:scale-105'
        }`}
      >
        <Upload className={`w-4 h-4 group-hover:scale-110 group-hover:translate-y-[-2px] transition-transform ${isActive('/upload') ? 'text-green-600 dark:text-green-400' : ''}`} />
        <span className="hidden sm:inline">上传论文</span>
        {isActive('/upload') && (
          <span className="absolute bottom-0 left-1/2 -translate-x-1/2 w-3/4 h-0.5 bg-gradient-to-r from-green-600 to-emerald-600 dark:from-green-400 dark:to-emerald-400 rounded-full animate-pulse"></span>
        )}
      </Link>
      <Link
        href="/writer"
        className={`btn btn-ghost group transition-all duration-300 relative ${
          isActive('/writer')
            ? 'bg-gradient-to-r from-indigo-500/20 to-purple-500/20 dark:from-indigo-400/30 dark:to-purple-400/30 text-indigo-700 dark:text-indigo-300 scale-105 shadow-md'
            : 'hover:scale-105'
        }`}
      >
        <PenTool className={`w-4 h-4 group-hover:scale-110 group-hover:rotate-12 transition-transform ${isActive('/writer') ? 'text-indigo-600 dark:text-indigo-400' : ''}`} />
        <span className="hidden sm:inline">写作工作台</span>
        {isActive('/writer') && (
          <span className="absolute bottom-0 left-1/2 -translate-x-1/2 w-3/4 h-0.5 bg-gradient-to-r from-indigo-600 to-purple-600 dark:from-indigo-400 dark:to-purple-400 rounded-full animate-pulse"></span>
        )}
      </Link>
    </div>
  );

  const quickActions = actions || (
    <div className="flex items-center gap-2">
      <Link
        href="/upload"
        className="btn btn-primary btn-sm hidden sm:flex"
      >
        <Upload className="w-4 h-4" />
        上传论文
      </Link>
      <Link
        href="/writer"
        className="btn btn-secondary btn-sm hidden sm:flex"
      >
        <PenTool className="w-4 h-4" />
        写作工作台
      </Link>
    </div>
  );

  const { user, isAuthenticated } = useUser();

  return (
    <header className="page-header">
      <div className="page-header-content">
        <nav className="page-header-nav">
          {/* Logo/Brand */}
          <div className="flex items-center gap-4">
            {showBackButton && (
              <Link
                href={backUrl}
                className="btn btn-ghost btn-sm"
              >
                <ArrowLeft className="w-4 h-4" />
                <span className="hidden sm:inline">返回</span>
              </Link>
            )}
            <Link href="/" className="page-header-title group">
              <Sparkles className="w-6 h-6 text-primary group-hover:animate-pulse group-hover:rotate-12 transition-transform duration-300" />
              <span className="group-hover:text-primary transition-colors">{title}</span>
            </Link>
          </div>

          {/* Desktop Navigation */}
          <div className="hidden lg:flex items-center gap-6">
            {mainNavigation}
            <div className="flex items-center gap-2 ml-4 pl-4 border-l border-border">
              <ThemeSelector />
            </div>
            {quickActions}
            {/* User Auth */}
            {isAuthenticated ? (
              <UserDropdown />
            ) : (
              <div className="flex items-center gap-2">
                <Link
                  href="/login"
                  className="btn btn-ghost btn-sm"
                >
                  <LogIn className="w-4 h-4" />
                  登录
                </Link>
                <Link
                  href="/register"
                  className="btn btn-primary btn-sm"
                >
                  注册
                </Link>
              </div>
            )}
          </div>

          {/* Mobile Actions */}
          <div className="flex lg:hidden items-center gap-2">
            <DarkModeToggle />
            {isAuthenticated ? (
              <UserDropdown />
            ) : (
              <Link
                href="/login"
                className="btn btn-ghost btn-sm"
              >
                <LogIn className="w-4 h-4" />
              </Link>
            )}
            <Link
              href="/upload"
              className="btn btn-primary btn-sm"
            >
              <Upload className="w-4 h-4" />
            </Link>
            <Link
              href="/writer"
              className="btn btn-secondary btn-sm"
            >
              <PenTool className="w-4 h-4" />
            </Link>
          </div>
        </nav>

        {/* Mobile Navigation */}
        <div className="lg:hidden mt-4 pb-4 border-t border-border">
          <div className="flex flex-wrap gap-2 pt-4">
            {mainNavigation}
          </div>
        </div>
      </div>
    </header>
  );
}

// Helper component for page-specific headers
export function PageHeader({
  children,
  description
}: {
  children: React.ReactNode;
  description?: string;
}) {
  return (
    <div className="mb-8 text-center">
      <h1 className="text-3xl font-bold text-foreground mb-2">
        {children}
      </h1>
      {description && (
        <p className="text-lg text-muted-foreground max-w-2xl mx-auto">
          {description}
        </p>
      )}
    </div>
  );
}

// Breadcrumb component for nested navigation
interface BreadcrumbItem {
  label: string;
  href?: string;
}

interface BreadcrumbProps {
  items: BreadcrumbItem[];
}

export function Breadcrumb({ items }: BreadcrumbProps) {
  return (
    <nav className="flex items-center gap-2 text-sm text-muted-foreground mb-6">
      {items.map((item, index) => (
        <div key={index} className="flex items-center gap-2">
          {item.href ? (
            <Link
              href={item.href}
              className="hover:text-foreground transition-colors"
            >
              {item.label}
            </Link>
          ) : (
            <span className="text-foreground">{item.label}</span>
          )}
          {index < items.length - 1 && (
            <span className="text-muted-foreground">/</span>
          )}
        </div>
      ))}
    </nav>
  );
}