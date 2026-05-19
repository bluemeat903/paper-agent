'use client';

import { useState } from 'react';
import { useParams } from 'next/navigation';
import useSWR from 'swr';
import Link from 'next/link';
import {
  ArrowLeft,
  FileText,
  Calendar,
  User,
  Download,
  Share2,
  RefreshCw
} from 'lucide-react';
import { apiClient } from '@/app/api/client';
import ScoreOverview from '@/app/components/ScoreOverview';
import ScoreDimensions from '@/app/components/ScoreDimensions';
import ScoreHighlights from '@/app/components/ScoreHighlights';
import ScoreRisks from '@/app/components/ScoreRisks';

export default function ScoreDetailPage() {
  const params = useParams();
  const id = params.id as string;
  const [isReScoring, setIsReScoring] = useState(false);

  // Default weights for scoring
  const [weights, setWeights] = useState({
    novelty: 0.25,
    technical_depth: 0.25,
    empirical_rigor: 0.20,
    clarity: 0.15,
    relevance: 0.15,
  });

  // Fetch score details
  const { data: score, error: scoreError, mutate: refetchScore, isLoading: scoreLoading } = useSWR(
    id ? ['score', id] : null,
    () => apiClient.getScore(id)
  );

  const handleReScore = async () => {
    if (!id) return;

    setIsReScoring(true);
    try {
      // Force re-scoring with the same paper_id
      const newScore = await apiClient.scorePaper({
        paper_id: id,
        weights: {
          novelty: 0.25,
          technical_depth: 0.25,
          empirical_rigor: 0.20,
          clarity: 0.15,
          relevance: 0.15,
        },
      }, true); // force = true
      refetchScore();
    } catch (error) {
      console.error('重新评分失败:', error);
      alert('重新评分失败，请稍后重试');
    } finally {
      setIsReScoring(false);
    }
  };

  if (scoreLoading) {
    return (
      <div className="min-h-screen bg-gray-50 dark:bg-gray-900 flex items-center justify-center">
        <div className="text-center">
          <div className="inline-block w-12 h-12 border-4 border-blue-600 border-t-transparent rounded-full animate-spin" />
          <p className="mt-4 text-gray-600 dark:text-gray-400">加载评分中...</p>
        </div>
      </div>
    );
  }

  if (scoreError || !score) {
    return (
      <div className="min-h-screen bg-gray-50 dark:bg-gray-900 flex items-center justify-center">
        <div className="text-center">
          <p className="text-red-600 dark:text-red-400 mb-4">加载评分失败</p>
          <Link href="/upload" className="inline-block text-blue-600 hover:underline">
            返回上传页面
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100 dark:from-gray-900 dark:to-gray-800">
      <div className="container mx-auto px-4 py-8 max-w-7xl">
        {/* Header */}
        <div className="mb-8">
          <Link
            href="/upload"
            className="inline-flex items-center gap-2 text-blue-600 dark:text-blue-400 hover:text-blue-700 dark:hover:text-blue-300 transition-colors mb-4"
          >
            <ArrowLeft className="w-4 h-4" />
            <span className="font-medium">返回上传页面</span>
          </Link>

          {/* Title Section */}
          <div className="bg-white dark:bg-gray-800 rounded-2xl shadow-lg border border-gray-200 dark:border-gray-700 p-8">
            <h1 className="text-4xl font-bold text-gray-900 dark:text-gray-100 mb-4 leading-tight">
              {score?.paper_title || '上传的文档'}
            </h1>

            {/* Metadata & Actions */}
            <div className="flex flex-wrap items-center gap-4 mb-6">
              <div className="flex items-center gap-2 text-sm text-gray-600 dark:text-gray-400">
                <FileText className="w-4 h-4" />
                <span className="font-mono">{id}</span>
              </div>
              {score?.created_at && (
                <>
                  <span className="text-gray-300 dark:text-gray-600">•</span>
                  <div className="flex items-center gap-2 text-sm text-gray-600 dark:text-gray-400">
                    <Calendar className="w-4 h-4" />
                    <span>{new Date(score.created_at).toLocaleString('zh-CN', {
                      year: 'numeric',
                      month: 'long',
                      day: 'numeric',
                      hour: '2-digit',
                      minute: '2-digit'
                    })}</span>
                  </div>
                </>
              )}
            </div>

            {/* Action Buttons */}
            <div className="flex gap-3">
              <button
                onClick={handleReScore}
                disabled={isReScoring}
                className="flex items-center gap-2 px-5 py-2.5 text-sm font-semibold text-white bg-gradient-to-r from-blue-600 to-blue-700 hover:from-blue-700 hover:to-blue-800 rounded-lg transition-all shadow-md hover:shadow-lg disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <RefreshCw className={`w-4 h-4 ${isReScoring ? 'animate-spin' : ''}`} />
                {isReScoring ? '重新评分中...' : '重新评分'}
              </button>
              <button
                onClick={() => {
                  const url = window.location.href;
                  navigator.clipboard.writeText(url);
                  alert('链接已复制到剪贴板');
                }}
                className="flex items-center gap-2 px-5 py-2.5 text-sm font-semibold text-gray-700 dark:text-gray-300 bg-white dark:bg-gray-700 hover:bg-gray-50 dark:hover:bg-gray-600 border-2 border-gray-300 dark:border-gray-600 rounded-lg transition-all shadow-sm hover:shadow-md"
              >
                <Share2 className="w-4 h-4" />
                分享链接
              </button>
            </div>
          </div>
        </div>

        <div className="grid grid-cols-1 xl:grid-cols-5 gap-6">
          {/* Main Content - Left Side */}
          <div className="xl:col-span-3 space-y-6">
            {/* Abstract */}
            {score && score.paper_abstract && (
              <div className="bg-white dark:bg-gray-800 rounded-2xl shadow-md border border-gray-200 dark:border-gray-700 p-6">
                <h2 className="text-xl font-bold text-gray-900 dark:text-gray-100 mb-4 flex items-center gap-2">
                  📄 论文摘要
                </h2>
                <p className="text-gray-700 dark:text-gray-300 leading-relaxed whitespace-pre-wrap">
                  {score.paper_abstract}
                </p>
              </div>
            )}

            {/* Overall Comment */}
            {score && score.scores?.overall_comment && (
              <div className="bg-gradient-to-br from-blue-50 to-indigo-50 dark:from-blue-900/20 dark:to-indigo-900/20 rounded-2xl shadow-md border-2 border-blue-200 dark:border-blue-800 p-6">
                <h2 className="text-xl font-bold text-blue-900 dark:text-blue-100 mb-4 flex items-center gap-2">
                  💬 AI 总体评价
                </h2>
                <p className="text-gray-800 dark:text-gray-200 leading-relaxed text-base">
                  {score.scores.overall_comment}
                </p>
              </div>
            )}

            {/* Dimensions - Full Width for better readability */}
            {score && (
              <div className="bg-white dark:bg-gray-800 rounded-2xl shadow-md border border-gray-200 dark:border-gray-700 p-6">
                <ScoreDimensions score={score} />
              </div>
            )}
          </div>

          {/* Sidebar - Right Side */}
          <div className="xl:col-span-2 space-y-6">
            {/* Score Overview */}
            {score && (
              <div className="bg-white dark:bg-gray-800 rounded-2xl shadow-md border border-gray-200 dark:border-gray-700 p-6 sticky top-6">
                <ScoreOverview
                  score={score}
                  weights={weights}
                  onWeightsChange={setWeights}
                />
              </div>
            )}

            {/* Highlights & Risks */}
            {score && (
              <div className="bg-white dark:bg-gray-800 rounded-2xl shadow-md border border-gray-200 dark:border-gray-700 p-6">
                <div className="space-y-6">
                  <ScoreHighlights score={score} />
                  <div className="border-t border-gray-200 dark:border-gray-700 pt-6">
                    <ScoreRisks score={score} />
                  </div>
                </div>
              </div>
            )}

            {/* Evidence Spans */}
            {score && score.scores?.evidence_spans && score.scores.evidence_spans.length > 0 && (
              <div className="bg-gradient-to-br from-purple-50 to-pink-50 dark:from-purple-900/20 dark:to-pink-900/20 rounded-2xl shadow-md border-2 border-purple-200 dark:border-purple-800 p-6">
                <h2 className="text-lg font-bold text-purple-900 dark:text-purple-100 mb-4 flex items-center gap-2">
                  📑 关键证据片段
                </h2>
                <div className="space-y-3">
                  {score.scores.evidence_spans.map((evidence: string, idx: number) => (
                    <div
                      key={idx}
                      className="pl-4 border-l-4 border-purple-400 dark:border-purple-600 bg-white/60 dark:bg-black/20 p-3 rounded-r-lg"
                    >
                      <p className="text-sm text-gray-700 dark:text-gray-300 italic leading-relaxed">
                        "{evidence}"
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
