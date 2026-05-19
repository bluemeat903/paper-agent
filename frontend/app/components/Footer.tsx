'use client';

import Link from 'next/link';
import { Sparkles, Github, ExternalLink } from 'lucide-react';

export default function Footer() {
  return (
    <footer className="border-t border-border bg-background/50 backdrop-blur-sm">
      <div className="container py-8">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
          {/* Brand Section */}
          <div className="space-y-4">
            <div className="flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-primary" />
              <span className="font-semibold text-foreground">Paper Agent</span>
            </div>
            <p className="text-sm text-muted-foreground">
              AI 驱动的论文发现与评分平台，使用 GLM-4 智能评估学术研究。
            </p>
            <div className="flex items-center gap-4">
              <a
                href="https://github.com"
                target="_blank"
                rel="noopener noreferrer"
                className="text-muted-foreground hover:text-foreground transition-colors"
              >
                <Github className="w-4 h-4" />
              </a>
              <a
                href="/docs"
                className="text-muted-foreground hover:text-foreground transition-colors"
              >
                <ExternalLink className="w-4 h-4" />
              </a>
            </div>
          </div>

          {/* Navigation Section */}
          <div className="space-y-4">
            <h3 className="font-semibold text-foreground">导航</h3>
            <div className="grid grid-cols-2 gap-2 text-sm">
              <Link
                href="/"
                className="text-muted-foreground hover:text-foreground transition-colors"
              >
                首页
              </Link>
              <Link
                href="/papers"
                className="text-muted-foreground hover:text-foreground transition-colors"
              >
                论文浏览
              </Link>
              <Link
                href="/trending"
                className="text-muted-foreground hover:text-foreground transition-colors"
              >
                热门论文
              </Link>
              <Link
                href="/upload"
                className="text-muted-foreground hover:text-foreground transition-colors"
              >
                上传论文
              </Link>
              <Link
                href="/writer"
                className="text-muted-foreground hover:text-foreground transition-colors"
              >
                写作工作台
              </Link>
              <Link
                href="/docs"
                className="text-muted-foreground hover:text-foreground transition-colors"
              >
                文档
              </Link>
            </div>
          </div>

          {/* Technology Section */}
          <div className="space-y-4">
            <h3 className="font-semibold text-foreground">技术栈</h3>
            <div className="text-sm text-muted-foreground space-y-1">
              <p>前端: Next.js 14, TypeScript, Tailwind CSS</p>
              <p>后端: FastAPI, Python</p>
              <p>AI: GLM-4, arXiv API</p>
              <p>部署: Docker, Nginx</p>
            </div>
          </div>
        </div>

        <div className="mt-8 pt-6 border-t border-border">
          <div className="flex flex-col sm:flex-row justify-between items-center gap-4 text-sm text-muted-foreground">
            <p>© 2024 Paper Agent. All rights reserved.</p>
            <div className="flex items-center gap-4">
              <Link href="/privacy" className="hover:text-foreground transition-colors">
                隐私政策
              </Link>
              <Link href="/terms" className="hover:text-foreground transition-colors">
                使用条款
              </Link>
              <span>Powered by GLM-4 & arXiv API</span>
            </div>
          </div>
        </div>
      </div>
    </footer>
  );
}