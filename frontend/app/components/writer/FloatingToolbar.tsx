'use client';

import React, { useEffect, useState } from 'react';

interface FloatingToolbarProps {
  visible: boolean;
  position: { top: number; left: number };
  onAction: (intent: string) => void;
  intents: Record<string, { name: string; description: string }>;
  isLoading?: boolean;
}

/**
 * 浮动工具栏：选中文字后显示的快捷改写按钮
 */
export default function FloatingToolbar({
  visible,
  position,
  onAction,
  intents,
  isLoading = false,
}: FloatingToolbarProps) {
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  if (!mounted || !visible) return null;

  // 常用的改写操作（前4个）
  const quickIntents = Object.entries(intents).slice(0, 4);

  return (
    <div
      className="fixed z-[9999] bg-white shadow-xl rounded-lg border-2 border-blue-500 p-2 flex gap-1 animate-in fade-in slide-in-from-top-2 duration-200"
      style={{
        top: `${position.top}px`,
        left: `${position.left}px`,
        transform: 'translateY(-100%) translateY(-10px)', // 浮动在选区上方
        pointerEvents: 'auto',
      }}
      onClick={(e) => e.stopPropagation()}
    >
      {quickIntents.map(([key, intent]) => (
        <button
          key={key}
          onClick={() => onAction(key)}
          disabled={isLoading}
          className="px-3 py-1.5 text-xs font-medium bg-gray-50 hover:bg-gray-100 text-gray-700 rounded transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          title={intent.description}
        >
          {intent.name}
        </button>
      ))}

      {/* 更多操作按钮 */}
      <div className="relative group">
        <button
          disabled={isLoading}
          className="px-2 py-1.5 text-xs font-medium bg-gray-50 hover:bg-gray-100 text-gray-700 rounded transition-colors disabled:opacity-50"
          title="更多操作"
        >
          ⋯
        </button>
        <div className="absolute bottom-full right-0 mb-1 w-32 bg-white border border-gray-200 rounded-md shadow-lg opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all">
          {Object.entries(intents).slice(4).map(([key, intent]) => (
            <button
              key={key}
              onClick={() => onAction(key)}
              disabled={isLoading}
              className="w-full px-3 py-2 text-left text-xs text-gray-700 hover:bg-gray-50 disabled:opacity-50"
              title={intent.description}
            >
              {intent.name}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
