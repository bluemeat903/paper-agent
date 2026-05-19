/**
 * API client for Paper Agent backend (v3.0 - 100-point scale)
 */

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://10.176.42.41:2222';

/**
 * Token management utilities
 */
class TokenManager {
  private static readonly TOKEN_KEY = 'auth_token';

  static getToken(): string | null {
    if (typeof window === 'undefined') return null;
    try {
      return localStorage.getItem(this.TOKEN_KEY);
    } catch {
      return null;
    }
  }

  static setToken(token: string): void {
    if (typeof window === 'undefined') return;
    try {
      localStorage.setItem(this.TOKEN_KEY, token);
    } catch (error) {
      console.error('Failed to save token:', error);
    }
  }

  static removeToken(): void {
    if (typeof window === 'undefined') return;
    try {
      localStorage.removeItem(this.TOKEN_KEY);
    } catch (error) {
      console.error('Failed to remove token:', error);
    }
  }
}

/**
 * Event emitter for 401 unauthorized errors
 */
class AuthEventEmitter {
  private listeners: Array<() => void> = [];

  on401(callback: () => void): void {
    this.listeners.push(callback);
  }

  emit401(): void {
    this.listeners.forEach(cb => cb());
  }

  removeListener(callback: () => void): void {
    this.listeners = this.listeners.filter(cb => cb !== callback);
  }
}

export const authEvents = new AuthEventEmitter();

export interface Paper {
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
  chinese_summary?: string; // For papers from /api/papers-list
}

export interface PaperWithScore {
  arxiv_id: string;
  title: string;
  authors: string[];
  abstract: string;
  categories: string[];
  primary_category: string;
  pdf_url: string;
  published_date: string;
  is_scored: boolean;
  weighted_score?: number;
  scores?: any;
  recommendation?: string;
  highlights?: string[];
  risks?: string[];
  evidence_spans?: string[];
  chinese_summary?: string;
  cached_at: string;
}

export interface DimensionScore {
  score: number; // 0-100 for v2.0, 1-5 for v1.0
  reason: string;
}

export interface ScoreDetail {
  schema_version: string;
  paper_id: string;
  scores: {
    novelty: DimensionScore;
    technical_depth: DimensionScore;
    empirical_rigor: DimensionScore;
    clarity: DimensionScore;
    relevance: DimensionScore;
  };
  highlights: string[];
  risks: string[];
  overall_comment: string;
  recommendation: 'accept' | 'weak-accept' | 'borderline' | 'reject';
  evidence_spans: string[];
  confidence?: number; // 0-100
  migrated_from_5_scale?: boolean; // True if converted from v1.0
}

export interface PaperScore {
  id?: number;
  arxiv_id: string; // Or upload_id
  scores: ScoreDetail;
  weights: Record<string, number>;
  weighted_total: number; // 0-100 for v2.0, 1-5 for v1.0
  created_at: string;
}

export interface TrendDataPoint {
  date: string;
  average_score: number; // 0-100 scale
  count: number;
}

export interface TrendResponse {
  category: string | null;
  period_days: number;
  data: TrendDataPoint[];
}

export interface ScoreRequest {
  paper_id: string; // arXiv ID or upload_id
  title?: string; // Required for uploaded files
  abstract?: string; // Required for uploaded files
  weights?: Record<string, number>;
}

export interface SummarizeRequest {
  title: string;
  abstract: string;
}

export interface SummarizeResponse {
  summary_zh: string;
}

export interface UploadResponse {
  success: boolean;
  upload_id: string;
  title: string;
  abstract: string;
  word_count: number;
  error?: string;
}

// ========== Writer API Types ==========

export interface SuggestRequest {
  mode: 'latex' | 'doc';
  tone: string;
  cursor_context: string;
  doc_context?: string;
}

export interface RewriteRequest {
  mode: 'latex' | 'doc';
  tone: string;
  intent: string;
  text: string;
}

export interface RewriteResponse {
  rewritten: string;
  original_length: number;
  rewritten_length: number;
}

export interface OutlineRequest {
  title: string;
  abstract?: string;
  doc_context?: string;
}

export interface OutlineSection {
  title: string;
  description: string;
  subsections?: OutlineSection[];
}

export interface OutlineResponse {
  sections: OutlineSection[];
  notes?: string;
}

export interface ImportResponse {
  success: boolean;
  content: string;
  recommended_mode: 'latex' | 'doc';
  filename: string;
  size: number;
  ocr_suggest?: boolean; // true if PDF is image-based
}

export interface TonePreset {
  name: string;
  description: string;
  keywords: string[];
  avoid: string[];
}

export interface RewriteIntent {
  name: string;
  description: string;
}

export interface AlignRequest {
  pdf_id: string;
  latex_source: string;
  threshold?: number;
}

export interface AlignmentPair {
  pdf_paragraph_id: string;
  latex_line_range: [number, number];
  score: number;
}

export interface AlignResponse {
  alignments: AlignmentPair[];
  unmatched_pdf: string[];
  unmatched_latex: number[][];
}

// ========== LaTeX API Types ==========

export interface CompileLatexRequest {
  latex_content: string;
  filename?: string;
}

export interface CompileLatexResponse {
  success: boolean;
  pdf_size?: number;
  log?: string;
  error?: string;
}

export interface ValidateLatexRequest {
  latex_content: string;
}

export interface ValidateLatexResponse {
  valid: boolean;
  errors?: string;
}

export interface PDFToLatexResponse {
  success: boolean;
  latex_content?: string;
  error?: string;
}

export interface LatexInstallationResponse {
  installed: boolean;
  message: string;
}

class ApiClient {
  private baseUrl: string;
  private browserAdjusted = false;

  constructor(baseUrl: string = API_BASE_URL) {
    this.baseUrl = this.normalizeBaseUrl(baseUrl);
  }

  private normalizeBaseUrl(url: string): string {
    return url.replace(/\/+$/u, '');
  }

  private adjustBaseUrlForBrowser(): void {
    if (typeof window === 'undefined' || this.browserAdjusted) {
      return;
    }

    const { protocol, hostname } = window.location;
    const fallbackPort = process.env.NEXT_PUBLIC_API_PORT || '2222';

    try {
      const parsed = new URL(this.baseUrl);

      if (parsed.hostname !== hostname) {
        const port = parsed.port || fallbackPort;
        const portSegment = port ? `:${port}` : '';
        this.baseUrl = this.normalizeBaseUrl(`${protocol}//${hostname}${portSegment}`);
      }
    } catch {
      const portSegment = fallbackPort ? `:${fallbackPort}` : '';
      this.baseUrl = this.normalizeBaseUrl(`${protocol}//${hostname}${portSegment}`);
    }

    this.browserAdjusted = true;
  }

  private async fetch<T>(endpoint: string, options?: RequestInit): Promise<T> {
    // Add authorization header if token exists
    const token = TokenManager.getToken();
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      ...(options?.headers as Record<string, string>),
    };

    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }

    this.adjustBaseUrlForBrowser();

    const response = await fetch(`${this.baseUrl}${endpoint}`, {
      ...options,
      headers,
      credentials: 'include', // Include cookies for session management
    });

    // Handle 401 Unauthorized
    if (response.status === 401) {
      TokenManager.removeToken();
      authEvents.emit401();
      throw new Error('未授权，请重新登录');
    }

    if (!response.ok) {
      let errorMessage = `API error: ${response.status}`;
      try {
        const errorData = await response.json();
        // Handle both string and object detail
        if (errorData.detail) {
          if (typeof errorData.detail === 'string') {
            errorMessage = errorData.detail;
          } else if (typeof errorData.detail === 'object') {
            // Convert object to readable string
            errorMessage = JSON.stringify(errorData.detail);
          }
        } else if (errorData.message) {
          errorMessage = errorData.message;
        }
      } catch {
        const errorText = await response.text();
        errorMessage = errorText || errorMessage;
      }
      throw new Error(errorMessage);
    }

    return response.json();
  }

  /**
   * Upload file for parsing (new in v3.0)
   */
  async upload(formData: FormData): Promise<UploadResponse> {
    const response = await fetch(`${this.baseUrl}/api/upload`, {
      method: 'POST',
      body: formData, // No Content-Type header - browser sets it with boundary
    });

    if (!response.ok) {
      let errorMessage = '上传失败';
      try {
        const errorData = await response.json();
        errorMessage = errorData.detail || errorMessage;
      } catch {
        // Ignore JSON parse errors
      }
      throw new Error(errorMessage);
    }

    return response.json();
  }

  /**
   * Get today's papers from arXiv
   */
  async getTodayPapers(categories?: string[], maxResults: number = 100, recent: boolean = true): Promise<Paper[]> {
    const params = new URLSearchParams();
    if (categories && categories.length > 0) {
      params.append('categories', categories.join(','));
    }
    params.append('max_results', maxResults.toString());
    params.append('recent', recent.toString());

    return this.fetch<Paper[]>(`/api/arxiv/today?${params.toString()}`);
  }

  /**
   * Get papers with scores and Chinese summaries from cache
   */
  async getPapersWithScores(options?: {
    limit?: number;
    offset?: number;
    category?: string;
    days?: number;
    scored_only?: boolean;
  }): Promise<{ total: number; papers: PaperWithScore[] }> {
    const params = new URLSearchParams();
    if (options?.limit) params.append('limit', options.limit.toString());
    if (options?.offset) params.append('offset', options.offset.toString());
    if (options?.category) params.append('category', options.category);
    if (options?.days) params.append('days', options.days.toString());
    if (options?.scored_only) params.append('scored_only', 'true');

    return this.fetch<{ total: number; papers: PaperWithScore[] }>(
      `/api/papers-list?${params.toString()}`
    );
  }

  /**
   * Score a paper (supports both arXiv ID and upload_id in v3.0)
   */
  async score(params: {
    paper_id: string;
    title?: string;
    abstract?: string;
    weights?: Record<string, number>;
    force?: boolean;
  }): Promise<PaperScore> {
    const { force = false, ...body } = params;
    const url = `${this.baseUrl}/api/score${force ? '?force=true' : ''}`;

    const response = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      cache: 'no-store',
    });

    if (!response.ok) {
      let errorMessage = '评分失败';
      try {
        const errorData = await response.json();
        errorMessage = errorData.detail || errorMessage;
      } catch {
        // Ignore
      }
      throw new Error(errorMessage);
    }

    return response.json();
  }

  /**
   * Legacy method for backward compatibility
   */
  async scorePaper(request: ScoreRequest, force: boolean = false): Promise<PaperScore> {
    return this.score({
      paper_id: request.paper_id,
      title: request.title,
      abstract: request.abstract,
      weights: request.weights,
      force,
    });
  }

  /**
   * Get existing score by paper ID
   */
  async getScore(paperId: string): Promise<PaperScore> {
    return this.fetch<PaperScore>(`/api/score/${paperId}`);
  }

  /**
   * Get score trends
   */
  async getTrends(days: number = 7, category?: string): Promise<TrendResponse> {
    const params = new URLSearchParams();
    params.append('days', days.toString());
    if (category) {
      params.append('category', category);
    }

    return this.fetch<TrendResponse>(`/api/score/trends/data?${params.toString()}`);
  }

  /**
   * Generate Chinese summary
   */
  async summarize(request: SummarizeRequest): Promise<SummarizeResponse> {
    return this.fetch<SummarizeResponse>('/api/summarize', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  /**
   * Admin: flush cache
   */
  async flushCache(adminToken: string): Promise<{ status: string; message: string; entries_cleared: number }> {
    return this.fetch('/api/admin/flush-cache', {
      method: 'POST',
      headers: {
        'X-Admin-Token': adminToken,
      },
    });
  }

  // ========== Writer API Methods ==========

  /**
   * Get writing tone presets
   */
  async getWriterTones(): Promise<{ tones: Record<string, TonePreset> }> {
    return this.fetch<{ tones: Record<string, TonePreset> }>('/api/writer/tones');
  }

  /**
   * Get rewrite intents
   */
  async getWriterIntents(): Promise<{ intents: Record<string, RewriteIntent> }> {
    return this.fetch<{ intents: Record<string, RewriteIntent> }>('/api/writer/intents');
  }

  /**
   * Stream writing suggestions (SSE)
   * Returns an async generator that yields text chunks
   */
  async* suggestStream(request: SuggestRequest): AsyncGenerator<string, void, unknown> {
    const response = await fetch(`${this.baseUrl}/api/writer/suggest`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'text/event-stream',
      },
      body: JSON.stringify(request),
    });

    if (!response.ok) {
      let errorMessage = '续写建议失败';
      try {
        const errorData = await response.json();
        errorMessage = errorData.detail || errorMessage;
      } catch {
        // Ignore
      }
      throw new Error(errorMessage);
    }

    const reader = response.body?.getReader();
    if (!reader) {
      throw new Error('No response body');
    }

    const decoder = new TextDecoder();
    let buffer = '';

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const data = line.slice(6);
            if (data === '[DONE]') {
              return;
            }
            try {
              const parsed = JSON.parse(data);
              if (parsed.text) {
                yield parsed.text;
              } else if (parsed.error) {
                throw new Error(parsed.error);
              }
            } catch (e) {
              // Skip invalid JSON
              continue;
            }
          }
        }
      }
    } finally {
      reader.releaseLock();
    }
  }

  /**
   * Rewrite selected text
   */
  async rewriteText(request: RewriteRequest): Promise<RewriteResponse> {
    return this.fetch<RewriteResponse>('/api/writer/rewrite', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  /**
   * Generate paper outline
   */
  async generateOutline(request: OutlineRequest): Promise<OutlineResponse> {
    return this.fetch<OutlineResponse>('/api/writer/outline', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  /**
   * Import document
   */
  async importDocument(file: File, mode: 'auto' | 'latex' | 'doc' = 'auto'): Promise<ImportResponse> {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('mode', mode);

    const response = await fetch(`${this.baseUrl}/api/writer/import`, {
      method: 'POST',
      body: formData,
    });

    if (!response.ok) {
      let errorMessage = '导入失败';
      try {
        const errorData = await response.json();
        errorMessage = errorData.detail || errorMessage;
      } catch {
        // Ignore
      }
      throw new Error(errorMessage);
    }

    return response.json();
  }

  /**
   * Export as DOCX
   */
  async exportDocx(markdown: string): Promise<Blob> {
    const response = await fetch(`${this.baseUrl}/api/writer/export/docx`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ markdown }),
    });

    if (!response.ok) {
      throw new Error('导出 DOCX 失败');
    }

    return response.blob();
  }

  /**
   * Export as LaTeX
   */
  async exportTex(latex: string, template: string = 'article'): Promise<Blob> {
    const response = await fetch(`${this.baseUrl}/api/writer/export/tex`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ latex, template }),
    });

    if (!response.ok) {
      throw new Error('导出 TEX 失败');
    }

    return response.blob();
  }

  /**
   * Align PDF and LaTeX
   */
  async alignPDFLatex(request: AlignRequest): Promise<AlignResponse> {
    return this.fetch<AlignResponse>('/api/writer/align', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  // ========== LaTeX Compilation Methods ==========

  /**
   * Compile LaTeX to PDF
   */
  async compileLatex(request: CompileLatexRequest): Promise<CompileLatexResponse> {
    return this.fetch<CompileLatexResponse>('/api/latex/compile', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  /**
   * Compile LaTeX and download PDF
   */
  async compileAndDownloadLatex(latex_content: string, filename: string = 'document'): Promise<Blob> {
    const formData = new FormData();
    formData.append('latex_content', latex_content);
    formData.append('filename', filename);

    const response = await fetch(`${this.baseUrl}/api/latex/compile/download`, {
      method: 'POST',
      body: formData,
    });

    if (!response.ok) {
      let errorMessage = 'LaTeX编译失败';
      try {
        const errorData = await response.json();
        errorMessage = errorData.detail || errorMessage;
      } catch {
        // Ignore
      }
      throw new Error(errorMessage);
    }

    return response.blob();
  }

  /**
   * Validate LaTeX syntax
   */
  async validateLatex(request: ValidateLatexRequest): Promise<ValidateLatexResponse> {
    return this.fetch<ValidateLatexResponse>('/api/latex/validate', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  /**
   * Convert PDF to LaTeX
   */
  async pdfToLatex(file: File): Promise<PDFToLatexResponse> {
    const formData = new FormData();
    formData.append('file', file);

    const response = await fetch(`${this.baseUrl}/api/latex/pdf-to-tex`, {
      method: 'POST',
      body: formData,
    });

    if (!response.ok) {
      let errorMessage = 'PDF转换失败';
      try {
        const errorData = await response.json();
        errorMessage = errorData.detail || errorMessage;
      } catch {
        // Ignore
      }
      throw new Error(errorMessage);
    }

    return response.json();
  }

  /**
   * Check if LaTeX is installed on the server
   */
  async checkLatexInstallation(): Promise<LatexInstallationResponse> {
    return this.fetch<LatexInstallationResponse>('/api/latex/check-installation');
  }

  // ========== User Authentication Methods ==========

  /**
   * Register new user
   */
  async register(email: string, password: string, username?: string): Promise<{ user: any; message: string }> {
    return this.fetch('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password, display_name: username }),
    });
  }

  /**
   * Login user
   */
  async login(email: string, password: string): Promise<{ user: any; message: string; token?: string }> {
    const result = await this.fetch<{ user: any; message: string; token?: string }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
      credentials: 'include', // Important for cookies
    });

    // Save token if provided
    if (result.token) {
      TokenManager.setToken(result.token);
    }

    return result;
  }

  /**
   * Logout user
   */
  async logout(): Promise<{ message: string }> {
    const result = await this.fetch<{ message: string }>('/api/auth/logout', {
      method: 'POST',
      credentials: 'include',
    });

    // Remove token
    TokenManager.removeToken();

    return result;
  }

  /**
   * Get current user
   */
  async getCurrentUser(): Promise<{ user: any }> {
    return this.fetch('/api/auth/me', {
      credentials: 'include',
    });
  }

  // ========== Paper Interaction Methods ==========

  /**
   * Get paper by ID
   */
  async getPaper(paperId: string): Promise<Paper> {
    return this.fetch<Paper>(`/api/papers/${paperId}`);
  }

  /**
   * Add paper to favorites
   */
  async addFavorite(params: {
    arxiv_id: string;
    title: string;
    authors: string[];
    abstract: string;
    categories: string[];
  }): Promise<{ success: boolean; message: string; is_favorited: boolean }> {
    return this.fetch('/api/favorites', {
      method: 'POST',
      body: JSON.stringify(params),
      credentials: 'include',
    });
  }

  /**
   * Remove paper from favorites
   */
  async removeFavorite(arxivId: string): Promise<{ success: boolean; message: string; is_favorited: boolean }> {
    return this.fetch(`/api/favorites/${arxivId}`, {
      method: 'DELETE',
      credentials: 'include',
    });
  }

  /**
   * Check if paper is favorited
   */
  async checkFavorite(arxivId: string): Promise<{ is_favorited: boolean }> {
    return this.fetch(`/api/favorites/check/${arxivId}`, {
      credentials: 'include',
    });
  }

  /**
   * Get user's favorites
   */
  async getFavorites(): Promise<{ success: boolean; count: number; favorites: any[] }> {
    return this.fetch('/api/favorites', {
      credentials: 'include',
    });
  }

  /**
   * Vote for a paper (+1 or -1)
   */
  async votePaper(paperId: string, value: number): Promise<{ vote_count: number; message: string }> {
    return this.fetch(`/api/papers/${paperId}/vote`, {
      method: 'POST',
      body: JSON.stringify({ value }),
      credentials: 'include',
    });
  }

  /**
   * Get user's voted papers
   */
  async getVotedPapers(): Promise<Paper[]> {
    return this.fetch<Paper[]>('/api/papers/voted', {
      credentials: 'include',
    });
  }

  // ========== Comment Methods ==========

  /**
   * Get comments for a paper
   */
  async getComments(paperId: string): Promise<any[]> {
    return this.fetch(`/api/papers/${paperId}/comments`);
  }

  /**
   * Add comment to a paper
   */
  async addComment(paperId: string, content: string): Promise<{ comment: any; message: string }> {
    return this.fetch(`/api/papers/${paperId}/comments`, {
      method: 'POST',
      body: JSON.stringify({ content }),
      credentials: 'include',
    });
  }

  /**
   * Delete a comment
   */
  async deleteComment(paperId: string, commentId: number): Promise<{ message: string }> {
    return this.fetch(`/api/papers/${paperId}/comments/${commentId}`, {
      method: 'DELETE',
      credentials: 'include',
    });
  }

  /**
   * Update a comment
   */
  async updateComment(paperId: string, commentId: number, content: string): Promise<{ comment: any; message: string }> {
    return this.fetch(`/api/papers/${paperId}/comments/${commentId}`, {
      method: 'PUT',
      body: JSON.stringify({ content }),
      credentials: 'include',
    });
  }
}

export const apiClient = new ApiClient();

// SWR fetchers
export const fetchers = {
  todayPapers: (categories?: string[], maxResults?: number) =>
    apiClient.getTodayPapers(categories, maxResults),
  score: (paperId: string) => apiClient.getScore(paperId),
  trends: (days: number, category?: string) => apiClient.getTrends(days, category),
  paper: (paperId: string) => apiClient.getPaper(paperId),
  comments: (paperId: string) => apiClient.getComments(paperId),
  favorites: () => apiClient.getFavorites(),
  votedPapers: () => apiClient.getVotedPapers(),
};
