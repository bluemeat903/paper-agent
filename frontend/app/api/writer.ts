/**
 * Writer API Client
 * 提供文件导入/导出、AI补全建议、文本改写等功能
 */

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://10.176.42.41:2222';

/**
 * API 响应类型定义
 */
export interface ImportResponse {
  file_id: string;
  filename: string;
  title?: string;
  content: string;
  ocr_suggest?: boolean;
  message?: string;
}

export interface ExportResponse {
  success: boolean;
  filename?: string;
  download_url?: string;
  message?: string;
}

export interface SuggestRequest {
  mode: 'latex' | 'doc';
  tone: string;
  cursor_context: string;
  doc_context?: string;
}

export interface RewriteRequest {
  text: string;
  intent: string;
  tone?: string;
  custom_instruction?: string;
}

export interface RewriteResponse {
  rewritten: string;
  original_length: number;
  rewritten_length: number;
}

export interface TonePreset {
  id: string;
  name: string;
  description: string;
  guidelines: string[];
}

export interface RewriteIntent {
  id: string;
  name: string;
  description: string;
  icon: string;
}

/**
 * 导入文件（支持 .tex, .txt, .md, .pdf, .docx）
 */
export async function importFile(file: File): Promise<ImportResponse> {
  const formData = new FormData();
  formData.append('file', file);

  const response = await fetch(`${API_BASE_URL}/api/writer/import`, {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || '导入失败');
  }

  return response.json();
}

/**
 * 导出为 LaTeX 格式
 */
export async function exportTex(content: string, filename?: string): Promise<Blob> {
  const response = await fetch(`${API_BASE_URL}/api/writer/export/tex`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ latex: content, template: 'article' }),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || '导出失败');
  }

  return response.blob();
}

/**
 * 导出为 Word 格式
 */
export async function exportDocx(content: string, filename?: string): Promise<Blob> {
  const response = await fetch(`${API_BASE_URL}/api/writer/export/docx`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ markdown: content }),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || '导出失败');
  }

  return response.blob();
}

/**
 * 流式获取 AI 补全建议（SSE）
 * @yields 每次生成的文本增量
 */
export async function* suggestStream(
  request: SuggestRequest,
  signal?: AbortSignal
): AsyncGenerator<string, void, unknown> {
  const response = await fetch(`${API_BASE_URL}/api/writer/suggest`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
    signal,
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || '获取建议失败');
  }

  const reader = response.body?.getReader();
  if (!reader) {
    throw new Error('无法读取响应流');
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
          const data = line.slice(6).trim();
          if (data === '[DONE]') {
            return;
          }
          if (data) {
            try {
              const parsed = JSON.parse(data);
              if (parsed.text) {
                yield parsed.text;
              }
            } catch {
              // 如果不是 JSON，直接返回原始数据
              yield data;
            }
          }
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}

/**
 * 文本改写（一次性返回结果）
 */
export async function rewriteText(request: RewriteRequest): Promise<RewriteResponse> {
  const response = await fetch(`${API_BASE_URL}/api/writer/rewrite`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ mode: 'doc', ...request }),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || '改写失败');
  }

  const data = await response.json();

  // 适配后端返回格式
  return {
    rewritten: data.rewritten,
    original: request.text,
    intent: request.intent,
    tone: request.tone || 'academic_rigorous',
    tips: [],
    original_length: data.original_length,
    rewritten_length: data.rewritten_length,
  } as any;
}

/**
 * 获取所有语气预设
 */
export async function getTones(): Promise<TonePreset[]> {
  const response = await fetch(`${API_BASE_URL}/api/writer/tones`);

  if (!response.ok) {
    throw new Error('获取语气预设失败');
  }

  return response.json();
}

/**
 * 获取所有改写意图
 */
export async function getIntents(): Promise<RewriteIntent[]> {
  const response = await fetch(`${API_BASE_URL}/api/writer/intents`);

  if (!response.ok) {
    throw new Error('获取改写意图失败');
  }

  return response.json();
}
