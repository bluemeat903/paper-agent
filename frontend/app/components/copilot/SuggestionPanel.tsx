'use client';

import { useState, useMemo } from 'react';
import { Search, ChevronDown, ChevronUp, Copy, Trash2, Check, FileEdit } from 'lucide-react';

/**
 * 建议条目
 */
export interface Suggestion {
  id: string;
  source: string; // 原文片段
  original: string; // 完整原文
  rewritten: string; // 改写后文本
  intent: string; // 改写意图
  tone?: string; // 使用的语气
  tips?: string[]; // 改写建议/说明
  timestamp: number; // 创建时间戳
}

/**
 * SuggestionPanel Props
 */
interface SuggestionPanelProps {
  suggestions: Suggestion[];
  onReplace?: (suggestion: Suggestion) => void;
  onInsert?: (suggestion: Suggestion) => void;
  onDelete?: (id: string) => void;
  onClear?: () => void;
}

/**
 * AI 建议面板组件（独立显示，不内联）
 *
 * 功能：
 * - 显示所有改写建议
 * - 搜索和筛选
 * - 操作：替换选区、插入光标处、复制、删除
 * - 展开/折叠详情
 */
export default function SuggestionPanel({
  suggestions,
  onReplace,
  onInsert,
  onDelete,
  onClear,
}: SuggestionPanelProps) {
  const [searchQuery, setSearchQuery] = useState('');
  const [filterIntent, setFilterIntent] = useState<string>('all');
  const [expandedIds, setExpandedIds] = useState<Set<string>>(new Set());

  /**
   * 筛选后的建议列表
   */
  const filteredSuggestions = useMemo(() => {
    let filtered = suggestions;

    // 按意图筛选
    if (filterIntent !== 'all') {
      filtered = filtered.filter((s) => s.intent === filterIntent);
    }

    // 搜索
    if (searchQuery.trim()) {
      const query = searchQuery.toLowerCase();
      filtered = filtered.filter(
        (s) =>
          s.original.toLowerCase().includes(query) ||
          s.rewritten.toLowerCase().includes(query) ||
          s.intent.toLowerCase().includes(query)
      );
    }

    return filtered;
  }, [suggestions, searchQuery, filterIntent]);

  /**
   * 所有意图类型
   */
  const intentTypes = useMemo(() => {
    const types = new Set(suggestions.map((s) => s.intent));
    return Array.from(types);
  }, [suggestions]);

  /**
   * 切换展开状态
   */
  const toggleExpand = (id: string) => {
    setExpandedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  };

  /**
   * 复制到剪贴板
   */
  const copyToClipboard = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      // TODO: 显示成功提示
    } catch (error) {
      console.error('复制失败:', error);
    }
  };

  /**
   * 格式化时间戳
   */
  const formatTimestamp = (timestamp: number): string => {
    const date = new Date(timestamp);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMins = Math.floor(diffMs / 60000);

    if (diffMins < 1) return '刚刚';
    if (diffMins < 60) return `${diffMins} 分钟前`;

    const diffHours = Math.floor(diffMins / 60);
    if (diffHours < 24) return `${diffHours} 小时前`;

    return date.toLocaleDateString('zh-CN', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  return (
    <div className="h-full flex flex-col bg-white border-l border-gray-200">
      {/* 头部 */}
      <div className="p-4 border-b border-gray-200">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-lg font-semibold text-gray-900">改写建议</h2>
          {suggestions.length > 0 && (
            <button
              onClick={onClear}
              className="text-sm text-gray-500 hover:text-red-600 transition-colors"
            >
              清空全部
            </button>
          )}
        </div>

        {/* 搜索框 */}
        <div className="relative mb-3">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
          <input
            type="text"
            placeholder="搜索建议..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-10 pr-4 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        {/* 意图筛选 */}
        {intentTypes.length > 0 && (
          <div className="flex items-center gap-2 flex-wrap">
            <button
              onClick={() => setFilterIntent('all')}
              className={`px-3 py-1 text-xs rounded-full transition-colors ${
                filterIntent === 'all'
                  ? 'bg-blue-500 text-white'
                  : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
              }`}
            >
              全部 ({suggestions.length})
            </button>
            {intentTypes.map((intent) => (
              <button
                key={intent}
                onClick={() => setFilterIntent(intent)}
                className={`px-3 py-1 text-xs rounded-full transition-colors ${
                  filterIntent === intent
                    ? 'bg-blue-500 text-white'
                    : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
                }`}
              >
                {intent} ({suggestions.filter((s) => s.intent === intent).length})
              </button>
            ))}
          </div>
        )}
      </div>

      {/* 建议列表 */}
      <div className="flex-1 overflow-y-auto">
        {filteredSuggestions.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-gray-400">
            <FileEdit className="w-12 h-12 mb-2" />
            <p className="text-sm">
              {suggestions.length === 0 ? '暂无改写建议' : '未找到匹配的建议'}
            </p>
          </div>
        ) : (
          <div className="divide-y divide-gray-100">
            {filteredSuggestions.map((suggestion) => {
              const isExpanded = expandedIds.has(suggestion.id);

              return (
                <div key={suggestion.id} className="p-4 hover:bg-gray-50 transition-colors">
                  {/* 建议头部 */}
                  <div className="flex items-start justify-between mb-2">
                    <div className="flex-1">
                      <div className="flex items-center gap-2 mb-1">
                        <span className="px-2 py-0.5 text-xs font-medium bg-blue-100 text-blue-700 rounded">
                          {suggestion.intent}
                        </span>
                        {suggestion.tone && (
                          <span className="text-xs text-gray-500">· {suggestion.tone}</span>
                        )}
                        <span className="text-xs text-gray-400">
                          {formatTimestamp(suggestion.timestamp)}
                        </span>
                      </div>
                      <p className="text-sm text-gray-600 line-clamp-2">
                        {suggestion.source || suggestion.original.slice(0, 100)}
                      </p>
                    </div>

                    <button
                      onClick={() => toggleExpand(suggestion.id)}
                      className="ml-2 p-1 text-gray-400 hover:text-gray-600 transition-colors"
                    >
                      {isExpanded ? (
                        <ChevronUp className="w-4 h-4" />
                      ) : (
                        <ChevronDown className="w-4 h-4" />
                      )}
                    </button>
                  </div>

                  {/* 改写结果预览 */}
                  <div className="mb-3">
                    <p
                      className={`text-sm text-gray-900 ${
                        isExpanded ? '' : 'line-clamp-3'
                      }`}
                    >
                      {suggestion.rewritten}
                    </p>
                  </div>

                  {/* 改写提示 */}
                  {isExpanded && suggestion.tips && suggestion.tips.length > 0 && (
                    <div className="mb-3 p-2 bg-blue-50 rounded text-xs text-blue-700">
                      <ul className="list-disc list-inside space-y-1">
                        {suggestion.tips.map((tip, index) => (
                          <li key={index}>{tip}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {/* 操作按钮 */}
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => onReplace?.(suggestion)}
                      className="flex items-center gap-1 px-3 py-1.5 text-xs font-medium text-white bg-blue-500 rounded hover:bg-blue-600 transition-colors"
                    >
                      <Check className="w-3 h-3" />
                      替换选区
                    </button>
                    <button
                      onClick={() => onInsert?.(suggestion)}
                      className="flex items-center gap-1 px-3 py-1.5 text-xs font-medium text-blue-600 bg-blue-50 rounded hover:bg-blue-100 transition-colors"
                    >
                      <FileEdit className="w-3 h-3" />
                      插入光标处
                    </button>
                    <button
                      onClick={() => copyToClipboard(suggestion.rewritten)}
                      className="p-1.5 text-gray-500 hover:text-gray-700 hover:bg-gray-100 rounded transition-colors"
                      title="复制"
                    >
                      <Copy className="w-3.5 h-3.5" />
                    </button>
                    <button
                      onClick={() => onDelete?.(suggestion.id)}
                      className="p-1.5 text-gray-500 hover:text-red-600 hover:bg-red-50 rounded transition-colors"
                      title="删除"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
