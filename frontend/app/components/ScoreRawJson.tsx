'use client';

import { Copy, Check, ChevronDown, ChevronUp } from 'lucide-react';
import { useState } from 'react';
import { PaperScore } from '../api/client';

interface ScoreRawJsonProps {
  score: PaperScore;
}

export default function ScoreRawJson({ score }: ScoreRawJsonProps) {
  const [copied, setCopied] = useState(false);
  const [collapsed, setCollapsed] = useState(false);

  const copyToClipboard = () => {
    const json = JSON.stringify(score, null, 2);
    navigator.clipboard.writeText(json);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold text-gray-900 dark:text-gray-100">原始 JSON</h2>
        <div className="flex gap-2">
          <button
            onClick={() => setCollapsed(!collapsed)}
            className="flex items-center gap-2 px-4 py-2 bg-gray-200 dark:bg-gray-700 text-gray-700 dark:text-gray-300 rounded-lg hover:bg-gray-300 dark:hover:bg-gray-600 transition-colors text-sm font-medium"
          >
            {collapsed ? (
              <>
                <ChevronDown className="w-4 h-4" />
                展开
              </>
            ) : (
              <>
                <ChevronUp className="w-4 h-4" />
                折叠
              </>
            )}
          </button>
          <button
            onClick={copyToClipboard}
            className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 dark:hover:bg-blue-600 transition-colors text-sm font-medium"
          >
            {copied ? (
              <>
                <Check className="w-4 h-4" />
                已复制
              </>
            ) : (
              <>
                <Copy className="w-4 h-4" />
                复制
              </>
            )}
          </button>
        </div>
      </div>

      {!collapsed && (
        <div className="bg-gray-900 dark:bg-gray-950 text-gray-100 dark:text-gray-200 rounded-xl p-6 overflow-x-auto border border-gray-700">
          <pre className="text-sm font-mono whitespace-pre-wrap">
            {JSON.stringify(score, null, 2)}
          </pre>
        </div>
      )}

      {collapsed && (
        <div className="bg-gray-100 dark:bg-gray-800 border border-gray-300 dark:border-gray-700 rounded-xl p-6 text-center">
          <p className="text-gray-600 dark:text-gray-400 text-sm">JSON 已折叠</p>
        </div>
      )}
    </div>
  );
}
