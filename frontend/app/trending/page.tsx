'use client';

import { useState, useEffect } from 'react';
import Link from 'next/link';
import { Sparkles, TrendingUp, Calendar, ArrowLeft, Filter, Upload, Heart } from 'lucide-react';
import { apiClient } from '@/app/api/client';
import { useUser } from '@/app/stores/user';

interface Paper {
  arxiv_id: string;
  title: string;
  authors: string[];
  summary: string;
  primary_category: string;
  categories: string[];
  pdf_url: string;
  link: string;
  published: string;
  updated: string;
}

interface Score {
  id: number;
  arxiv_id: string;
  scores: any;
  weights: Record<string, number>;
  weighted_total: number;
  created_at: string;
}

interface PaperWithScore {
  paper: Paper;
  score: Score;
}

const CATEGORY_OPTIONS = [
  { value: 'cs.AI', label: 'AI' },
  { value: 'cs.LG', label: 'ML' },
  { value: 'cs.CL', label: 'NLP' },
  { value: 'cs.CV', label: 'Vision' },
  { value: 'cs.RO', label: 'Robotics' },
  { value: 'cs.NE', label: 'Neural' },
];

// Skeleton Component
const PaperSkeleton = () => (
  <div className="bg-white rounded-lg shadow-md p-6 border border-gray-100 animate-pulse">
    <div className="flex items-start gap-4">
      <div className="flex-shrink-0 w-12 h-12 bg-gray-200 rounded-full" />
      <div className="flex-grow space-y-3">
        <div className="h-6 bg-gray-200 rounded w-3/4" />
        <div className="flex gap-2">
          <div className="h-6 bg-gray-200 rounded w-20" />
          <div className="h-6 bg-gray-200 rounded w-16" />
        </div>
        <div className="h-4 bg-gray-200 rounded w-full" />
        <div className="h-4 bg-gray-200 rounded w-full" />
        <div className="h-4 bg-gray-200 rounded w-2/3" />
      </div>
    </div>
  </div>
);

export default function TrendingPage() {
  const [trending24h, setTrending24h] = useState<PaperWithScore[]>([]);
  const [top7d, setTop7d] = useState<PaperWithScore[]>([]);
  const [loading24h, setLoading24h] = useState(true);
  const [loading7d, setLoading7d] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedCategories, setSelectedCategories] = useState<string[]>([]);
  const [favoritedPapers, setFavoritedPapers] = useState<Set<string>>(new Set());
  const [favoriteLoading, setFavoriteLoading] = useState<Set<string>>(new Set());

  const { user } = useUser();
  const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://10.176.42.41:2222';

  useEffect(() => {
    fetchTrending24h();
    fetchTop7d();
  }, []);

  const fetchTrending24h = async () => {
    try {
      setLoading24h(true);
      const response = await fetch(`${API_BASE}/api/papers/trending/24h?limit=10`);
      if (!response.ok) throw new Error('Failed to fetch trending papers');
      const data = await response.json();
      setTrending24h(data.papers || []);
    } catch (err: any) {
      console.error('Error fetching trending papers:', err);
      setError(err.message);
    } finally {
      setLoading24h(false);
    }
  };

  const fetchTop7d = async () => {
    try {
      setLoading7d(true);
      const response = await fetch(`${API_BASE}/api/papers/top/7d?limit=10`);
      if (!response.ok) throw new Error('Failed to fetch top papers');
      const data = await response.json();
      setTop7d(data.papers || []);
    } catch (err: any) {
      console.error('Error fetching top papers:', err);
    } finally {
      setLoading7d(false);
    }
  };

  const handleCategoryToggle = (category: string) => {
    setSelectedCategories((prev) =>
      prev.includes(category)
        ? prev.filter((c) => c !== category)
        : [...prev, category]
    );
  };

  const handleFavorite = async (paper: Paper) => {
    if (!user) {
      // Redirect to login if not logged in
      sessionStorage.setItem('redirectAfterLogin', '/trending');
      window.location.href = '/login';
      return;
    }

    const arxivId = paper.arxiv_id;
    const isCurrentlyFavorited = favoritedPapers.has(arxivId);

    // Add to loading set
    setFavoriteLoading(prev => new Set(prev).add(arxivId));

    try {
      if (isCurrentlyFavorited) {
        // Remove from favorites
        await apiClient.removeFavorite(arxivId);
        setFavoritedPapers(prev => {
          const newSet = new Set(prev);
          newSet.delete(arxivId);
          return newSet;
        });
      } else {
        // Add to favorites
        await apiClient.addFavorite({
          arxiv_id: arxivId,
          title: paper.title,
          authors: paper.authors,
          abstract: paper.summary,
          categories: paper.categories,
        });
        setFavoritedPapers(prev => new Set(prev).add(arxivId));
      }
    } catch (err: any) {
      console.error('Error toggling favorite:', err);
      alert(err.message || '收藏操作失败');
    } finally {
      // Remove from loading set
      setFavoriteLoading(prev => {
        const newSet = new Set(prev);
        newSet.delete(arxivId);
        return newSet;
      });
    }
  };

  // Filter papers by selected categories and remove duplicates
  const filterPapers = (papers: PaperWithScore[]) => {
    let filtered = papers;

    // Filter by category
    if (selectedCategories.length > 0) {
      filtered = filtered.filter((item) =>
        item.paper.categories.some((cat) => selectedCategories.includes(cat))
      );
    }

    // Remove duplicates based on arxiv_id
    const seen = new Set<string>();
    const unique = filtered.filter((item) => {
      if (seen.has(item.paper.arxiv_id)) {
        return false;
      }
      seen.add(item.paper.arxiv_id);
      return true;
    });

    return unique;
  };

  const getMedalBadge = (index: number) => {
    const badges = [
      { emoji: '🥇', color: 'from-yellow-400 to-yellow-600', label: 'Gold' },
      { emoji: '🥈', color: 'from-gray-300 to-gray-500', label: 'Silver' },
      { emoji: '🥉', color: 'from-orange-400 to-orange-600', label: 'Bronze' },
    ];

    if (index < 3) {
      return (
        <div className={`w-14 h-14 rounded-full flex items-center justify-center text-3xl bg-gradient-to-br ${badges[index].color} shadow-lg`}>
          {badges[index].emoji}
        </div>
      );
    }

    return (
      <div className="w-14 h-14 rounded-full flex items-center justify-center bg-gradient-to-br from-blue-400 to-blue-600 text-white font-bold text-2xl shadow-lg">
        {index + 1}
      </div>
    );
  };

  const getScoreBadgeColor = (score: number) => {
    if (score >= 80) return 'from-green-500 to-emerald-500';
    if (score >= 70) return 'from-blue-500 to-blue-600';
    if (score >= 60) return 'from-yellow-500 to-yellow-600';
    return 'from-red-500 to-red-600';
  };

  const renderPaperCard = (item: PaperWithScore, index: number) => (
    <div
      key={item.paper.arxiv_id}
      className="bg-white rounded-xl shadow-md hover:shadow-xl transition-all duration-300 p-6 border-2 border-gray-100 hover:border-blue-200"
    >
      <div className="flex items-start gap-5">
        {/* Rank Badge */}
        <div className="flex-shrink-0">
          {getMedalBadge(index)}
        </div>

        {/* Paper Content */}
        <div className="flex-grow">
          {/* Title */}
          <h3 className="text-xl font-bold text-gray-900 mb-3 hover:text-blue-600 transition-colors leading-tight">
            <a href={item.paper.link} target="_blank" rel="noopener noreferrer">
              {item.paper.title}
            </a>
          </h3>

          {/* Score Badge & Category */}
          <div className="flex items-center gap-3 mb-3 flex-wrap">
            <div className={`px-4 py-1.5 bg-gradient-to-r ${getScoreBadgeColor(item.score.weighted_total)} text-white rounded-full text-sm font-bold shadow-md`}>
              ⭐ {item.score.weighted_total.toFixed(1)} / 100
            </div>
            <span className="px-3 py-1 bg-gray-100 text-gray-700 rounded-full text-xs font-medium">
              {item.paper.primary_category}
            </span>
            {item.paper.categories.slice(0, 2).map((cat) => (
              <span key={cat} className="px-3 py-1 bg-blue-50 text-blue-700 rounded-full text-xs font-medium">
                {cat}
              </span>
            ))}
          </div>

          {/* Authors */}
          <p className="text-sm text-gray-600 mb-3">
            <span className="font-semibold">作者：</span> {item.paper.authors.slice(0, 3).join(', ')}
            {item.paper.authors.length > 3 && ` 等 ${item.paper.authors.length} 人`}
          </p>

          {/* Summary */}
          <p className="text-sm text-gray-700 line-clamp-3 mb-4 leading-relaxed">
            {item.paper.summary}
          </p>

          {/* Actions */}
          <div className="flex items-center gap-4">
            <a
              href={item.paper.pdf_url}
              target="_blank"
              rel="noopener noreferrer"
              className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors text-sm font-medium"
            >
              查看 PDF →
            </a>
            <Link
              href={`/score/${item.paper.arxiv_id}`}
              className="px-4 py-2 border-2 border-purple-600 text-purple-600 rounded-lg hover:bg-purple-50 transition-colors text-sm font-medium"
            >
              查看评分详情 →
            </Link>
            <button
              onClick={() => handleFavorite(item.paper)}
              disabled={favoriteLoading.has(item.paper.arxiv_id)}
              className={`px-4 py-2 rounded-lg transition-all text-sm font-medium flex items-center gap-2 ${
                favoritedPapers.has(item.paper.arxiv_id)
                  ? 'bg-red-100 text-red-600 hover:bg-red-200 border-2 border-red-300'
                  : 'bg-gray-100 text-gray-700 hover:bg-gray-200 border-2 border-gray-300'
              } ${favoriteLoading.has(item.paper.arxiv_id) ? 'opacity-50 cursor-not-allowed' : ''}`}
            >
              <Heart
                className={`w-4 h-4 ${favoritedPapers.has(item.paper.arxiv_id) ? 'fill-current' : ''}`}
              />
              {favoritedPapers.has(item.paper.arxiv_id) ? '已收藏' : '收藏'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );

  const filteredTrending = filterPapers(trending24h);
  const filteredTop = filterPapers(top7d);

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 via-white to-purple-50">
      {/* Main Content */}
      <main className="container mx-auto px-4 py-8">
        {/* Page Title */}
        <div className="text-center mb-12">
          <h2 className="text-5xl font-bold text-gray-900 mb-4">热门与高分论文</h2>
          <p className="text-xl text-gray-600">
            发现最具影响力的研究，由 AI 自动评分
          </p>
        </div>

        {/* Category Filters */}
        <div className="mb-12 bg-white rounded-2xl shadow-md p-6 border border-gray-100">
          <div className="flex items-center gap-3 mb-4">
            <Filter className="w-5 h-5 text-gray-700" />
            <h3 className="text-lg font-semibold text-gray-900">按分类筛选</h3>
          </div>
          <div className="flex flex-wrap gap-2">
            {CATEGORY_OPTIONS.map((option) => (
              <button
                key={option.value}
                onClick={() => handleCategoryToggle(option.value)}
                className={`px-4 py-2 rounded-lg text-sm font-medium transition-all ${
                  selectedCategories.includes(option.value)
                    ? 'bg-blue-600 text-white shadow-md scale-105'
                    : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
                }`}
              >
                {option.label}
              </button>
            ))}
            {selectedCategories.length > 0 && (
              <button
                onClick={() => setSelectedCategories([])}
                className="px-4 py-2 rounded-lg text-sm font-medium bg-red-100 text-red-700 hover:bg-red-200 transition-colors"
              >
                清除筛选
              </button>
            )}
          </div>
        </div>

        {/* 24h Trending Section */}
        <section className="mb-16">
          <div className="flex items-center gap-3 mb-6">
            <div className="w-14 h-14 bg-orange-100 rounded-2xl flex items-center justify-center shadow-md">
              <TrendingUp className="w-7 h-7 text-orange-600" />
            </div>
            <div>
              <h3 className="text-3xl font-bold text-gray-900">近24小时热门</h3>
              <p className="text-gray-600">过去一天最热门的论文</p>
            </div>
          </div>

          {loading24h ? (
            <div className="space-y-4">
              {[...Array(3)].map((_, i) => (
                <PaperSkeleton key={i} />
              ))}
            </div>
          ) : error ? (
            <div className="bg-red-50 border-2 border-red-200 rounded-xl p-6 text-center">
              <p className="text-red-800 font-medium">加载热门论文失败，请重试。</p>
            </div>
          ) : filteredTrending.length > 0 ? (
            <div className="space-y-5">
              {filteredTrending.map((item, index) => renderPaperCard(item, index))}
            </div>
          ) : (
            <div className="text-center py-16 bg-white rounded-2xl shadow-md border border-gray-200">
              <p className="text-gray-600 text-lg">
                {selectedCategories.length > 0
                  ? '没有符合所选分类的论文。'
                  : '暂无热门论文，请稍后再来！'}
              </p>
            </div>
          )}
        </section>

        {/* 7d Top Papers Section */}
        <section>
          <div className="flex items-center gap-3 mb-6">
            <div className="w-14 h-14 bg-purple-100 rounded-2xl flex items-center justify-center shadow-md">
              <Calendar className="w-7 h-7 text-purple-600" />
            </div>
            <div>
              <h3 className="text-3xl font-bold text-gray-900">本周高分论文</h3>
              <p className="text-gray-600">过去7天评分最高的论文</p>
            </div>
          </div>

          {loading7d ? (
            <div className="space-y-4">
              {[...Array(3)].map((_, i) => (
                <PaperSkeleton key={i} />
              ))}
            </div>
          ) : filteredTop.length > 0 ? (
            <div className="space-y-5">
              {filteredTop.map((item, index) => renderPaperCard(item, index))}
            </div>
          ) : (
            <div className="text-center py-16 bg-white rounded-2xl shadow-md border border-gray-200">
              <p className="text-gray-600 text-lg">
                {selectedCategories.length > 0
                  ? '没有符合所选分类的论文。'
                  : '暂无高分论文，请稍后再来！'}
              </p>
            </div>
          )}
        </section>
      </main>

      {/* Footer */}
      <footer className="container mx-auto px-4 py-8 mt-20 border-t border-gray-200">
        <div className="text-center text-gray-600 text-sm">
          <p className="font-medium">论文每2小时使用 GLM-4 自动评分</p>
          <p className="mt-2">技术支持：GLM-4 和 arXiv API</p>
        </div>
      </footer>
    </div>
  );
}
