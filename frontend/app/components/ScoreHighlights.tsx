'use client';

import { Copy, Check } from 'lucide-react';
import { useState } from 'react';

interface ScoreHighlightsProps {
  highlights: string[];
}

export default function ScoreHighlights({ highlights }: ScoreHighlightsProps) {
  const [copiedIndex, setCopiedIndex] = useState<number | null>(null);

  const copyToClipboard = (text: string, index: number) => {
    navigator.clipboard.writeText(text);
    setCopiedIndex(index);
    setTimeout(() => setCopiedIndex(null), 2000);
  };

  if (!highlights || highlights.length === 0) {
    return (
      <div className="space-y-4">
        <h2 className="text-xl font-bold text-gray-900 dark:text-gray-100">论文亮点</h2>
        <div className="bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl p-6 text-center">
          <p className="text-gray-600 dark:text-gray-400">暂无论文亮点</p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-bold text-gray-900 dark:text-gray-100">论文亮点</h2>
      <div className="space-y-3">
        {highlights.map((highlight, index) => (
          <div
            key={index}
            className="group relative bg-green-50 dark:bg-green-900/20 border-2 border-green-200 dark:border-green-800 rounded-xl p-4 hover:shadow-md transition-shadow"
          >
            <div className="flex items-start gap-3">
              <span className="text-xl">✨</span>
              <p className="flex-1 text-gray-800 dark:text-gray-200 leading-relaxed">{highlight}</p>
              <button
                onClick={() => copyToClipboard(highlight, index)}
                className="opacity-0 group-hover:opacity-100 p-2 text-green-600 dark:text-green-400 hover:bg-green-100 dark:hover:bg-green-900/30 rounded-lg transition-all"
                aria-label="复制到剪贴板"
              >
                {copiedIndex === index ? (
                  <Check className="w-4 h-4" />
                ) : (
                  <Copy className="w-4 h-4" />
                )}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
