'use client';

import { X } from 'lucide-react';
import { PaperScore } from '../api/client';
import { useState, useEffect } from 'react';
import ScoreOverview from './ScoreOverview';
import ScoreDimensions from './ScoreDimensions';
import ScoreHighlights from './ScoreHighlights';
import ScoreRisks from './ScoreRisks';
import ScoreEvidence from './ScoreEvidence';
import ScoreRawJson from './ScoreRawJson';

interface ScoreDrawerProps {
  score: PaperScore | null;
  onClose: () => void;
  onWeightsChange?: (weights: Record<string, number>) => void;
}

type Section = 'overview' | 'dimensions' | 'highlights' | 'risks' | 'evidence' | 'json';

export default function ScoreDrawer({ score, onClose, onWeightsChange }: ScoreDrawerProps) {
  const [devMode, setDevMode] = useState(false);
  const [activeSection, setActiveSection] = useState<Section>('overview');
  const [weights, setWeights] = useState<Record<string, number>>(score?.weights || {});

  useEffect(() => {
    // Load devMode from localStorage
    const saved = localStorage.getItem('devMode');
    setDevMode(saved === 'true');
  }, []);

  useEffect(() => {
    // Save devMode to localStorage
    localStorage.setItem('devMode', String(devMode));
  }, [devMode]);

  useEffect(() => {
    if (score?.weights) {
      setWeights(score.weights);
    }
  }, [score]);

  if (!score) return null;

  const handleWeightsChange = (newWeights: Record<string, number>) => {
    setWeights(newWeights);
    onWeightsChange?.(newWeights);
  };

  const scrollToSection = (section: Section) => {
    setActiveSection(section);
    const element = document.getElementById(section);
    element?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  // Build sections array dynamically - only include JSON if devMode is enabled
  const sections: { id: Section; label: string; icon: string }[] = [
    { id: 'overview', label: '概览', icon: '📊' },
    { id: 'dimensions', label: '维度评分', icon: '📐' },
    { id: 'highlights', label: '亮点', icon: '✨' },
    { id: 'risks', label: '风险', icon: '⚠️' },
    { id: 'evidence', label: '证据片段', icon: '📑' },
  ];

  // Only add JSON section if devMode is enabled
  if (devMode) {
    sections.push({ id: 'json', label: '原始数据', icon: '🔧' });
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-end bg-black/50 backdrop-blur-sm animate-fade-in">
      <div className="h-full w-full max-w-6xl bg-white dark:bg-gray-900 shadow-2xl flex animate-slide-in-right">
        {/* Left Sidebar - Navigation */}
        <div className="w-[280px] border-r border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 flex flex-col">
          <div className="p-6 border-b border-gray-200 dark:border-gray-700">
            <h2 className="text-lg font-semibold text-gray-900 dark:text-gray-100">评分报告</h2>
            <p className="text-sm text-gray-600 dark:text-gray-400 mt-1">
              论文ID: {score.arxiv_id}
            </p>
          </div>

          <nav className="flex-1 overflow-y-auto p-4">
            <div className="space-y-1">
              {sections.map((section) => (
                <button
                  key={section.id}
                  onClick={() => scrollToSection(section.id)}
                  className={`w-full flex items-center gap-3 px-4 py-3 rounded-lg text-left transition-all duration-300 ${
                    activeSection === section.id
                      ? 'bg-gradient-to-r from-blue-600 to-indigo-600 text-white shadow-lg scale-105 transform'
                      : 'text-gray-700 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-700 hover:scale-102 hover:shadow-md'
                  }`}
                >
                  <span className="text-xl transition-transform duration-300 group-hover:scale-110">{section.icon}</span>
                  <span className="font-medium">{section.label}</span>
                </button>
              ))}
            </div>
          </nav>

          <div className="p-4 border-t border-gray-200 dark:border-gray-700 space-y-3">
            {/* Dev Mode Toggle */}
            <label className="flex items-center gap-3 cursor-pointer">
              <input
                type="checkbox"
                checked={devMode}
                onChange={(e) => setDevMode(e.target.checked)}
                className="w-4 h-4 rounded accent-blue-600"
              />
              <span className="text-sm font-medium text-gray-700 dark:text-gray-300">
                开发者模式
              </span>
            </label>

            <button
              onClick={onClose}
              className="w-full px-4 py-2 bg-gray-200 dark:bg-gray-700 text-gray-700 dark:text-gray-300 rounded-lg hover:bg-gray-300 dark:hover:bg-gray-600 transition-colors font-medium"
            >
              关闭
            </button>
          </div>
        </div>

        {/* Right Content Area - Scrollable */}
        <div className="flex-1 flex flex-col">
          {/* Header */}
          <div className="flex items-center justify-between p-6 border-b border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-900 sticky top-0 z-10">
            <div>
              <h1 className="text-2xl font-bold text-gray-900 dark:text-gray-100">论文评分分析</h1>
              <p className="text-sm text-gray-600 dark:text-gray-400 mt-1">
                评分时间: {new Date(score.created_at).toLocaleString('zh-CN')}
              </p>
            </div>
            <button
              onClick={onClose}
              className="p-2 text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-gray-100 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-lg transition-colors"
              aria-label="关闭"
            >
              <X className="w-6 h-6" />
            </button>
          </div>

          {/* Scrollable Content */}
          <div className="flex-1 overflow-y-auto p-6 space-y-8 bg-gray-50 dark:bg-gray-900">
            <div id="overview">
              <ScoreOverview
                score={score}
                weights={weights}
                onWeightsChange={handleWeightsChange}
              />
            </div>

            <div id="dimensions">
              <ScoreDimensions score={score} />
            </div>

            <div id="highlights">
              <ScoreHighlights highlights={score.scores.highlights} />
            </div>

            <div id="risks">
              <ScoreRisks risks={score.scores.risks} />
            </div>

            <div id="evidence">
              <ScoreEvidence evidenceSpans={score.scores.evidence_spans} />
            </div>

            {/* Only render JSON section if devMode is enabled */}
            {devMode && (
              <div id="json">
                <ScoreRawJson score={score} />
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
