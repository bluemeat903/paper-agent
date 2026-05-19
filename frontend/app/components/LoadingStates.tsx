'use client';

import { Loader2, RefreshCw } from 'lucide-react';

// Full page loading spinner
export function FullPageLoader({ message = '加载中...' }: { message?: string }) {
  return (
    <div className="min-h-screen flex items-center justify-center">
      <div className="text-center space-y-4">
        <Loader2 className="w-8 h-8 animate-spin text-primary mx-auto" />
        <p className="text-muted-foreground">{message}</p>
      </div>
    </div>
  );
}

// Inline loading spinner
export function LoadingSpinner({ size = 'sm', message }: { size?: 'sm' | 'md' | 'lg'; message?: string }) {
  const sizeClasses = {
    sm: 'w-4 h-4',
    md: 'w-6 h-6',
    lg: 'w-8 h-8'
  };

  return (
    <div className="flex items-center gap-2">
      <Loader2 className={`${sizeClasses[size]} animate-spin text-primary`} />
      {message && <span className="text-sm text-muted-foreground">{message}</span>}
    </div>
  );
}

// Skeleton loading components
export function SkeletonCard() {
  return (
    <div className="card animate-pulse">
      <div className="p-6 space-y-4">
        <div className="flex items-start gap-4">
          <div className="w-12 h-12 bg-muted rounded-full" />
          <div className="flex-1 space-y-2">
            <div className="skeleton-title" />
            <div className="flex gap-2">
              <div className="skeleton h-6 w-20" />
              <div className="skeleton h-6 w-16" />
            </div>
          </div>
        </div>
        <div className="space-y-2">
          <div className="skeleton-text" />
          <div className="skeleton-text" />
          <div className="skeleton-text-short" />
        </div>
      </div>
    </div>
  );
}

export function SkeletonList({ count = 3 }: { count?: number }) {
  return (
    <div className="space-y-4">
      {Array.from({ length: count }, (_, i) => (
        <SkeletonCard key={i} />
      ))}
    </div>
  );
}

export function SkeletonTable({ rows = 5, cols = 4 }: { rows?: number; cols?: number }) {
  return (
    <div className="card overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full">
          <thead>
            <tr className="border-b border-border">
              {Array.from({ length: cols }, (_, i) => (
                <th key={i} className="p-4 text-left">
                  <div className="skeleton h-6 w-24" />
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Array.from({ length: rows }, (_, i) => (
              <tr key={i} className="border-b border-border last:border-b-0">
                {Array.from({ length: cols }, (_, j) => (
                  <td key={j} className="p-4">
                    <div className="skeleton h-4 w-full" />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// Loading overlay for components
export function LoadingOverlay({ isLoading, children, message }: {
  isLoading: boolean;
  children: React.ReactNode;
  message?: string;
}) {
  return (
    <div className="relative">
      {children}
      {isLoading && (
        <div className="absolute inset-0 bg-background/80 backdrop-blur-sm flex items-center justify-center rounded-xl">
          <div className="text-center space-y-2">
            <Loader2 className="w-6 h-6 animate-spin text-primary mx-auto" />
            {message && <p className="text-sm text-muted-foreground">{message}</p>}
          </div>
        </div>
      )}
    </div>
  );
}

// Empty state component
export function EmptyState({
  icon,
  title,
  description,
  action
}: {
  icon?: React.ReactNode;
  title: string;
  description?: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="text-center py-12">
      {icon && (
        <div className="w-16 h-16 bg-muted rounded-xl flex items-center justify-center mx-auto mb-4">
          {icon}
        </div>
      )}
      <h3 className="text-lg font-semibold text-foreground mb-2">{title}</h3>
      {description && (
        <p className="text-muted-foreground mb-6 max-w-md mx-auto">{description}</p>
      )}
      {action}
    </div>
  );
}

// Error state with retry
export function ErrorState({
  error,
  onRetry,
  retryMessage = '重试'
}: {
  error: string | Error;
  onRetry?: () => void;
  retryMessage?: string;
}) {
  const errorMessage = error instanceof Error ? error.message : error;

  return (
    <div className="card border-destructive/20 bg-destructive/5">
      <div className="card-content text-center">
        <div className="w-12 h-12 bg-destructive/10 rounded-xl flex items-center justify-center mx-auto mb-4">
          <svg className="w-6 h-6 text-destructive" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-2.5L13.732 4c-.77-.833-1.732-.833-2.502 0L4.314 16.5c-.77.833.192 2.5 1.732 2.5z" />
          </svg>
        </div>
        <h3 className="text-lg font-semibold text-foreground mb-2">出现错误</h3>
        <p className="text-muted-foreground mb-6">{errorMessage}</p>
        {onRetry && (
          <button
            onClick={onRetry}
            className="btn btn-primary"
          >
            <RefreshCw className="w-4 h-4 mr-2" />
            {retryMessage}
          </button>
        )}
      </div>
    </div>
  );
}

// Progress bar
export function ProgressBar({
  value,
  max = 100,
  label,
  showPercentage = true,
  color = 'primary'
}: {
  value: number;
  max?: number;
  label?: string;
  showPercentage?: boolean;
  color?: 'primary' | 'success' | 'warning' | 'destructive';
}) {
  const percentage = Math.min((value / max) * 100, 100);
  const colorClasses = {
    primary: 'bg-primary',
    success: 'bg-success',
    warning: 'bg-warning',
    destructive: 'bg-destructive'
  };

  return (
    <div className="space-y-2">
      {label && (
        <div className="flex justify-between items-center text-sm">
          <span className="text-foreground">{label}</span>
          {showPercentage && (
            <span className="text-muted-foreground">{percentage.toFixed(0)}%</span>
          )}
        </div>
      )}
      <div className="w-full bg-muted rounded-full h-2">
        <div
          className={`${colorClasses[color]} h-2 rounded-full transition-all duration-300 ease-out`}
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  );
}

// Staggered loading animation
export function StaggeredLoading({
  items,
  renderItem,
  loadingItem
}: {
  items: any[];
  renderItem: (item: any, index: number) => React.ReactNode;
  loadingItem?: React.ReactNode;
}) {
  return (
    <div className="space-y-4">
      {items.map((item, index) => (
        <div
          key={index}
          className="animate-fade-in"
          style={{ animationDelay: `${index * 100}ms` }}
        >
          {renderItem(item, index)}
        </div>
      ))}
      {loadingItem && (
        <div className="animate-fade-in" style={{ animationDelay: `${items.length * 100}ms` }}>
          {loadingItem}
        </div>
      )}
    </div>
  );
}