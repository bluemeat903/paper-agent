'use client';

import { Copy, Check } from 'lucide-react';
import { useState } from 'react';

interface ScoreEvidenceProps {
  evidenceSpans: string[];
}

export default function ScoreEvidence({ evidenceSpans }: ScoreEvidenceProps) {
  const [copiedIndex, setCopiedIndex] = useState<number | null>(null);
  const [copiedAll, setCopiedAll] = useState(false);

  const copyToClipboard = (text: string, index: number | 'all') => {
    navigator.clipboard.writeText(text);
    if (index === 'all') {
      setCopiedAll(true);
      setTimeout(() => setCopiedAll(false), 2000);
    } else {
      setCopiedIndex(index);
      setTimeout(() => setCopiedIndex(null), 2000);
    }
  };

  const copyAllAsJson = () => {
    const json = JSON.stringify({ evidence_spans: evidenceSpans }, null, 2);
    copyToClipboard(json, 'all');
  };

  if (!evidenceSpans || evidenceSpans.length === 0) {
    return (
      <div className="space-y-4">
        <h2 className="text-xl font-bold text-gray-900 dark:text-gray-100">证据引用</h2>
        <div className="bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl p-6 text-center">
          <p className="text-gray-600 dark:text-gray-400">暂无证据引用</p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold text-gray-900 dark:text-gray-100">证据引用</h2>
        <button
          onClick={copyAllAsJson}
          className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 dark:hover:bg-blue-600 transition-colors text-sm font-medium"
        >
          {copiedAll ? (
            <>
              <Check className="w-4 h-4" />
              已复制
            </>
          ) : (
            <>
              <Copy className="w-4 h-4" />
              复制 JSON
            </>
          )}
        </button>
      </div>

      <p className="text-sm text-gray-600 dark:text-gray-400">
        从论文摘要中引用的关键证据片段
      </p>

      <div className="space-y-3">
        {evidenceSpans.map((evidence, index) => (
          <div
            key={index}
            className="group relative bg-blue-50 dark:bg-blue-900/20 border-2 border-blue-200 dark:border-blue-800 rounded-xl p-4 hover:shadow-md transition-shadow"
          >
            <div className="flex items-start gap-3">
              <span className="text-lg font-mono text-blue-600 dark:text-blue-400 font-semibold">
                [{index + 1}]
              </span>
              <p className="flex-1 text-gray-800 dark:text-gray-200 leading-relaxed italic">
                "{evidence}"
              </p>
              <button
                onClick={() => copyToClipboard(evidence, index)}
                className="opacity-0 group-hover:opacity-100 p-2 text-blue-600 dark:text-blue-400 hover:bg-blue-100 dark:hover:bg-blue-900/30 rounded-lg transition-all"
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
