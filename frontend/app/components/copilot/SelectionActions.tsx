'use client';

import { useState, useEffect } from 'react';
import {
  Sparkles,
  FileText,
  Minimize2,
  Maximize2,
  RefreshCw,
  Palette,
} from 'lucide-react';
import { rewriteText, type RewriteRequest } from '@/app/api/writer';
import type { Suggestion } from './SuggestionPanel';

/**
 * SelectionActions Props
 */
interface SelectionActionsProps {
  selectedText: string;
  selectionPosition: { top: number; left: number } | null;
  tone?: string;
  onSuggestionCreated?: (suggestion: Suggestion) => void;
  onClose?: () => void;
}

/**
 * 快捷改写意图
 */
const QUICK_INTENTS = [
  { id: 'polish', name: '润色', icon: Sparkles, color: 'blue' },
  { id: 'formalize', name: '正式化', icon: FileText, color: 'purple' },
  { id: 'concise', name: '精简', icon: Minimize2, color: 'green' },
  { id: 'expand', name: '扩写', icon: Maximize2, color: 'orange' },
  { id: 'change-tone', name: '换语气', icon: Palette, color: 'pink' },
] as const;

/**
 * 选区操作工具栏组件
 *
 * 功能：
 * - 浮动在选中文本上方
 * - 快速改写操作
 * - 结果添加到建议面板
 */
export default function SelectionActions({
  selectedText,
  selectionPosition,
  tone = 'academic',
  onSuggestionCreated,
  onClose,
}: SelectionActionsProps) {
  const [loading, setLoading] = useState(false);
  const [activeIntent, setActiveIntent] = useState<string | null>(null);

  /**
   * 执行改写
   */
  const handleRewrite = async (intent: string) => {
    if (!selectedText.trim() || loading) return;

    setLoading(true);
    setActiveIntent(intent);

    try {
      const request: RewriteRequest = {
        text: selectedText,
        intent,
        tone,
      };

      const response = await rewriteText(request);

      // 创建建议条目
      const suggestion: Suggestion = {
        id: `${Date.now()}-${Math.random().toString(36).substr(2, 9)}`,
        source: selectedText.slice(0, 100) + (selectedText.length > 100 ? '...' : ''),
        original: response.original,
        rewritten: response.rewritten,
        intent: response.intent,
        tone: response.tone,
        tips: response.tips,
        timestamp: Date.now(),
      };

      onSuggestionCreated?.(suggestion);
      onClose?.();
    } catch (error: any) {
      console.error('改写失败:', error);
      alert(`改写失败: ${error.message}`);
    } finally {
      setLoading(false);
      setActiveIntent(null);
    }
  };

  /**
   * 点击外部关闭
   */
  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      const target = e.target as HTMLElement;
      if (!target.closest('.selection-actions')) {
        onClose?.();
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [onClose]);

  /**
   * 按 Esc 关闭
   */
  useEffect(() => {
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose?.();
      }
    };

    document.addEventListener('keydown', handleEscape);
    return () => document.removeEventListener('keydown', handleEscape);
  }, [onClose]);

  // 不显示
  if (!selectionPosition || !selectedText.trim()) {
    return null;
  }

  return (
    <div
      className="selection-actions fixed z-50 bg-white rounded-lg shadow-lg border border-gray-200 p-2 flex items-center gap-1"
      style={{
        top: `${selectionPosition.top}px`,
        left: `${selectionPosition.left}px`,
        transform: 'translate(-50%, -100%) translateY(-8px)',
      }}
    >
      {QUICK_INTENTS.map(({ id, name, icon: Icon, color }) => {
        const isActive = activeIntent === id;
        const isLoading = loading && isActive;

        return (
          <button
            key={id}
            onClick={() => handleRewrite(id)}
            disabled={loading}
            className={`
              flex items-center gap-1.5 px-3 py-1.5 rounded text-sm font-medium
              transition-all duration-200
              ${
                isActive
                  ? `bg-${color}-500 text-white`
                  : `text-gray-700 hover:bg-${color}-50 hover:text-${color}-700`
              }
              ${loading && !isActive ? 'opacity-50 cursor-not-allowed' : ''}
            `}
            title={name}
          >
            {isLoading ? (
              <RefreshCw className="w-4 h-4 animate-spin" />
            ) : (
              <Icon className="w-4 h-4" />
            )}
            <span>{name}</span>
          </button>
        );
      })}

      {/* 关闭按钮 */}
      <div className="w-px h-6 bg-gray-200 mx-1" />
      <button
        onClick={onClose}
        disabled={loading}
        className="px-2 py-1.5 text-gray-400 hover:text-gray-600 transition-colors"
        title="关闭"
      >
        <svg
          className="w-4 h-4"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M6 18L18 6M6 6l12 12"
          />
        </svg>
      </button>
    </div>
  );
}
