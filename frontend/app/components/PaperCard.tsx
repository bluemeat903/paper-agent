'use client';

import { useState } from 'react';
import { Paper, apiClient } from '../api/client';
import { Clock, ExternalLink, Heart } from 'lucide-react';
import { useUser } from '../stores/user';
import ScoreDimensionChart from './ScoreDimensionChart';

interface PaperCardProps {
  paper: Paper & { chinese_summary?: string }; // Add chinese_summary field
  onScore: (arxivId: string) => void;
  isScoring: boolean;
  score?: any; // 已有的评分数据
  onViewScore?: (arxivId: string) => void; // 查看详细评分
}

export default function PaperCard({ paper, onScore, isScoring, score, onViewScore }: PaperCardProps) {
  const [showSummary, setShowSummary] = useState(false);
  const [summary, setSummary] = useState<string>('');
  const [loadingSummary, setLoadingSummary] = useState(false);
  const [summaryError, setSummaryError] = useState<string>('');
  const [isFavorited, setIsFavorited] = useState(false);
  const [favoriteLoading, setFavoriteLoading] = useState(false);
  const [expandedDimensions, setExpandedDimensions] = useState<Record<string, boolean>>({});

  const { user } = useUser();

  const toggleDimension = (key: string) => {
    setExpandedDimensions(prev => ({ ...prev, [key]: !prev[key] }));
  };

  const getHoursAgo = () => {
    const publishedDate = new Date(paper.published);
    const updatedDate = new Date(paper.updated);
    const latestDate = updatedDate > publishedDate ? updatedDate : publishedDate;
    const now = new Date();
    const diffHours = Math.floor((now.getTime() - latestDate.getTime()) / (1000 * 60 * 60));
    return diffHours;
  };

  const isNew = () => {
    return getHoursAgo() <= 6;
  };

  const formatTimeAgo = () => {
    const hours = getHoursAgo();
    if (hours < 1) return '刚刚';
    if (hours < 24) return `${hours}小时前`;
    const days = Math.floor(hours / 24);
    if (days < 7) return `${days}天前`;
    return new Date(paper.published).toLocaleDateString('zh-CN');
  };

  const handleSummaryClick = async () => {
    if (showSummary) {
      setShowSummary(false);
      return;
    }

    if (summary) {
      setShowSummary(true);
      return;
    }

    setLoadingSummary(true);
    setSummaryError('');

    try {
      const result = await apiClient.summarize({
        title: paper.title,
        abstract: paper.summary,
      });
      setSummary(result.summary_zh);
      setShowSummary(true);
    } catch (error: any) {
      setSummaryError(error.message || '生成摘要失败');
    } finally {
      setLoadingSummary(false);
    }
  };

  const handleFavorite = async () => {
    if (!user) {
      // Redirect to login if not logged in
      sessionStorage.setItem('redirectAfterLogin', '/papers');
      window.location.href = '/login';
      return;
    }

    setFavoriteLoading(true);

    try {
      if (isFavorited) {
        // Remove from favorites
        await apiClient.removeFavorite(paper.arxiv_id);
        setIsFavorited(false);
      } else {
        // Add to favorites
        await apiClient.addFavorite({
          arxiv_id: paper.arxiv_id,
          title: paper.title,
          authors: paper.authors,
          abstract: paper.summary,
          categories: paper.categories,
        });
        setIsFavorited(true);
      }
    } catch (err: any) {
      console.error('Error toggling favorite:', err);
      alert(err.message || '收藏操作失败');
    } finally {
      setFavoriteLoading(false);
    }
  };

  return (
    <div className="group bg-white dark:bg-gray-800 rounded-2xl shadow-md hover:shadow-2xl hover:-translate-y-2 hover:scale-[1.02] transition-all duration-500 p-7 border-2 border-gray-100 dark:border-gray-700 hover:border-blue-400 dark:hover:border-blue-500 relative overflow-hidden">
      {/* 顶部装饰线 */}
      <div className="absolute top-0 left-0 right-0 h-1 bg-gradient-to-r from-blue-500 via-purple-500 to-pink-500 opacity-0 group-hover:opacity-100 transition-opacity duration-300"></div>

      {/* 背景装饰效果 - 增强版 */}
      <div className="absolute top-0 right-0 w-40 h-40 bg-gradient-to-br from-blue-200/40 to-purple-200/40 dark:from-blue-900/20 dark:to-purple-900/20 rounded-full blur-3xl -z-10 group-hover:scale-150 group-hover:opacity-75 transition-all duration-700"></div>
      <div className="absolute bottom-0 left-0 w-32 h-32 bg-gradient-to-tr from-pink-200/40 to-orange-200/40 dark:from-pink-900/20 dark:to-orange-900/20 rounded-full blur-3xl -z-10 group-hover:scale-150 group-hover:opacity-75 transition-all duration-700"></div>
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-48 h-48 bg-gradient-to-br from-indigo-100/30 to-violet-100/30 dark:from-indigo-900/10 dark:to-violet-900/10 rounded-full blur-3xl -z-10 opacity-0 group-hover:opacity-100 transition-opacity duration-700"></div>

      {/* Header */}
      <div className="flex items-start justify-between gap-4 mb-4">
        <h3 className="text-xl font-bold text-gray-900 dark:text-gray-100 leading-tight flex-1 group-hover:text-blue-600 dark:group-hover:text-blue-400 transition-colors">
          <a
            href={paper.link}
            target="_blank"
            rel="noopener noreferrer"
            className="hover:underline decoration-2 decoration-blue-500/50 underline-offset-2"
          >
            {paper.title}
          </a>
        </h3>
        {isNew() && (
          <span className="shrink-0 px-3 py-1.5 bg-gradient-to-r from-green-500 to-emerald-500 text-white text-xs font-bold rounded-full shadow-lg shadow-green-500/30 animate-pulse">
            NEW
          </span>
        )}
      </div>

      {/* Categories & Time */}
      <div className="flex items-center gap-2 mb-4 flex-wrap">
        <span className="px-3 py-1.5 bg-gradient-to-r from-blue-500 to-indigo-500 text-white text-xs font-semibold rounded-full shadow-sm">
          {paper.primary_category}
        </span>
        {paper.categories.slice(0, 2).map((cat) => (
          <span
            key={cat}
            className="px-3 py-1.5 bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300 text-xs font-medium rounded-full border border-gray-200 dark:border-gray-600"
          >
            {cat}
          </span>
        ))}
        <div className="flex items-center gap-1.5 text-xs text-gray-500 dark:text-gray-400 ml-auto px-2 py-1 bg-gray-50 dark:bg-gray-700/50 rounded-full">
          <Clock className="w-3.5 h-3.5" />
          <span className="font-medium">{formatTimeAgo()}</span>
        </div>
      </div>

      {/* Authors */}
      <div className="flex items-start gap-2 mb-4 p-3 bg-gradient-to-r from-gray-50 to-transparent dark:from-gray-700/50 dark:to-transparent rounded-lg border-l-4 border-blue-500">
        <span className="text-xs font-bold text-blue-600 dark:text-blue-400 uppercase tracking-wide shrink-0">作者</span>
        <p className="text-sm text-gray-700 dark:text-gray-300 font-medium">
          {paper.authors.slice(0, 3).join(', ')}
          {paper.authors.length > 3 && (
            <span className="ml-1 px-2 py-0.5 bg-blue-100 dark:bg-blue-900/30 text-blue-700 dark:text-blue-400 text-xs rounded-full">
              +{paper.authors.length - 3}
            </span>
          )}
        </p>
      </div>

      {/* Abstract */}
      <div className="mb-5 p-4 bg-gray-50 dark:bg-gray-700/30 rounded-xl border border-gray-200 dark:border-gray-600">
        <p className="text-sm text-gray-700 dark:text-gray-300 line-clamp-3 leading-relaxed">
          {paper.summary}
        </p>
      </div>

      {/* Chinese Summary - Show directly if available */}
      {paper.chinese_summary && (
        <div className="mb-4 p-4 bg-purple-50 dark:bg-purple-900/20 border-2 border-purple-200 dark:border-purple-800 rounded-xl">
          <div className="flex items-center gap-2 mb-2">
            <span className="text-xs font-semibold text-purple-700 dark:text-purple-400">📝 中文总结</span>
          </div>
          <p className="text-sm text-gray-700 dark:text-gray-300 leading-relaxed whitespace-pre-wrap">
            {paper.chinese_summary}
          </p>
        </div>
      )}

      {/* On-demand Chinese Summary (if not already available) */}
      {!paper.chinese_summary && showSummary && summary && (
        <div className="mb-4 p-4 bg-purple-50 dark:bg-purple-900/20 border-2 border-purple-200 dark:border-purple-800 rounded-xl">
          <div className="flex items-center gap-2 mb-2">
            <span className="text-xs font-semibold text-purple-700 dark:text-purple-400">📝 中文总结</span>
          </div>
          <p className="text-sm text-gray-700 dark:text-gray-300 leading-relaxed whitespace-pre-wrap">
            {summary}
          </p>
        </div>
      )}

      {summaryError && (
        <div className="mb-4 p-3 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg">
          <p className="text-sm text-red-600 dark:text-red-400">{summaryError}</p>
        </div>
      )}

      {/* Score Display (if scored) */}
      {score && score.scores && (
        <div className="mb-4 p-5 bg-gradient-to-br from-blue-50 via-indigo-50 to-purple-50 dark:from-blue-900/30 dark:via-indigo-900/30 dark:to-purple-900/30 border-2 border-blue-300 dark:border-blue-700 rounded-2xl shadow-lg hover:shadow-xl transition-all duration-300 relative overflow-hidden">
          {/* 背景闪光效果 */}
          <div className="absolute top-0 right-0 w-40 h-40 bg-gradient-to-br from-white/40 to-transparent dark:from-white/10 rounded-full blur-2xl animate-pulse"></div>

          <div className="flex items-center justify-between mb-3 relative">
            <div>
              <div className="flex items-center gap-2 mb-2">
                <span className="text-xs font-bold text-blue-700 dark:text-blue-300 uppercase tracking-wider">📊 综合评分</span>
              </div>
              <div className="flex items-baseline gap-2">
                <span className="text-4xl font-black bg-gradient-to-r from-blue-600 via-indigo-600 to-purple-600 dark:from-blue-400 dark:via-indigo-400 dark:to-purple-400 bg-clip-text text-transparent animate-gradient">
                  {score.weighted_total?.toFixed(1) || '0.0'}
                </span>
                <span className="text-lg text-gray-500 dark:text-gray-400 font-semibold">/100</span>
              </div>
            </div>
            <div className="text-right">
              <div className="text-xs text-gray-500 dark:text-gray-400 mb-1">推荐</div>
              <span className={`inline-block px-3 py-1 rounded-full text-sm font-semibold ${
                score.scores.recommendation === 'accept' ? 'bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-400' :
                (score.scores.recommendation === 'weak-accept' || score.scores.recommendation === 'weak_accept') ? 'bg-blue-100 dark:bg-blue-900/30 text-blue-700 dark:text-blue-400' :
                score.scores.recommendation === 'borderline' ? 'bg-yellow-100 dark:bg-yellow-900/30 text-yellow-700 dark:text-yellow-400' :
                'bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-400'
              }`}>
                {score.scores.recommendation === 'accept' ? '接受' :
                 (score.scores.recommendation === 'weak-accept' || score.scores.recommendation === 'weak_accept') ? '弱接受' :
                 score.scores.recommendation === 'borderline' ? '边缘' : '拒绝'}
              </span>
            </div>
          </div>

          {/* Dimensions Chart */}
          {score.scores.scores && (
            <div className="pt-3 border-t border-blue-200 dark:border-blue-800">
              <ScoreDimensionChart scores={score.scores.scores} size="small" />
            </div>
          )}
        </div>
      )}

      {/* Actions */}
      <div className="flex items-center gap-3 flex-wrap pt-2 border-t border-gray-100 dark:border-gray-700">
        {/* Only show Chinese summary button if not already available */}
        {!paper.chinese_summary && (
          <button
            onClick={handleSummaryClick}
            disabled={loadingSummary}
            className="flex items-center gap-2 px-5 py-2.5 bg-gradient-to-r from-purple-600 to-purple-700 text-white rounded-xl hover:from-purple-700 hover:to-purple-800 hover:shadow-lg hover:shadow-purple-500/30 transition-all text-sm font-semibold disabled:opacity-50 disabled:cursor-not-allowed transform hover:scale-105 active:scale-95"
          >
            {loadingSummary ? (
              <span className="inline-block w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
            ) : null}
            {loadingSummary
              ? '生成中...'
              : showSummary
              ? '隐藏总结'
              : '中文总结'}
          </button>
        )}

        {score ? (
          <button
            type="button"
            onClick={(e) => {
              e.preventDefault();
              e.stopPropagation();
              onViewScore?.(paper.arxiv_id);
            }}
            className="flex items-center gap-2 px-5 py-2.5 bg-gradient-to-r from-blue-600 to-indigo-600 text-white rounded-xl hover:from-blue-700 hover:to-indigo-700 hover:shadow-lg hover:shadow-blue-500/30 transition-all text-sm font-semibold transform hover:scale-105 active:scale-95"
          >
            查看详细评分
          </button>
        ) : (
          <button
            type="button"
            onClick={(e) => {
              e.preventDefault();
              e.stopPropagation();
              onScore(paper.arxiv_id);
            }}
            disabled={isScoring}
            className="flex items-center gap-2 px-5 py-2.5 bg-gradient-to-r from-blue-600 to-indigo-600 text-white rounded-xl hover:from-blue-700 hover:to-indigo-700 hover:shadow-lg hover:shadow-blue-500/30 transition-all text-sm font-semibold disabled:opacity-50 disabled:cursor-not-allowed transform hover:scale-105 active:scale-95"
          >
            {isScoring && (
              <span className="inline-block w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
            )}
            {isScoring ? '评分中...' : '开始评分'}
          </button>
        )}

        <a
          href={paper.pdf_url}
          target="_blank"
          rel="noopener noreferrer"
          className="flex items-center gap-2 px-5 py-2.5 bg-white dark:bg-gray-700 border-2 border-gray-300 dark:border-gray-600 text-gray-700 dark:text-gray-300 rounded-xl hover:bg-gray-50 dark:hover:bg-gray-600 hover:border-gray-400 dark:hover:border-gray-500 hover:shadow-md transition-all text-sm font-semibold transform hover:scale-105 active:scale-95"
        >
          <ExternalLink className="w-4 h-4" />
          查看PDF
        </a>

        <button
          onClick={handleFavorite}
          disabled={favoriteLoading}
          className={`flex items-center gap-2 px-5 py-2.5 rounded-xl transition-all text-sm font-semibold transform hover:scale-105 active:scale-95 ${
            isFavorited
              ? 'bg-gradient-to-r from-red-500 to-pink-500 text-white hover:from-red-600 hover:to-pink-600 hover:shadow-lg hover:shadow-red-500/30'
              : 'bg-white dark:bg-gray-700 text-gray-700 dark:text-gray-300 border-2 border-gray-300 dark:border-gray-600 hover:bg-gray-50 dark:hover:bg-gray-600 hover:border-gray-400 dark:hover:border-gray-500 hover:shadow-md'
          } ${favoriteLoading ? 'opacity-50 cursor-not-allowed' : ''}`}
        >
          {favoriteLoading ? (
            <span className="inline-block w-4 h-4 border-2 border-current border-t-transparent rounded-full animate-spin" />
          ) : (
            <Heart className={`w-4 h-4 ${isFavorited ? 'fill-current' : ''}`} />
          )}
          {isFavorited ? '已收藏' : '收藏'}
        </button>
      </div>
    </div>
  );
}
