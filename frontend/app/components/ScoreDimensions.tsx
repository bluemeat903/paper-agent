'use client';

import { useState } from 'react';
import { ChevronDown, ChevronUp, Star } from 'lucide-react';
import { ScoreDetail } from '../api/client';

interface ScoreDimensionsProps {
  score: ScoreDetail;
}

const dimensionConfig: Record<string, { icon: string; label: string; color: string; darkColor: string }> = {
  novelty: { icon: '💡', label: '新颖性', color: 'bg-purple-50 border-purple-200 text-purple-900', darkColor: 'dark:bg-purple-900/20 dark:border-purple-800 dark:text-purple-200' },
  technical_depth: { icon: '🔬', label: '技术深度', color: 'bg-blue-50 border-blue-200 text-blue-900', darkColor: 'dark:bg-blue-900/20 dark:border-blue-800 dark:text-blue-200' },
  rigor: { icon: '📊', label: '严谨性', color: 'bg-green-50 border-green-200 text-green-900', darkColor: 'dark:bg-green-900/20 dark:border-green-800 dark:text-green-200' },
  empirical_rigor: { icon: '📊', label: '实验严谨性', color: 'bg-green-50 border-green-200 text-green-900', darkColor: 'dark:bg-green-900/20 dark:border-green-800 dark:text-green-200' },
  clarity: { icon: '📝', label: '清晰度', color: 'bg-yellow-50 border-yellow-200 text-yellow-900', darkColor: 'dark:bg-yellow-900/20 dark:border-yellow-800 dark:text-yellow-200' },
  relevance: { icon: '🎯', label: '相关性', color: 'bg-orange-50 border-orange-200 text-orange-900', darkColor: 'dark:bg-orange-900/20 dark:border-orange-800 dark:text-orange-200' },
};

export default function ScoreDimensions({ score }: ScoreDimensionsProps) {
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});

  // Safety check
  if (!score || !score.scores) {
    console.log('ScoreDimensions: No score or score.scores', { score });
    return (
      <div className="space-y-4">
        <h2 className="text-xl font-bold text-gray-900 dark:text-gray-100">维度评分</h2>
        <div className="bg-yellow-50 dark:bg-yellow-900/20 border border-yellow-200 dark:border-yellow-800 rounded-xl p-4">
          <p className="text-sm text-gray-700 dark:text-gray-300">维度评分数据不可用</p>
        </div>
      </div>
    );
  }

  // Debug: Check if scores exists
  console.log('ScoreDimensions: score', score);
  console.log('ScoreDimensions: score.scores', score.scores);

  // Handle potential double nesting: check if score.scores.scores exists
  let dimensions = score.scores;

  // Check for double nesting
  if (dimensions && typeof dimensions === 'object' && 'scores' in dimensions) {
    console.log('ScoreDimensions: Detected double nesting, using dimensions.scores');
    dimensions = (dimensions as any).scores;
  }

  console.log('ScoreDimensions: final dimensions', dimensions);
  console.log('ScoreDimensions: dimensions type', typeof dimensions);
  console.log('ScoreDimensions: dimensions keys', dimensions ? Object.keys(dimensions) : 'no keys');

  if (!dimensions || typeof dimensions !== 'object') {
    console.error('ScoreDimensions: Invalid dimensions', { dimensions, type: typeof dimensions });
    return (
      <div className="space-y-4">
        <h2 className="text-xl font-bold text-gray-900 dark:text-gray-100">维度评分</h2>
        <div className="bg-yellow-50 dark:bg-yellow-900/20 border border-yellow-200 dark:border-yellow-800 rounded-xl p-4">
          <p className="text-sm text-gray-700 dark:text-gray-300">维度数据格式错误</p>
          <pre className="text-xs mt-2 overflow-auto">{JSON.stringify(score, null, 2)}</pre>
        </div>
      </div>
    );
  }

  const toggleExpand = (dimension: string) => {
    setExpanded((prev) => ({ ...prev, [dimension]: !prev[dimension] }));
  };

  const renderStars = (score: number) => {
    // Convert 100-point scale to 5-star display
    const filledStars = Math.round((score / 100) * 5);
    return (
      <div className="flex gap-1">
        {[1, 2, 3, 4, 5].map((star) => (
          <Star
            key={star}
            className={`w-5 h-5 ${
              star <= filledStars ? 'fill-yellow-400 text-yellow-400' : 'text-gray-300 dark:text-gray-600'
            }`}
          />
        ))}
      </div>
    );
  };

  const getProgressBarColor = (score: number) => {
    if (score >= 80) return 'bg-green-500';
    if (score >= 60) return 'bg-blue-500';
    if (score >= 40) return 'bg-yellow-500';
    return 'bg-red-500';
  };

  console.log('ScoreDimensions: About to render, dimensions entries:', Object.entries(dimensions));

  const dimensionEntries = Object.entries(dimensions).filter(([key, value]) => {
    // Check if value is an object and not null first
    if (typeof value !== 'object' || value === null) {
      console.log(`ScoreDimensions: Skipping ${key} - not an object:`, value);
      return false;
    }
    // Now safely check for 'score' property
    const hasScore = 'score' in value;
    console.log(`ScoreDimensions: Checking ${key}:`, { value, hasScore });
    return hasScore;
  });

  console.log('ScoreDimensions: Valid dimension entries:', dimensionEntries);

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-bold text-gray-900 dark:text-gray-100">维度评分 ({dimensionEntries.length})</h2>

      {dimensionEntries.length === 0 && (
        <div className="bg-yellow-50 dark:bg-yellow-900/20 border border-yellow-200 dark:border-yellow-800 rounded-xl p-4">
          <p className="text-sm text-gray-700 dark:text-gray-300">未找到有效的维度评分数据</p>
          <pre className="text-xs mt-2 overflow-auto">{JSON.stringify(dimensions, null, 2)}</pre>
        </div>
      )}

      {dimensionEntries.map(([key, value]) => {
        const config = dimensionConfig[key] || dimensionConfig.novelty;
        const isExpanded = expanded[key];

        return (
          <div
            key={key}
            className={`border-2 rounded-xl overflow-hidden transition-all duration-200 ${config.color} ${config.darkColor} ${
              isExpanded ? 'shadow-lg' : 'shadow-sm hover:shadow-md'
            }`}
          >
            <div className="p-5">
              <div
                className="flex items-start justify-between cursor-pointer group"
                onClick={() => toggleExpand(key)}
              >
                <div className="flex items-center gap-3 flex-1">
                  <span className="text-3xl">{config.icon}</span>
                  <div className="flex-1">
                    <div className="flex items-center gap-2">
                      <h3 className="text-lg font-semibold">{config.label}</h3>
                      {!isExpanded && (
                        <span className="text-xs opacity-50 group-hover:opacity-70 transition-opacity">
                          (点击查看详情)
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-4 mt-2">
                      {renderStars(value.score)}
                      <span className="text-2xl font-bold">{value.score.toFixed(1)}</span>
                    </div>
                  </div>
                </div>
                <button
                  className="p-2 hover:bg-white/50 dark:hover:bg-black/20 rounded-lg transition-colors"
                  aria-label={isExpanded ? '折叠' : '展开'}
                  onClick={(e) => {
                    e.stopPropagation();
                    toggleExpand(key);
                  }}
                >
                  {isExpanded ? (
                    <ChevronUp className="w-5 h-5" />
                  ) : (
                    <ChevronDown className="w-5 h-5" />
                  )}
                </button>
              </div>

              {/* Progress Bar */}
              <div className="mt-4 bg-white/50 dark:bg-black/20 rounded-full h-2 overflow-hidden">
                <div
                  className={`h-full transition-all duration-500 ${getProgressBarColor(value.score)}`}
                  style={{ width: `${value.score}%` }}
                />
              </div>

              {/* Reason - Expandable */}
              <div className="mt-3">
                <div className="flex items-start gap-2 mb-1">
                  <span className="text-xs font-semibold uppercase tracking-wide opacity-75 shrink-0">评价:</span>
                  <div className="flex-1">
                    <p className={`text-sm leading-relaxed ${!isExpanded ? 'line-clamp-2' : 'whitespace-pre-wrap'}`}>
                      {value.reason}
                    </p>
                    {/* Show expand hint if content is long */}
                    {!isExpanded && value.reason && value.reason.length > 100 && (
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          toggleExpand(key);
                        }}
                        className="mt-1 text-xs text-current/60 hover:text-current/80 hover:underline transition-colors inline-flex items-center gap-1"
                      >
                        <span>展开完整评价</span>
                        <ChevronDown className="w-3 h-3" />
                      </button>
                    )}
                  </div>
                </div>
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
