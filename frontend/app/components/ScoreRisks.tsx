'use client';

import { Copy, Check } from 'lucide-react';
import { useState } from 'react';

interface ScoreRisksProps {
  risks: string[];
}

export default function ScoreRisks({ risks }: ScoreRisksProps) {
  const [copiedIndex, setCopiedIndex] = useState<number | null>(null);

  const copyToClipboard = (text: string, index: number) => {
    navigator.clipboard.writeText(text);
    setCopiedIndex(index);
    setTimeout(() => setCopiedIndex(null), 2000);
  };

  if (!risks || risks.length === 0) {
    return (
      <div className="space-y-4">
        <h2 className="text-xl font-bold text-gray-900 dark:text-gray-100">潜在风险</h2>
        <div className="bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl p-6 text-center">
          <p className="text-gray-600 dark:text-gray-400">暂无潜在风险</p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-bold text-gray-900 dark:text-gray-100">潜在风险</h2>
      <div className="space-y-3">
        {risks.map((risk, index) => (
          <div
            key={index}
            className="group relative bg-red-50 dark:bg-red-900/20 border-2 border-red-200 dark:border-red-800 rounded-xl p-4 hover:shadow-md transition-shadow"
          >
            <div className="flex items-start gap-3">
              <span className="text-xl">⚠️</span>
              <p className="flex-1 text-gray-800 dark:text-gray-200 leading-relaxed">{risk}</p>
              <button
                onClick={() => copyToClipboard(risk, index)}
                className="opacity-0 group-hover:opacity-100 p-2 text-red-600 dark:text-red-400 hover:bg-red-100 dark:hover:bg-red-900/30 rounded-lg transition-all"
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
