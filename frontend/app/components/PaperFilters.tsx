'use client';

import { Search } from 'lucide-react';

interface PaperFiltersProps {
  selectedCategories: string[];
  onCategoriesChange: (categories: string[]) => void;
  dateRange: string;
  onDateRangeChange: (range: string) => void;
  searchQuery: string;
  onSearchChange: (query: string) => void;
  preferScored: boolean;
  onPreferScoredChange: (prefer: boolean) => void;
}

const CATEGORY_OPTIONS = [
  { value: 'cs.AI', label: 'AI' },
  { value: 'cs.LG', label: 'ML' },
  { value: 'cs.CL', label: 'NLP' },
  { value: 'cs.CV', label: 'Vision' },
  { value: 'cs.RO', label: 'Robotics' },
  { value: 'cs.NE', label: 'Neural' },
];

const DATE_RANGES = [
  { value: 'today', label: '今天' },
  { value: '3d', label: '最近3天' },
  { value: '7d', label: '最近7天' },
];

export default function PaperFilters({
  selectedCategories,
  onCategoriesChange,
  dateRange,
  onDateRangeChange,
  searchQuery,
  onSearchChange,
  preferScored,
  onPreferScoredChange,
}: PaperFiltersProps) {
  const handleCategoryToggle = (category: string) => {
    if (selectedCategories.includes(category)) {
      onCategoriesChange(selectedCategories.filter((c) => c !== category));
    } else {
      onCategoriesChange([...selectedCategories, category]);
    }
  };

  return (
    <div className="w-[280px] shrink-0 sticky top-20 self-start space-y-6">
      <div className="bg-white dark:bg-gray-800 rounded-2xl shadow-md border border-gray-200 dark:border-gray-700 p-6">
        <h2 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-4">
          筛选条件
        </h2>

        {/* Categories */}
        <div className="mb-6">
          <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-3">
            分类
          </label>
          <div className="flex flex-wrap gap-2">
            {CATEGORY_OPTIONS.map((option) => (
              <button
                key={option.value}
                onClick={() => handleCategoryToggle(option.value)}
                className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-all ${
                  selectedCategories.includes(option.value)
                    ? 'bg-blue-600 text-white shadow-md'
                    : 'bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-600'
                }`}
              >
                {option.label}
              </button>
            ))}
          </div>
          {selectedCategories.length > 0 && (
            <button
              onClick={() => onCategoriesChange([])}
              className="mt-2 text-sm text-blue-600 dark:text-blue-400 hover:underline"
            >
              清除全部
            </button>
          )}
        </div>

        {/* Date Range */}
        <div className="mb-6">
          <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-3">
            时间范围
          </label>
          <div className="space-y-2">
            {DATE_RANGES.map((range) => (
              <button
                key={range.value}
                onClick={() => onDateRangeChange(range.value)}
                className={`w-full px-4 py-2 rounded-lg text-sm font-medium text-left transition-colors ${
                  dateRange === range.value
                    ? 'bg-blue-600 text-white'
                    : 'bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-600'
                }`}
              >
                {range.label}
              </button>
            ))}
          </div>
        </div>

        {/* Search */}
        <div className="mb-6">
          <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-3">
            搜索
          </label>
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
            <input
              type="text"
              placeholder="标题、摘要或作者..."
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              className="w-full pl-10 pr-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 placeholder-gray-400 dark:placeholder-gray-500"
            />
          </div>
        </div>

        {/* Prefer Scored */}
        <div>
          <label className="flex items-center gap-3 cursor-pointer">
            <input
              type="checkbox"
              checked={preferScored}
              onChange={(e) => onPreferScoredChange(e.target.checked)}
              className="w-4 h-4 rounded accent-blue-600"
            />
            <span className="text-sm font-medium text-gray-700 dark:text-gray-300">
              优先显示已评分
            </span>
          </label>
        </div>
      </div>
    </div>
  );
}
