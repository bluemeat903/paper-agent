'use client';

import { useState, useEffect } from 'react';
import { X, ChevronDown, ChevronRight, Award, AlertTriangle, Lightbulb } from 'lucide-react';
import { PaperScore } from '../api/client';
import WeightControls from './WeightControls';

interface ScorePanelProps {
  score: PaperScore;
  onClose: () => void;
  onWeightsChange?: (weights: Record<string, number>) => void;
}

const DIMENSION_LABELS: Record<string, string> = {
  novelty: 'Novelty',
  technical_depth: 'Technical Depth',
  empirical_rigor: 'Empirical Rigor',
  clarity: 'Clarity',
  relevance: 'Relevance',
};

const RECOMMENDATION_STYLES: Record<string, { color: string; label: string }> = {
  accept: { color: 'bg-green-100 text-green-800 border-green-200', label: 'Accept' },
  'weak-accept': { color: 'bg-blue-100 text-blue-800 border-blue-200', label: 'Weak Accept' },
  borderline: { color: 'bg-yellow-100 text-yellow-800 border-yellow-200', label: 'Borderline' },
  reject: { color: 'bg-red-100 text-red-800 border-red-200', label: 'Reject' },
};

export default function ScorePanel({ score, onClose, onWeightsChange }: ScorePanelProps) {
  const [weights, setWeights] = useState(score.weights);
  const [expandedDimensions, setExpandedDimensions] = useState<Record<string, boolean>>({});
  const [weightedTotal, setWeightedTotal] = useState(score.weighted_total);

  useEffect(() => {
    // Recalculate total when weights change
    const dimensions = score.scores.scores;
    let total = 0;
    Object.entries(weights).forEach(([key, weight]) => {
      if (dimensions[key as keyof typeof dimensions]) {
        total += dimensions[key as keyof typeof dimensions].score * weight;
      }
    });
    setWeightedTotal(parseFloat(total.toFixed(2)));
  }, [weights, score.scores.scores]);

  const handleWeightsChange = (newWeights: Record<string, number>) => {
    setWeights(newWeights);
    if (onWeightsChange) {
      onWeightsChange(newWeights);
    }
  };

  const toggleDimension = (dimension: string) => {
    setExpandedDimensions((prev) => ({
      ...prev,
      [dimension]: !prev[dimension],
    }));
  };

  const recommendationStyle = RECOMMENDATION_STYLES[score.scores.recommendation] || RECOMMENDATION_STYLES.borderline;

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 z-50 flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-2xl max-w-4xl w-full max-h-[90vh] overflow-hidden flex flex-col">
        {/* Header */}
        <div className="p-6 border-b border-gray-200 flex justify-between items-start">
          <div>
            <h2 className="text-2xl font-bold text-gray-900 mb-2">Paper Score</h2>
            <p className="text-sm text-gray-600">arXiv: {score.arxiv_id}</p>
          </div>
          <button
            onClick={onClose}
            className="text-gray-400 hover:text-gray-600 transition-colors"
            aria-label="Close score panel"
          >
            <X className="w-6 h-6" />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-6">
          <div className="grid md:grid-cols-2 gap-6">
            {/* Left Column: Scores */}
            <div className="space-y-4">
              {/* Total Score */}
              <div className="bg-gradient-to-br from-blue-50 to-blue-100 rounded-xl p-6 border border-blue-200">
                <div className="flex items-center gap-3 mb-2">
                  <Award className="w-6 h-6 text-blue-600" />
                  <h3 className="text-lg font-semibold text-gray-900">Weighted Total</h3>
                </div>
                <div className="text-4xl font-bold text-blue-600">
                  {weightedTotal.toFixed(2)} / 5.0
                </div>
                <div className={`mt-3 inline-block px-3 py-1 rounded-full border font-medium ${recommendationStyle.color}`}>
                  {recommendationStyle.label}
                </div>
              </div>

              {/* Dimension Scores */}
              <div className="space-y-2">
                <h3 className="font-semibold text-gray-900 mb-3">Dimension Scores</h3>
                {Object.entries(score.scores.scores).map(([key, value]) => (
                  <div key={key} className="border border-gray-200 rounded-lg overflow-hidden">
                    <button
                      onClick={() => toggleDimension(key)}
                      className="w-full px-4 py-3 flex justify-between items-center hover:bg-gray-50 transition-colors"
                      aria-expanded={expandedDimensions[key]}
                      aria-label={`Toggle ${DIMENSION_LABELS[key]} details`}
                    >
                      <div className="flex items-center gap-3">
                        {expandedDimensions[key] ? (
                          <ChevronDown className="w-4 h-4 text-gray-400" />
                        ) : (
                          <ChevronRight className="w-4 h-4 text-gray-400" />
                        )}
                        <span className="font-medium text-gray-900">
                          {DIMENSION_LABELS[key]}
                        </span>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="text-sm text-gray-500">
                          {(weights[key] * 100).toFixed(0)}%
                        </span>
                        <span className="font-bold text-blue-600">
                          {value.score.toFixed(1)}
                        </span>
                      </div>
                    </button>
                    {expandedDimensions[key] && (
                      <div className="px-4 py-3 bg-gray-50 border-t border-gray-200">
                        <p className="text-sm text-gray-700">{value.reason}</p>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>

            {/* Right Column: Details and Weights */}
            <div className="space-y-4">
              {/* Weight Controls */}
              <div className="border border-gray-200 rounded-lg p-4">
                <WeightControls weights={weights} onChange={handleWeightsChange} />
              </div>

              {/* Highlights */}
              {score.scores.highlights && score.scores.highlights.length > 0 && (
                <div className="border border-gray-200 rounded-lg p-4">
                  <div className="flex items-center gap-2 mb-3">
                    <Lightbulb className="w-5 h-5 text-green-600" />
                    <h3 className="font-semibold text-gray-900">Highlights</h3>
                  </div>
                  <ul className="space-y-2">
                    {score.scores.highlights.map((highlight, idx) => (
                      <li key={idx} className="text-sm text-gray-700 flex gap-2">
                        <span className="text-green-600">•</span>
                        <span>{highlight}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Risks */}
              {score.scores.risks && score.scores.risks.length > 0 && (
                <div className="border border-gray-200 rounded-lg p-4">
                  <div className="flex items-center gap-2 mb-3">
                    <AlertTriangle className="w-5 h-5 text-orange-600" />
                    <h3 className="font-semibold text-gray-900">Risks & Concerns</h3>
                  </div>
                  <ul className="space-y-2">
                    {score.scores.risks.map((risk, idx) => (
                      <li key={idx} className="text-sm text-gray-700 flex gap-2">
                        <span className="text-orange-600">•</span>
                        <span>{risk}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Overall Comment */}
              <div className="border border-gray-200 rounded-lg p-4">
                <h3 className="font-semibold text-gray-900 mb-2">Overall Assessment</h3>
                <p className="text-sm text-gray-700 leading-relaxed">
                  {score.scores.overall_comment}
                </p>
              </div>

              {/* Evidence Spans */}
              {score.scores.evidence_spans && score.scores.evidence_spans.length > 0 && (
                <div className="border border-gray-200 rounded-lg p-4">
                  <h3 className="font-semibold text-gray-900 mb-2">Key Evidence</h3>
                  <div className="space-y-2">
                    {score.scores.evidence_spans.map((evidence, idx) => (
                      <div key={idx} className="text-xs italic text-gray-600 bg-gray-50 p-2 rounded border-l-2 border-blue-300">
                        "{evidence}"
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="p-4 border-t border-gray-200 bg-gray-50 text-center">
          <p className="text-xs text-gray-500">
            Scored on {new Date(score.created_at).toLocaleString()}
          </p>
        </div>
      </div>
    </div>
  );
}
