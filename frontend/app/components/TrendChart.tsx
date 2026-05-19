'use client';

import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import { TrendResponse } from '../api/client';

interface TrendChartProps {
  data: TrendResponse;
}

export default function TrendChart({ data }: TrendChartProps) {
  if (!data.data || data.data.length === 0) {
    return (
      <div className="bg-white rounded-2xl shadow-md p-6 border border-gray-100">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Score Trends</h3>
        <div className="text-center py-12 text-gray-500">
          No trend data available for the selected period.
        </div>
      </div>
    );
  }

  // Format data for recharts
  const chartData = data.data.map((point) => ({
    date: new Date(point.date).toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
    score: point.average_score,
    count: point.count,
  }));

  return (
    <div className="bg-white rounded-2xl shadow-md p-6 border border-gray-100">
      <div className="mb-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-1">Score Trends</h3>
        <p className="text-sm text-gray-600">
          Average scores over the last {data.period_days} days
          {data.category && ` for category ${data.category}`}
        </p>
      </div>

      <ResponsiveContainer width="100%" height={300}>
        <LineChart data={chartData} margin={{ top: 5, right: 20, bottom: 5, left: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
          <XAxis
            dataKey="date"
            stroke="#6b7280"
            style={{ fontSize: '12px' }}
            tick={{ fill: '#6b7280' }}
          />
          <YAxis
            domain={[0, 5]}
            stroke="#6b7280"
            style={{ fontSize: '12px' }}
            tick={{ fill: '#6b7280' }}
            label={{ value: 'Average Score', angle: -90, position: 'insideLeft', style: { fill: '#6b7280' } }}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: '#ffffff',
              border: '1px solid #e5e7eb',
              borderRadius: '8px',
              padding: '8px 12px',
            }}
            formatter={(value: number, name: string) => {
              if (name === 'score') return [value.toFixed(2), 'Avg Score'];
              if (name === 'count') return [value, 'Papers'];
              return [value, name];
            }}
          />
          <Legend
            wrapperStyle={{ paddingTop: '20px' }}
            formatter={(value) => (value === 'score' ? 'Average Score' : 'Paper Count')}
          />
          <Line
            type="monotone"
            dataKey="score"
            stroke="#2563eb"
            strokeWidth={2}
            dot={{ fill: '#2563eb', r: 4 }}
            activeDot={{ r: 6 }}
            name="score"
          />
        </LineChart>
      </ResponsiveContainer>

      {/* Summary Stats */}
      <div className="mt-6 grid grid-cols-3 gap-4">
        <div className="text-center p-3 bg-gray-50 rounded-lg">
          <div className="text-sm text-gray-600 mb-1">Total Papers</div>
          <div className="text-2xl font-bold text-gray-900">
            {data.data.reduce((sum, point) => sum + point.count, 0)}
          </div>
        </div>
        <div className="text-center p-3 bg-gray-50 rounded-lg">
          <div className="text-sm text-gray-600 mb-1">Avg Score</div>
          <div className="text-2xl font-bold text-gray-900">
            {(
              data.data.reduce((sum, point) => sum + point.average_score, 0) / data.data.length
            ).toFixed(2)}
          </div>
        </div>
        <div className="text-center p-3 bg-gray-50 rounded-lg">
          <div className="text-sm text-gray-600 mb-1">Period</div>
          <div className="text-2xl font-bold text-gray-900">{data.period_days}d</div>
        </div>
      </div>
    </div>
  );
}
