'use client';

import { useMemo } from 'react';
import { RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis, Radar, ResponsiveContainer, Tooltip } from 'recharts';

interface ScoreDimensionChartProps {
  scores: {
    novelty?: { score: number };
    technical_depth?: { score: number };
    empirical_rigor?: { score: number };
    rigor?: { score: number };
    clarity?: { score: number };
    relevance?: { score: number };
  };
  size?: 'small' | 'medium' | 'large';
}

export default function ScoreDimensionChart({ scores, size = 'small' }: ScoreDimensionChartProps) {
  const radarData = useMemo(() => {
    const dimensionLabels: Record<string, { label: string; icon: string }> = {
      novelty: { label: '新颖性', icon: '💡' },
      technical_depth: { label: '技术深度', icon: '🔬' },
      empirical_rigor: { label: '实验严谨', icon: '📊' },
      rigor: { label: '严谨性', icon: '📊' },
      clarity: { label: '清晰度', icon: '📝' },
      relevance: { label: '相关性', icon: '🎯' },
    };

    // Convert scores to radar chart format
    return Object.entries(scores)
      .filter(([_, value]) => value && typeof value === 'object' && 'score' in value)
      .map(([key, value]) => ({
        dimension: dimensionLabels[key]?.label || key,
        score: value.score,
        fullMark: 100,
      }));
  }, [scores]);

  const sizeConfig = {
    small: { height: 200, fontSize: 11 },
    medium: { height: 280, fontSize: 13 },
    large: { height: 360, fontSize: 15 },
  };

  const config = sizeConfig[size];

  if (radarData.length === 0) {
    return (
      <div className="text-center py-4 text-gray-500 dark:text-gray-400">
        暂无评分数据
      </div>
    );
  }

  return (
    <div className="w-full" style={{ height: config.height }}>
      <ResponsiveContainer width="100%" height="100%">
        <RadarChart data={radarData}>
          <PolarGrid stroke="#cbd5e1" strokeDasharray="3 3" />
          <PolarAngleAxis
            dataKey="dimension"
            tick={{ fill: '#64748b', fontSize: config.fontSize, fontWeight: 500 }}
          />
          <PolarRadiusAxis
            angle={90}
            domain={[0, 100]}
            tick={{ fill: '#94a3b8', fontSize: 10 }}
            tickCount={6}
          />
          <Radar
            name="评分"
            dataKey="score"
            stroke="#3b82f6"
            fill="#3b82f6"
            fillOpacity={0.3}
            strokeWidth={2}
          />
          <Tooltip
            formatter={(value: number) => [`${value.toFixed(1)} 分`, '评分']}
            contentStyle={{
              backgroundColor: 'rgba(255, 255, 255, 0.95)',
              border: '1px solid #e2e8f0',
              borderRadius: '8px',
              padding: '8px 12px',
            }}
          />
        </RadarChart>
      </ResponsiveContainer>
    </div>
  );
}
