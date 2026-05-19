'use client';

import { useState } from 'react';
import useSWR from 'swr';
import Link from 'next/link';
import { Bookmark, Heart, Sparkles, Trash2, ArrowLeft } from 'lucide-react';
import { apiClient, Paper, PaperScore } from '../api/client';
import PaperCard from '../components/PaperCard';
import { useUser } from '../stores/user';

export default function FavoritesPage() {
  const { user, isAuthenticated } = useUser();
  const [selectedTab, setSelectedTab] = useState<'favorites' | 'voted'>('favorites');
  const [scoreCache, setScoreCache] = useState<Record<string, PaperScore>>({});
  const [scoringPaperId, setScoringPaperId] = useState<string | null>(null);

  // Fetch favorites
  const {
    data: favoritesData,
    error: favoritesError,
    isLoading: favoritesLoading,
    mutate: refetchFavorites,
  } = useSWR(
    isAuthenticated ? 'favorites' : null,
    () => apiClient.getFavorites()
  );

  const favorites = favoritesData?.favorites?.map((fav: any) => ({
    arxiv_id: fav.arxiv_id,
    title: fav.title,
    authors: fav.authors,
    summary: fav.abstract,
    primary_category: fav.categories?.[0] || '',
    categories: fav.categories || [],
    pdf_url: `https://arxiv.org/pdf/${fav.arxiv_id}`,
    link: `https://arxiv.org/abs/${fav.arxiv_id}`,
    published: new Date().toISOString(),
    updated: new Date().toISOString(),
  })) || [];

  // Fetch voted papers
  const {
    data: voted,
    error: votedError,
    isLoading: votedLoading,
  } = useSWR(
    isAuthenticated ? 'voted' : null,
    () => apiClient.getVotedPapers()
  );

  const handleScorePaper = async (arxivId: string) => {
    // Check cache first
    if (scoreCache[arxivId]) {
      return;
    }

    setScoringPaperId(arxivId);

    try {
      const score = await apiClient.scorePaper({
        paper_id: arxivId,
        weights: {
          novelty: 0.25,
          technical_depth: 0.25,
          empirical_rigor: 0.20,
          clarity: 0.15,
          relevance: 0.15,
        },
      });
      setScoreCache((prev) => ({ ...prev, [arxivId]: score }));
    } catch (error) {
      console.error('论文评分失败:', error);
      alert('评分失败，请稍后重试');
    } finally {
      setScoringPaperId(null);
    }
  };

  const handleRemoveFavorite = async (paperId: string) => {
    if (!confirm('确定要取消收藏吗？')) return;

    try {
      await apiClient.toggleFavorite(paperId);
      refetchFavorites();
    } catch (error) {
      console.error('取消收藏失败:', error);
      alert('操作失败，请稍后重试');
    }
  };

  // Show login prompt if not authenticated
  if (!isAuthenticated) {
    return (
      <div className="min-h-screen bg-gray-50 dark:bg-gray-900 flex items-center justify-center">
        <div className="text-center">
          <Bookmark className="w-16 h-16 text-gray-400 mx-auto mb-4" />
          <h2 className="text-2xl font-bold text-gray-900 dark:text-gray-100 mb-2">
            请先登录
          </h2>
          <p className="text-gray-600 dark:text-gray-400 mb-6">
            登录后可以收藏和管理您喜欢的论文
          </p>
          <Link
            href="/papers"
            className="inline-block px-6 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
          >
            返回论文列表
          </Link>
        </div>
      </div>
    );
  }

  const currentData = selectedTab === 'favorites' ? favorites : voted;
  const isLoading = selectedTab === 'favorites' ? favoritesLoading : votedLoading;
  const error = selectedTab === 'favorites' ? favoritesError : votedError;

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900">
      <div className="container mx-auto px-4 py-8">
        {/* Page Header */}
        <div className="mb-8">
          <h1 className="text-3xl font-bold text-gray-900 dark:text-gray-100 mb-2">
            我的收藏
          </h1>
          <p className="text-gray-600 dark:text-gray-400">
            管理您收藏和点赞的论文
          </p>
        </div>

        {/* Tabs */}
        <div className="mb-6 border-b border-gray-200 dark:border-gray-700">
          <nav className="flex gap-8">
            <button
              onClick={() => setSelectedTab('favorites')}
              className={`pb-4 px-1 border-b-2 font-medium text-sm transition-colors ${
                selectedTab === 'favorites'
                  ? 'border-blue-600 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-300'
              }`}
            >
              <div className="flex items-center gap-2">
                <Bookmark className="w-4 h-4" />
                收藏的论文
                {favorites && (
                  <span className="px-2 py-0.5 bg-gray-100 dark:bg-gray-700 rounded-full text-xs">
                    {favorites.length}
                  </span>
                )}
              </div>
            </button>
            <button
              onClick={() => setSelectedTab('voted')}
              className={`pb-4 px-1 border-b-2 font-medium text-sm transition-colors ${
                selectedTab === 'voted'
                  ? 'border-blue-600 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-300'
              }`}
            >
              <div className="flex items-center gap-2">
                <Heart className="w-4 h-4" />
                点赞的论文
                {voted && (
                  <span className="px-2 py-0.5 bg-gray-100 dark:bg-gray-700 rounded-full text-xs">
                    {voted.length}
                  </span>
                )}
              </div>
            </button>
          </nav>
        </div>

        {/* Loading State */}
        {isLoading && (
          <div className="text-center py-12">
            <div className="inline-block w-8 h-8 border-4 border-blue-600 border-t-transparent rounded-full animate-spin" />
            <p className="mt-4 text-gray-600 dark:text-gray-400">加载中...</p>
          </div>
        )}

        {/* Error State */}
        {error && (
          <div className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg p-4">
            <p className="text-red-800 dark:text-red-400">
              加载失败，请稍后重试
            </p>
          </div>
        )}

        {/* Empty State */}
        {currentData && currentData.length === 0 && !isLoading && (
          <div className="text-center py-16 bg-white dark:bg-gray-800 rounded-2xl shadow-sm border border-gray-200 dark:border-gray-700">
            {selectedTab === 'favorites' ? (
              <>
                <Bookmark className="w-16 h-16 text-gray-400 mx-auto mb-4" />
                <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-2">
                  还没有收藏的论文
                </h3>
                <p className="text-gray-600 dark:text-gray-400 mb-6">
                  浏览论文列表，收藏您感兴趣的论文
                </p>
              </>
            ) : (
              <>
                <Heart className="w-16 h-16 text-gray-400 mx-auto mb-4" />
                <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-2">
                  还没有点赞的论文
                </h3>
                <p className="text-gray-600 dark:text-gray-400 mb-6">
                  为您喜欢的论文点赞
                </p>
              </>
            )}
            <Link
              href="/papers"
              className="inline-block px-6 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
            >
              浏览论文
            </Link>
          </div>
        )}

        {/* Papers Grid */}
        {currentData && currentData.length > 0 && (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {currentData.map((paper: Paper) => (
              <div key={paper.arxiv_id} className="relative group">
                <PaperCard
                  paper={paper}
                  onScore={handleScorePaper}
                  isScoring={scoringPaperId === paper.arxiv_id}
                  score={scoreCache[paper.arxiv_id]}
                  onViewScore={(arxivId) => {
                    // Navigate to paper detail page
                    window.location.href = `/papers/${arxivId}`;
                  }}
                />
                {selectedTab === 'favorites' && (
                  <button
                    onClick={() => handleRemoveFavorite(paper.arxiv_id)}
                    className="absolute top-2 right-2 p-2 bg-white dark:bg-gray-800 text-red-600 rounded-lg shadow-md opacity-0 group-hover:opacity-100 transition-opacity hover:bg-red-50 dark:hover:bg-red-900/20"
                    title="取消收藏"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
