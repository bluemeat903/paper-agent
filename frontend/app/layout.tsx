import type { Metadata } from 'next';
import { Inter } from 'next/font/google';
import './globals.css';
import Header from './components/Header';
import Footer from './components/Footer';
import { ErrorBoundary } from './components/ErrorBoundary';
import { ToastProvider } from './components/Toast';
import { ThemeProvider, ThemeInitializer } from './components/DarkModeToggle';
import PageTransition from './components/PageTransition';
import AIAssistant from './components/AIAssistant';

const inter = Inter({
  subsets: ['latin'],
  display: 'swap',
});

export const metadata: Metadata = {
  title: {
    default: 'Paper Agent - arXiv 论文评分',
    template: '%s | Paper Agent'
  },
  description: 'AI 驱动的论文发现与评分平台，使用 GLM-4 智能评估学术研究',
  keywords: ['arXiv', '论文', 'AI评分', '学术研究', 'GLM-4', 'paper agent'],
  authors: [{ name: 'Paper Agent Team' }],
  viewport: 'width=device-width, initial-scale=1',
  robots: 'index, follow',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="zh" suppressHydrationWarning>
      <body className={`${inter.className} antialiased`}>
        <ErrorBoundary>
          <ThemeProvider>
            <ThemeInitializer />
            <ToastProvider>
              <div className="min-h-screen flex flex-col">
                <Header />
                <main className="flex-1">
                  <PageTransition>
                    {children}
                  </PageTransition>
                </main>
                <Footer />
              </div>
              {/* Global AI Assistant */}
              <AIAssistant />
            </ToastProvider>
          </ThemeProvider>
        </ErrorBoundary>
      </body>
    </html>
  );
}
