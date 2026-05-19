'use client';

import { PaperScore } from '../api/client';
import { RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis, Radar, ResponsiveContainer } from 'recharts';
import { useState, useEffect } from 'react';
import { ChevronDown, ChevronUp } from 'lucide-react';
import WeightControls from './WeightControls';

interface ScoreOverviewProps {
  score: PaperScore;
  weights: Record<string, number>;
  onWeightsChange: (weights: Record<string, number>) => void;
}

const dimensionLabels: Record<string, string> = {
  novelty: '新颖性',
  technical_depth: '技术深度',
  rigor: '严谨性',
  clarity: '清晰度',
  relevance: '相关性',
  empirical_rigor: '实验严谨性',
};

export default function ScoreOverview({ score, weights, onWeightsChange }: ScoreOverviewProps) {
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [localWeights, setLocalWeights] = useState(weights);
  const [recalculatedScore, setRecalculatedScore] = useState(score.weighted_total);

  useEffect(() => {
    // Load showAdvanced state from localStorage
    const saved = localStorage.getItem('showWeights');
    if (saved !== null) {
      setShowAdvanced(saved === 'true');
    }
  }, []);

  useEffect(() => {
    // Save showAdvanced state to localStorage
    localStorage.setItem('showWeights', String(showAdvanced));
  }, [showAdvanced]);

  useEffect(() => {
    setLocalWeights(weights);
  }, [weights]);

  useEffect(() => {
    // Recalculate total score with custom weights
    if (!score?.scores?.scores) {
      setRecalculatedScore(0);
      return;
    }
    const total = Object.entries(localWeights).reduce((sum, [key, weight]) => {
      const dimensionScore = score.scores.scores[key as keyof typeof score.scores.scores];
      if (dimensionScore && typeof dimensionScore === 'object' && 'score' in dimensionScore) {
        return sum + dimensionScore.score * weight;
      }
      return sum;
    }, 0);
    setRecalculatedScore(total);
  }, [localWeights, score?.scores?.scores]);

  // Safety check for score data
  if (!score || !score.scores || !score.scores.scores) {
    return (
      <div className="space-y-6">
        <h2 className="text-xl font-bold text-gray-900 dark:text-gray-100">概览</h2>
        <div className="p-6 text-center text-gray-500 dark:text-gray-400">
          <p>评分数据不完整</p>
        </div>
      </div>
    );
  }

  // Prepare radar chart data
  const radarData = Object.entries(score.scores.scores).map(([key, value]) => ({
    dimension: dimensionLabels[key] || key,
    score: typeof value === 'object' && 'score' in value ? value.score : 0,
  }));

  const getScoreColor = (score: number) => {
    if (score >= 80) return 'text-green-600 dark:text-green-400 bg-green-50 dark:bg-green-900/20 border-green-200 dark:border-green-800';
    if (score >= 60) return 'text-blue-600 dark:text-blue-400 bg-blue-50 dark:bg-blue-900/20 border-blue-200 dark:border-blue-800';
    if (score >= 40) return 'text-yellow-600 dark:text-yellow-400 bg-yellow-50 dark:bg-yellow-900/20 border-yellow-200 dark:border-yellow-800';
    return 'text-red-600 dark:text-red-400 bg-red-50 dark:bg-red-900/20 border-red-200 dark:border-red-800';
  };

  const getRecommendationBadge = (recommendation: string) => {
    const badges: Record<string, { color: string; label: string }> = {
      accept: { color: 'bg-green-100 dark:bg-green-900/30 text-green-800 dark:text-green-300 border-green-300 dark:border-green-700', label: '接受' },
      'weak-accept': { color: 'bg-blue-100 dark:bg-blue-900/30 text-blue-800 dark:text-blue-300 border-blue-300 dark:border-blue-700', label: '弱接受' },
      borderline: { color: 'bg-yellow-100 dark:bg-yellow-900/30 text-yellow-800 dark:text-yellow-300 border-yellow-300 dark:border-yellow-700', label: '边缘' },
      reject: { color: 'bg-red-100 dark:bg-red-900/30 text-red-800 dark:text-red-300 border-red-300 dark:border-red-700', label: '拒绝' },
    };
    const badge = badges[recommendation] || badges.borderline;
    return (
      <span className={`px-3 py-1 rounded-full text-sm font-semibold border ${badge.color}`}>
        {badge.label}
      </span>
    );
  };

  return (
    <div className="space-y-6">
      <h2 className="text-xl font-bold text-gray-900 dark:text-gray-100">概览</h2>

      {/* Score Badge */}
      <div className={`flex items-center justify-between p-6 border-2 rounded-xl ${getScoreColor(recalculatedScore)}`}>
        <div>
          <p className="text-sm font-medium mb-1">加权总分</p>
          <p className="text-5xl font-bold">{recalculatedScore.toFixed(1)}</p>
          <p className="text-sm mt-1">满分 100</p>
          {score.scores.migrated_from_5_scale && (
            <p className="text-xs mt-1 opacity-75">（从5分制转换）</p>
          )}
        </div>
        <div className="text-right space-y-2">
          <div>
            <p className="text-xs font-medium mb-1">推荐决策</p>
            {getRecommendationBadge(score.scores.recommendation)}
          </div>
          <p className="text-xs opacity-75 mt-2">
            模型: <span className="font-mono">glm-4-flash</span>
          </p>
        </div>
      </div>

      {/* Radar Chart */}
      <div className="bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl p-6">
        <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-4">各维度评分</h3>
        <ResponsiveContainer width="100%" height={300}>
          <RadarChart data={radarData}>
            <PolarGrid stroke="#cbd5e1" />
            <PolarAngleAxis dataKey="dimension" tick={{ fontSize: 12, fill: '#64748b' }} />
            <PolarRadiusAxis domain={[0, 100]} tick={{ fontSize: 10, fill: '#94a3b8' }} tickCount={6} />
            <Radar
              name="评分"
              dataKey="score"
              stroke="#3b82f6"
              fill="#3b82f6"
              fillOpacity={0.3}
              strokeWidth={2}
            />
          </RadarChart>
        </ResponsiveContainer>
      </div>

      {/* Advanced Settings - Collapsible */}
      <div className="bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl p-6">
        <button
          onClick={() => setShowAdvanced(!showAdvanced)}
          className="flex items-center justify-between w-full text-left"
        >
          <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100">高级设置</h3>
          {showAdvanced ? (
            <ChevronUp className="w-5 h-5 text-gray-600 dark:text-gray-400" />
          ) : (
            <ChevronDown className="w-5 h-5 text-gray-600 dark:text-gray-400" />
          )}
        </button>

        {showAdvanced && (
          <div className="mt-4 pt-4 border-t border-gray-200 dark:border-gray-700">
            <WeightControls weights={localWeights} onChange={onWeightsChange} />
          </div>
        )}
      </div>

      {/* Overall Comment */}
      {score.scores.overall_comment && (
        <div className="bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800 rounded-xl p-6">
          <h3 className="text-lg font-semibold text-blue-900 dark:text-blue-300 mb-2">总体评价</h3>
          <p className="text-gray-700 dark:text-gray-300 leading-relaxed">{score.scores.overall_comment}</p>
        </div>
      )}
    </div>
  );
}
