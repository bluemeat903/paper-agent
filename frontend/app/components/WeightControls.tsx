'use client';

import { useState, useEffect } from 'react';
import { RotateCcw } from 'lucide-react';

const DEFAULT_WEIGHTS = {
  novelty: 0.25,
  technical_depth: 0.25,
  empirical_rigor: 0.20,
  clarity: 0.15,
  relevance: 0.15,
};

const DIMENSION_LABELS: Record<string, string> = {
  novelty: '新颖性',
  technical_depth: '技术深度',
  empirical_rigor: '实验严谨性',
  clarity: '清晰度',
  relevance: '相关性',
};

interface WeightControlsProps {
  weights: Record<string, number>;
  onChange: (weights: Record<string, number>) => void;
}

export default function WeightControls({ weights, onChange }: WeightControlsProps) {
  const [localWeights, setLocalWeights] = useState(weights);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLocalWeights(weights);
  }, [weights]);

  const handleWeightChange = (dimension: string, value: number) => {
    const newWeights = { ...localWeights, [dimension]: value };
    setLocalWeights(newWeights);

    // Calculate sum
    const sum = Object.values(newWeights).reduce((a, b) => a + b, 0);

    // Validate sum
    if (Math.abs(sum - 1.0) < 0.01) {
      setError(null);
      onChange(newWeights);
    } else {
      setError(`权重总和必须为 1.0（当前：${sum.toFixed(2)}）`);
    }
  };

  const handleReset = () => {
    setLocalWeights(DEFAULT_WEIGHTS);
    setError(null);
    onChange(DEFAULT_WEIGHTS);
  };

  const normalizeWeights = () => {
    const sum = Object.values(localWeights).reduce((a, b) => a + b, 0);
    if (sum === 0) return;

    const normalized = Object.entries(localWeights).reduce(
      (acc, [key, value]) => ({
        ...acc,
        [key]: parseFloat((value / sum).toFixed(3)),
      }),
      {}
    );

    setLocalWeights(normalized);
    setError(null);
    onChange(normalized);
  };

  const sum = Object.values(localWeights).reduce((a, b) => a + b, 0);

  return (
    <div className="space-y-4">
      <div className="flex justify-between items-center mb-4">
        <h3 className="font-semibold text-gray-900 dark:text-gray-100">评分权重</h3>
        <button
          onClick={handleReset}
          className="flex items-center gap-2 px-3 py-1 text-sm text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-gray-100 border border-gray-300 dark:border-gray-600 rounded-lg hover:bg-gray-50 dark:hover:bg-gray-700 transition-colors"
          aria-label="重置权重"
        >
          <RotateCcw className="w-4 h-4" />
          重置
        </button>
      </div>

      {/* Weight Sliders */}
      <div className="space-y-4">
        {Object.entries(DIMENSION_LABELS).map(([key, label]) => (
          <div key={key}>
            <div className="flex justify-between items-center mb-2">
              <label htmlFor={`weight-${key}`} className="text-sm font-medium text-gray-700 dark:text-gray-300">
                {label}
              </label>
              <span className="text-sm font-mono text-gray-900 dark:text-gray-100">
                {(localWeights[key] * 100).toFixed(0)}%
              </span>
            </div>
            <input
              id={`weight-${key}`}
              type="range"
              min="0"
              max="1"
              step="0.01"
              value={localWeights[key]}
              onChange={(e) => handleWeightChange(key, parseFloat(e.target.value))}
              className="w-full h-2 bg-gray-200 dark:bg-gray-700 rounded-lg appearance-none cursor-pointer accent-blue-600"
              aria-label={label}
            />
          </div>
        ))}
      </div>

      {/* Sum Display and Actions */}
      <div className="pt-4 border-t border-gray-200 dark:border-gray-700">
        <div className="flex justify-between items-center mb-2">
          <span className="text-sm font-medium text-gray-700 dark:text-gray-300">总计:</span>
          <span
            className={`text-sm font-mono font-semibold ${
              Math.abs(sum - 1.0) < 0.01 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400'
            }`}
          >
            {(sum * 100).toFixed(0)}%
          </span>
        </div>

        {error && (
          <div className="mb-2 p-2 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg">
            <p className="text-xs text-red-700 dark:text-red-400">{error}</p>
          </div>
        )}

        {Math.abs(sum - 1.0) >= 0.01 && (
          <button
            onClick={normalizeWeights}
            className="w-full px-3 py-2 text-sm bg-blue-50 dark:bg-blue-900/20 text-blue-700 dark:text-blue-400 rounded-lg hover:bg-blue-100 dark:hover:bg-blue-900/30 transition-colors"
            aria-label="归一化"
          >
            归一化
          </button>
        )}
      </div>
    </div>
  );
}
