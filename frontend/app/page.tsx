'use client';

import Link from 'next/link';
import { FileText, TrendingUp, Sparkles, Upload, PenTool, ArrowRight, Star, Brain, Zap, Search, BookOpen } from 'lucide-react';
import { PageHeader } from './components/Header';
import { useEffect, useState } from 'react';

export default function HomePage() {
  const [showContent, setShowContent] = useState(false);

  useEffect(() => {
    // 触发动画
    const timer = setTimeout(() => {
      setShowContent(true);
    }, 100);
    return () => clearTimeout(timer);
  }, []);

  return (
    <div className="main-layout">
      {/* Hero Section with Enhanced Animation */}
      <section className="relative overflow-hidden min-h-[90vh] flex items-center">
        {/* Background gradient with animation */}
        <div className="absolute inset-0 bg-gradient-to-br from-primary/5 via-background to-purple-500/5" />

        {/* Animated gradient orbs - More Dynamic */}
        <div className="absolute top-20 left-10 w-96 h-96 bg-gradient-to-br from-blue-400/30 to-purple-400/30 rounded-full blur-3xl animate-float opacity-0 animate-fade-in" style={{ animationDelay: '0s', animationDuration: '6s' }} />
        <div className="absolute bottom-20 right-10 w-[500px] h-[500px] bg-gradient-to-br from-purple-400/30 to-pink-400/30 rounded-full blur-3xl animate-float opacity-0 animate-fade-in" style={{ animationDelay: '0.5s', animationDuration: '8s' }} />
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-gradient-to-br from-indigo-400/20 to-blue-400/20 rounded-full blur-3xl animate-pulse opacity-0 animate-fade-in" style={{ animationDelay: '1s', animationDuration: '4s' }} />

        <div className="relative container py-16 lg:py-24 w-full">
          <div className="max-w-5xl mx-auto text-center">
            {/* Logo/Icon Animation with Word Cloud */}
            <div className={`mb-8 transform transition-all duration-1000 relative ${showContent ? 'opacity-100 translate-y-0 scale-100' : 'opacity-0 -translate-y-10 scale-50'}`}>
              {/* Enhanced Floating Word Cloud - Randomly distributed around center */}
              <div className="absolute -inset-40 pointer-events-none overflow-visible">
                {/* Top-Left Cluster */}
                <div className={`absolute top-0 left-[15%] transition-all duration-1000 delay-200 ${showContent ? 'opacity-50 scale-100' : 'opacity-0 scale-75'}`}>
                  <span className="relative inline-block">
                    <span className="absolute inset-0 blur-2xl bg-gradient-to-r from-purple-500 to-pink-500 opacity-30 animate-pulse" style={{ animationDuration: '3s' }} />
                    <span className="relative font-bold text-4xl bg-gradient-to-r from-purple-500 via-pink-500 to-purple-600 bg-clip-text text-transparent drop-shadow-lg" style={{ animation: 'float 7s ease-in-out infinite' }}>
                      arXiv
                    </span>
                  </span>
                </div>

                <div className={`absolute top-[10%] left-[5%] transition-all duration-1000 delay-400 ${showContent ? 'opacity-40 scale-100' : 'opacity-0 scale-75'}`}>
                  <span className="relative inline-block">
                    <span className="absolute inset-0 blur-xl bg-gradient-to-r from-blue-500 to-indigo-500 opacity-25" style={{ animation: 'float 6s ease-in-out infinite 0.5s' }} />
                    <span className="relative font-bold text-xl bg-gradient-to-r from-blue-500 to-indigo-600 bg-clip-text text-transparent drop-shadow" style={{ animation: 'float 6s ease-in-out infinite 0.5s' }}>
                      论文助手
                    </span>
                  </span>
                </div>

                {/* Top-Right Cluster */}
                <div className={`absolute top-[5%] right-[10%] transition-all duration-1000 delay-300 ${showContent ? 'opacity-45 scale-100' : 'opacity-0 scale-75'}`}>
                  <span className="relative inline-block">
                    <span className="absolute inset-0 blur-xl bg-gradient-to-r from-pink-500 to-red-400 opacity-25" style={{ animation: 'float 8s ease-in-out infinite 1.5s' }} />
                    <span className="relative font-bold text-3xl bg-gradient-to-r from-pink-500 to-rose-600 bg-clip-text text-transparent drop-shadow-lg" style={{ animation: 'float 8s ease-in-out infinite 1.5s' }}>
                      AI辅助
                    </span>
                  </span>
                </div>

                <div className={`absolute top-[15%] right-[20%] transition-all duration-1000 delay-500 ${showContent ? 'opacity-35 scale-100' : 'opacity-0 scale-75'}`}>
                  <span className="relative inline-block">
                    <span className="absolute inset-0 blur-lg bg-indigo-400 opacity-20" style={{ animation: 'float 5s ease-in-out infinite 0.8s' }} />
                    <span className="relative font-medium text-base bg-gradient-to-r from-indigo-400 to-blue-500 bg-clip-text text-transparent drop-shadow" style={{ animation: 'float 5s ease-in-out infinite 0.8s' }}>
                      智能评分
                    </span>
                  </span>
                </div>

                {/* Left-Middle Cluster */}
                <div className={`absolute top-[40%] left-0 transition-all duration-1000 delay-600 ${showContent ? 'opacity-50 scale-100' : 'opacity-0 scale-75'}`}>
                  <span className="relative inline-block">
                    <span className="absolute inset-0 blur-2xl bg-gradient-to-r from-purple-400 to-indigo-500 opacity-30 animate-pulse" style={{ animationDuration: '4s' }} />
                    <span className="relative font-bold text-3xl bg-gradient-to-r from-purple-400 via-indigo-500 to-purple-600 bg-clip-text text-transparent drop-shadow-lg" style={{ animation: 'float 7.5s ease-in-out infinite 0.8s' }}>
                      GLM-4
                    </span>
                  </span>
                </div>

                <div className={`absolute top-[50%] left-[10%] transition-all duration-1000 delay-800 ${showContent ? 'opacity-30 scale-100' : 'opacity-0 scale-75'}`}>
                  <span className="relative inline-block">
                    <span className="absolute inset-0 blur-lg bg-green-400 opacity-20" style={{ animation: 'float 5.5s ease-in-out infinite 1.2s' }} />
                    <span className="relative font-medium text-lg bg-gradient-to-r from-green-400 to-emerald-500 bg-clip-text text-transparent drop-shadow" style={{ animation: 'float 5.5s ease-in-out infinite 1.2s' }}>
                      论文分析
                    </span>
                  </span>
                </div>

                {/* Right-Middle Cluster */}
                <div className={`absolute top-[45%] right-[5%] transition-all duration-1000 delay-700 ${showContent ? 'opacity-40 scale-100' : 'opacity-0 scale-75'}`}>
                  <span className="relative inline-block">
                    <span className="absolute inset-0 blur-xl bg-gradient-to-r from-indigo-400 to-purple-500 opacity-25" style={{ animation: 'float 6.8s ease-in-out infinite 1.8s' }} />
                    <span className="relative font-bold text-2xl bg-gradient-to-r from-indigo-400 to-purple-600 bg-clip-text text-transparent drop-shadow-lg" style={{ animation: 'float 6.8s ease-in-out infinite 1.8s' }}>
                      机器学习
                    </span>
                  </span>
                </div>

                <div className={`absolute top-[35%] right-[15%] transition-all duration-1000 delay-900 ${showContent ? 'opacity-35 scale-100' : 'opacity-0 scale-75'}`}>
                  <span className="relative inline-block">
                    <span className="absolute inset-0 blur-lg bg-blue-400 opacity-20" style={{ animation: 'float 6.5s ease-in-out infinite 2s' }} />
                    <span className="relative font-medium text-lg bg-gradient-to-r from-blue-400 to-cyan-500 bg-clip-text text-transparent drop-shadow" style={{ animation: 'float 6.5s ease-in-out infinite 2s' }}>
                      学术研究
                    </span>
                  </span>
                </div>

                {/* Bottom-Left Cluster */}
                <div className={`absolute bottom-[10%] left-[8%] transition-all duration-1000 delay-1000 ${showContent ? 'opacity-30 scale-100' : 'opacity-0 scale-75'}`}>
                  <span className="relative inline-block">
                    <span className="absolute inset-0 blur-lg bg-blue-300 opacity-20" style={{ animation: 'float 7.2s ease-in-out infinite 0.3s' }} />
                    <span className="relative font-medium text-xl bg-gradient-to-r from-blue-300 to-sky-500 bg-clip-text text-transparent drop-shadow" style={{ animation: 'float 7.2s ease-in-out infinite 0.3s' }}>
                      深度学习
                    </span>
                  </span>
                </div>

                <div className={`absolute bottom-[5%] left-[20%] transition-all duration-1000 delay-1100 ${showContent ? 'opacity-25 scale-100' : 'opacity-0 scale-75'}`}>
                  <span className="relative inline-block">
                    <span className="absolute inset-0 blur-md bg-pink-300 opacity-15" style={{ animation: 'float 6.3s ease-in-out infinite 2.5s' }} />
                    <span className="relative font-light text-sm bg-gradient-to-r from-pink-300 to-rose-400 bg-clip-text text-transparent drop-shadow" style={{ animation: 'float 6.3s ease-in-out infinite 2.5s' }}>
                      自然语言处理
                    </span>
                  </span>
                </div>

                {/* Bottom-Right Cluster */}
                <div className={`absolute bottom-[15%] right-[12%] transition-all duration-1000 delay-1200 ${showContent ? 'opacity-35 scale-100' : 'opacity-0 scale-75'}`}>
                  <span className="relative inline-block">
                    <span className="absolute inset-0 blur-lg bg-purple-300 opacity-20" style={{ animation: 'float 8.5s ease-in-out infinite 1s' }} />
                    <span className="relative font-medium text-lg bg-gradient-to-r from-purple-300 to-violet-500 bg-clip-text text-transparent drop-shadow" style={{ animation: 'float 8.5s ease-in-out infinite 1s' }}>
                      计算机视觉
                    </span>
                  </span>
                </div>

                <div className={`absolute bottom-0 right-[20%] transition-all duration-1000 delay-1300 ${showContent ? 'opacity-40 scale-100' : 'opacity-0 scale-75'}`}>
                  <span className="relative inline-block">
                    <span className="absolute inset-0 blur-xl bg-gradient-to-r from-green-400 to-teal-500 opacity-25 animate-pulse" style={{ animationDuration: '3.5s' }} />
                    <span className="relative font-bold text-2xl bg-gradient-to-r from-green-400 to-teal-600 bg-clip-text text-transparent drop-shadow-lg" style={{ animation: 'float 5.8s ease-in-out infinite 2.2s' }}>
                      前沿技术
                    </span>
                  </span>
                </div>
              </div>

              {/* Logo - Center with Higher Z-index */}
              <div className="relative inline-block z-10">
                <div className="absolute inset-0 bg-gradient-to-r from-blue-600 via-purple-600 to-pink-600 rounded-3xl blur-2xl opacity-40 animate-pulse" />
                <div className="relative bg-gradient-to-br from-blue-500 to-purple-600 p-6 rounded-3xl shadow-2xl">
                  <Brain className="w-16 h-16 text-white animate-float" />
                </div>
              </div>
            </div>

            {/* Title with Staggered Animation */}
            <div className={`transform transition-all duration-1000 delay-200 ${showContent ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-10'}`}>
              <h1 className="text-5xl lg:text-7xl font-bold text-foreground mb-6 text-balance leading-tight">
                AI 驱动的
                <br />
                <span className="bg-clip-text text-transparent bg-gradient-to-r from-blue-600 via-indigo-600 to-purple-600 dark:from-blue-400 dark:via-indigo-400 dark:to-purple-400 animate-gradient">
                  学术研究平台
                </span>
              </h1>
            </div>

            {/* Subtitle Animation */}
            <div className={`transform transition-all duration-1000 delay-400 ${showContent ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-10'}`}>
              <p className="text-xl lg:text-2xl text-muted-foreground mb-12 max-w-3xl mx-auto text-pretty leading-relaxed">
                使用 GLM-4 智能评分系统，深度分析 arXiv 最新论文
                <br className="hidden sm:block" />
                助您快速发现最有价值的研究成果
              </p>
            </div>

            {/* Action Cards with Staggered Float-in Animation */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6 max-w-5xl mx-auto mb-12">
              {/* Browse Papers Card */}
              <Link
                href="/papers"
                className={`group relative overflow-hidden rounded-2xl bg-gradient-to-br from-blue-500/10 to-indigo-500/10 border-2 border-blue-500/20 hover:border-blue-500/40 p-8 transition-all duration-500 hover:scale-105 hover:shadow-2xl hover:-translate-y-2 transform ${showContent ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-20'}`}
                style={{ transitionDelay: '600ms' }}
              >
                {/* Shine effect */}
                <div className="absolute inset-0 bg-gradient-to-r from-transparent via-white/10 to-transparent -translate-x-full group-hover:translate-x-full transition-transform duration-1000" />

                <div className="relative z-10">
                  <div className="w-16 h-16 bg-gradient-to-br from-blue-500 to-indigo-600 rounded-2xl flex items-center justify-center mb-4 mx-auto group-hover:scale-110 group-hover:rotate-6 transition-all duration-300 shadow-lg">
                    <Search className="w-8 h-8 text-white" />
                  </div>
                  <h3 className="text-xl font-bold text-foreground mb-2">浏览论文</h3>
                  <p className="text-sm text-muted-foreground mb-4">
                    探索 arXiv 最新论文，AI 智能评分帮你筛选
                  </p>
                  <div className="flex items-center justify-center text-blue-600 font-medium group-hover:gap-2 transition-all">
                    立即浏览
                    <ArrowRight className="w-4 h-4 ml-1 group-hover:translate-x-1 transition-transform" />
                  </div>
                </div>
              </Link>

              {/* Upload Paper Card */}
              <Link
                href="/upload"
                className={`group relative overflow-hidden rounded-2xl bg-gradient-to-br from-purple-500/10 to-pink-500/10 border-2 border-purple-500/20 hover:border-purple-500/40 p-8 transition-all duration-500 hover:scale-105 hover:shadow-2xl hover:-translate-y-2 transform ${showContent ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-20'}`}
                style={{ transitionDelay: '800ms' }}
              >
                {/* Shine effect */}
                <div className="absolute inset-0 bg-gradient-to-r from-transparent via-white/10 to-transparent -translate-x-full group-hover:translate-x-full transition-transform duration-1000" />

                <div className="relative z-10">
                  <div className="w-16 h-16 bg-gradient-to-br from-purple-500 to-pink-600 rounded-2xl flex items-center justify-center mb-4 mx-auto group-hover:scale-110 group-hover:rotate-6 transition-all duration-300 shadow-lg">
                    <Upload className="w-8 h-8 text-white" />
                  </div>
                  <h3 className="text-xl font-bold text-foreground mb-2">上传论文</h3>
                  <p className="text-sm text-muted-foreground mb-4">
                    上传自己的论文，获取专业的 AI 质量评估
                  </p>
                  <div className="flex items-center justify-center text-purple-600 font-medium group-hover:gap-2 transition-all">
                    开始上传
                    <ArrowRight className="w-4 h-4 ml-1 group-hover:translate-x-1 transition-transform" />
                  </div>
                </div>
              </Link>

              {/* Writer Tool Card */}
              <Link
                href="/writer"
                className={`group relative overflow-hidden rounded-2xl bg-gradient-to-br from-green-500/10 to-emerald-500/10 border-2 border-green-500/20 hover:border-green-500/40 p-8 transition-all duration-500 hover:scale-105 hover:shadow-2xl hover:-translate-y-2 transform ${showContent ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-20'}`}
                style={{ transitionDelay: '1000ms' }}
              >
                {/* Shine effect */}
                <div className="absolute inset-0 bg-gradient-to-r from-transparent via-white/10 to-transparent -translate-x-full group-hover:translate-x-full transition-transform duration-1000" />

                <div className="relative z-10">
                  <div className="w-16 h-16 bg-gradient-to-br from-green-500 to-emerald-600 rounded-2xl flex items-center justify-center mb-4 mx-auto group-hover:scale-110 group-hover:rotate-6 transition-all duration-300 shadow-lg">
                    <PenTool className="w-8 h-8 text-white" />
                  </div>
                  <h3 className="text-xl font-bold text-foreground mb-2">写作工具</h3>
                  <p className="text-sm text-muted-foreground mb-4">
                    AI 辅助写作，智能改写和润色你的学术文本
                  </p>
                  <div className="flex items-center justify-center text-green-600 font-medium group-hover:gap-2 transition-all">
                    开始写作
                    <ArrowRight className="w-4 h-4 ml-1 group-hover:translate-x-1 transition-transform" />
                  </div>
                </div>
              </Link>
            </div>

            {/* Quick Stats with Fade-in */}
            <div className={`grid grid-cols-1 sm:grid-cols-3 gap-6 max-w-3xl mx-auto transform transition-all duration-1000 delay-1000 ${showContent ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-10'}`}>
              <div className="card text-center hover:scale-105 hover:shadow-xl transition-all duration-300 group bg-gradient-to-br from-blue-500/5 to-indigo-500/5 border-blue-500/10">
                <div className="text-4xl font-bold bg-gradient-to-r from-blue-600 to-indigo-600 dark:from-blue-400 dark:to-indigo-400 bg-clip-text text-transparent mb-2 group-hover:scale-110 transition-transform">10K+</div>
                <div className="text-sm text-muted-foreground font-medium">已评分论文</div>
              </div>
              <div className="card text-center hover:scale-105 hover:shadow-xl transition-all duration-300 group bg-gradient-to-br from-purple-500/5 to-pink-500/5 border-purple-500/10">
                <div className="text-4xl font-bold bg-gradient-to-r from-purple-600 to-pink-600 dark:from-purple-400 dark:to-pink-400 bg-clip-text text-transparent mb-2 group-hover:scale-110 transition-transform">5维度</div>
                <div className="text-sm text-muted-foreground font-medium">专业评分</div>
              </div>
              <div className="card text-center hover:scale-105 hover:shadow-xl transition-all duration-300 group bg-gradient-to-br from-green-500/5 to-emerald-500/5 border-green-500/10">
                <div className="text-4xl font-bold bg-gradient-to-r from-green-600 to-emerald-600 dark:from-green-400 dark:to-emerald-400 bg-clip-text text-transparent mb-2 group-hover:scale-110 transition-transform">24/7</div>
                <div className="text-sm text-muted-foreground font-medium">实时更新</div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section className="py-16 lg:py-24 bg-muted/30">
        <div className="container">
          <PageHeader description="强大的 AI 功能，助力学术研究">
            功能特色
          </PageHeader>

          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
            {/* Feature Cards */}
            <div className="card group hover:shadow-lg hover:scale-105 hover:-translate-y-2 transition-all duration-300 animate-fade-in" style={{ animationDelay: '0.1s' }}>
              <div className="card-header">
                <div className="w-12 h-12 bg-primary/10 rounded-xl flex items-center justify-center mb-4 group-hover:scale-110 group-hover:rotate-6 transition-all duration-300">
                  <Brain className="w-6 h-6 text-primary group-hover:animate-pulse" />
                </div>
                <h3 className="card-title">AI 智能评分</h3>
              </div>
              <div className="card-content">
                <p className="card-description">
                  基于 GLM-4 的多维度评分系统，从新颖性、技术深度、实证严谨性、清晰度和相关性五个维度全面评估论文质量
                </p>
              </div>
            </div>

            <div className="card group hover:shadow-lg hover:scale-105 hover:-translate-y-2 transition-all duration-300 animate-fade-in" style={{ animationDelay: '0.2s' }}>
              <div className="card-header">
                <div className="w-12 h-12 bg-success/10 rounded-xl flex items-center justify-center mb-4 group-hover:scale-110 group-hover:rotate-6 transition-all duration-300">
                  <Star className="w-6 h-6 text-success group-hover:animate-pulse" />
                </div>
                <h3 className="card-title">热门论文追踪</h3>
              </div>
              <div className="card-content">
                <p className="card-description">
                  实时追踪 24 小时热门论文和 7 日顶级论文，通过智能算法发现最具影响力和讨论度的前沿研究
                </p>
              </div>
            </div>

            <div className="card group hover:shadow-lg hover:scale-105 hover:-translate-y-2 transition-all duration-300 animate-fade-in" style={{ animationDelay: '0.3s' }}>
              <div className="card-header">
                <div className="w-12 h-12 bg-warning/10 rounded-xl flex items-center justify-center mb-4 group-hover:scale-110 group-hover:rotate-6 transition-all duration-300">
                  <Zap className="w-6 h-6 text-warning group-hover:animate-pulse" />
                </div>
                <h3 className="card-title">AI 写作助手</h3>
              </div>
              <div className="card-content">
                <p className="card-description">
                  专业的学术写作工作台，提供智能续写、文本改写、论文大纲生成等功能，提升写作效率和论文质量
                </p>
              </div>
            </div>

            <div className="card group hover:shadow-lg hover:scale-105 hover:-translate-y-2 transition-all duration-300 animate-fade-in" style={{ animationDelay: '0.4s' }}>
              <div className="card-header">
                <div className="w-12 h-12 bg-blue-500/10 rounded-xl flex items-center justify-center mb-4 group-hover:scale-110 group-hover:rotate-6 transition-all duration-300">
                  <FileText className="w-6 h-6 text-blue-600 group-hover:animate-pulse" />
                </div>
                <h3 className="card-title">每日论文更新</h3>
              </div>
              <div className="card-content">
                <p className="card-description">
                  每日自动获取 arXiv 最新论文，涵盖计算机科学、人工智能、机器学习等多个热门领域的研究成果
                </p>
              </div>
            </div>

            <div className="card group hover:shadow-lg hover:scale-105 hover:-translate-y-2 transition-all duration-300 animate-fade-in" style={{ animationDelay: '0.5s' }}>
              <div className="card-header">
                <div className="w-12 h-12 bg-purple-500/10 rounded-xl flex items-center justify-center mb-4 group-hover:scale-110 group-hover:rotate-6 transition-all duration-300">
                  <TrendingUp className="w-6 h-6 text-purple-600 group-hover:animate-pulse" />
                </div>
                <h3 className="card-title">趋势分析</h3>
              </div>
              <div className="card-content">
                <p className="card-description">
                  可视化展示论文评分趋势，支持自定义权重调整，帮助您发现研究领域的发展方向和热点话题
                </p>
              </div>
            </div>

            <div className="card group hover:shadow-lg hover:scale-105 hover:-translate-y-2 transition-all duration-300 animate-fade-in" style={{ animationDelay: '0.6s' }}>
              <div className="card-header">
                <div className="w-12 h-12 bg-green-500/10 rounded-xl flex items-center justify-center mb-4 group-hover:scale-110 group-hover:rotate-6 transition-all duration-300">
                  <Upload className="w-6 h-6 text-green-600 group-hover:animate-pulse" />
                </div>
                <h3 className="card-title">文件上传解析</h3>
              </div>
              <div className="card-content">
                <p className="card-description">
                  支持 PDF、DOCX、Markdown 等多种格式文件上传，智能解析内容并进行质量评分
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="py-16 lg:py-24 relative overflow-hidden">
        {/* Background decorative elements */}
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-gradient-to-br from-blue-400/10 to-purple-400/10 rounded-full blur-3xl animate-float" style={{ animationDuration: '10s' }}></div>

        <div className="container relative z-10">
          <div className="card bg-gradient-to-br from-primary/5 to-purple-500/5 border-primary/20 max-w-4xl mx-auto hover:shadow-2xl hover:scale-[1.02] transition-all duration-500 animate-fade-in relative overflow-hidden group">
            {/* Shine effect on hover */}
            <div className="absolute inset-0 bg-gradient-to-r from-transparent via-white/10 to-transparent -translate-x-full group-hover:translate-x-full transition-transform duration-1000"></div>

            <div className="card-content text-center relative">
              <h2 className="text-3xl font-bold text-foreground mb-4 animate-slide-up">
                开始探索学术前沿
              </h2>
              <p className="text-lg text-muted-foreground mb-8 max-w-2xl mx-auto animate-slide-up" style={{ animationDelay: '0.1s' }}>
                加入数千名研究人员，使用 AI 驱动的工具来发现、评估和创作高质量的学术内容
              </p>
              <div className="flex flex-col sm:flex-row items-center justify-center gap-4 animate-slide-up" style={{ animationDelay: '0.2s' }}>
                <Link
                  href="/papers"
                  className="btn btn-primary btn-lg group/btn relative overflow-hidden"
                >
                  <div className="absolute inset-0 bg-gradient-to-r from-blue-600 via-indigo-600 to-purple-600 opacity-0 group-hover/btn:opacity-100 transition-opacity duration-300"></div>
                  <FileText className="w-5 h-5 relative z-10 group-hover/btn:scale-110 transition-transform" />
                  <span className="relative z-10">立即开始</span>
                  <ArrowRight className="w-4 h-4 relative z-10 group-hover/btn:translate-x-1 transition-transform" />
                </Link>
                <Link
                  href="/trending"
                  className="btn btn-outline btn-lg group/btn hover:scale-105 transition-transform"
                >
                  <TrendingUp className="w-5 h-5 group-hover/btn:animate-bounce" />
                  查看热门论文
                </Link>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
