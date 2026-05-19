'use client';

import { useEffect, useRef, useState, useCallback } from 'react';
import { suggestStream, type SuggestRequest } from '@/app/api/writer';

/**
 * GhostText Props
 */
interface GhostTextProps {
  editor: any; // Monaco Editor 实例
  enabled: boolean;
  tone?: string;
  onAccept?: (text: string) => void;
  onCancel?: () => void;
}

/**
 * GhostText 内联补全组件（Copilot 风格）
 *
 * 功能：
 * - 流式生成 AI 补全建议，显示为灰色覆盖文本
 * - 键盘快捷键：Tab 接受、Esc 取消、Alt+]/[ 切换候选
 * - IME 感知：不在输入法组字时触发
 * - 自动取消旧请求
 * - LaTeX 结构校验
 */
export default function GhostText({
  editor,
  enabled,
  tone = 'academic',
  onAccept,
  onCancel,
}: GhostTextProps) {
  const [ghostText, setGhostText] = useState('');
  const [candidates, setCandidates] = useState<string[]>([]);
  const [currentIndex, setCurrentIndex] = useState(0);

  const abortControllerRef = useRef<AbortController | null>(null);
  const debounceTimerRef = useRef<NodeJS.Timeout | null>(null);
  const isComposingRef = useRef(false);
  const decorationsRef = useRef<any[]>([]);

  /**
   * 验证 LaTeX 结构是否完整
   */
  const validateLatex = useCallback((text: string): boolean => {
    // 检查括号平衡
    let braceCount = 0;
    for (const char of text) {
      if (char === '{') braceCount++;
      if (char === '}') braceCount--;
      if (braceCount < 0) return false;
    }
    if (braceCount !== 0) return false;

    // 检查常见 LaTeX 环境
    const beginMatches = text.match(/\\begin\{([^}]+)\}/g) || [];
    const endMatches = text.match(/\\end\{([^}]+)\}/g) || [];

    if (beginMatches.length !== endMatches.length) return false;

    return true;
  }, []);

  /**
   * 流式获取补全建议
   */
  const fetchSuggestion = useCallback(async (prefix: string, suffix: string) => {
    // 取消旧请求
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }

    const controller = new AbortController();
    abortControllerRef.current = controller;

    try {
      const request: SuggestRequest = {
        prefix,
        suffix,
        tone,
        max_tokens: 512,
      };

      let accumulated = '';
      for await (const chunk of suggestStream(request, controller.signal)) {
        accumulated += chunk;
        setGhostText(accumulated);
      }

      // LaTeX 校验
      if (!validateLatex(accumulated)) {
        console.warn('LaTeX 结构不完整，已丢弃建议');
        setGhostText('');
        return;
      }

      // 缓存候选（最多 3 个）
      setCandidates((prev) => {
        const updated = [accumulated, ...prev.filter((c) => c !== accumulated)];
        return updated.slice(0, 3);
      });
    } catch (error: any) {
      if (error.name !== 'AbortError') {
        console.error('获取补全失败:', error);
      }
    }
  }, [tone, validateLatex]);

  /**
   * 防抖触发补全
   */
  const triggerSuggestion = useCallback(() => {
    if (!enabled || !editor || isComposingRef.current) return;

    // 清除旧定时器
    if (debounceTimerRef.current) {
      clearTimeout(debounceTimerRef.current);
    }

    // 随机 400-600ms 防抖
    const delay = 400 + Math.random() * 200;

    debounceTimerRef.current = setTimeout(() => {
      const model = editor.getModel();
      const position = editor.getPosition();
      if (!model || !position) return;

      const offset = model.getOffsetAt(position);
      const fullText = model.getValue();
      const prefix = fullText.slice(0, offset);
      const suffix = fullText.slice(offset);

      // 至少输入 10 个字符后才触发
      if (prefix.trim().length < 10) return;

      fetchSuggestion(prefix, suffix);
    }, delay);
  }, [enabled, editor, fetchSuggestion]);

  /**
   * 接受建议
   */
  const acceptSuggestion = useCallback(() => {
    if (!ghostText || !editor) return;

    const position = editor.getPosition();
    if (!position) return;

    editor.executeEdits('ghost-text', [
      {
        range: {
          startLineNumber: position.lineNumber,
          startColumn: position.column,
          endLineNumber: position.lineNumber,
          endColumn: position.column,
        },
        text: ghostText,
      },
    ]);

    // 移动光标到插入文本末尾
    const lines = ghostText.split('\n');
    const lastLine = lines[lines.length - 1];
    editor.setPosition({
      lineNumber: position.lineNumber + lines.length - 1,
      column: lines.length > 1 ? lastLine.length + 1 : position.column + lastLine.length,
    });

    setGhostText('');
    onAccept?.(ghostText);
  }, [ghostText, editor, onAccept]);

  /**
   * 取消建议
   */
  const cancelSuggestion = useCallback(() => {
    setGhostText('');
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    onCancel?.();
  }, [onCancel]);

  /**
   * 切换候选
   */
  const cycleCandidates = useCallback((direction: 1 | -1) => {
    if (candidates.length === 0) return;

    const newIndex = (currentIndex + direction + candidates.length) % candidates.length;
    setCurrentIndex(newIndex);
    setGhostText(candidates[newIndex]);
  }, [candidates, currentIndex]);

  /**
   * 渲染幽灵文本装饰器
   */
  useEffect(() => {
    if (!editor || !ghostText) {
      // 清除装饰
      if (decorationsRef.current.length > 0) {
        editor?.deltaDecorations(decorationsRef.current, []);
        decorationsRef.current = [];
      }
      return;
    }

    const position = editor.getPosition();
    if (!position) return;

    const lines = ghostText.split('\n');
    const decorations = lines.map((line, index) => ({
      range: {
        startLineNumber: position.lineNumber + index,
        startColumn: index === 0 ? position.column : 1,
        endLineNumber: position.lineNumber + index,
        endColumn: index === 0 ? position.column + line.length : line.length + 1,
      },
      options: {
        inlineClassName: 'ghost-text-suggestion',
        after: index === 0 ? {
          content: line,
          inlineClassName: 'ghost-text-inline',
        } : undefined,
      },
    }));

    decorationsRef.current = editor.deltaDecorations(decorationsRef.current, decorations);
  }, [editor, ghostText]);

  /**
   * 监听编辑器内容变化
   */
  useEffect(() => {
    if (!editor) return;

    const disposable = editor.onDidChangeModelContent(() => {
      triggerSuggestion();
    });

    return () => disposable.dispose();
  }, [editor, triggerSuggestion]);

  /**
   * 监听键盘事件
   */
  useEffect(() => {
    if (!editor) return;

    const disposable = editor.onKeyDown((e: any) => {
      // Tab: 接受建议
      if (e.keyCode === 2 /* Tab */ && ghostText && !e.shiftKey) {
        e.preventDefault();
        acceptSuggestion();
      }

      // Esc: 取消建议
      if (e.keyCode === 9 /* Escape */ && ghostText) {
        e.preventDefault();
        cancelSuggestion();
      }

      // Alt + ]: 下一个候选
      if (e.altKey && e.keyCode === 89 /* ] */ && candidates.length > 1) {
        e.preventDefault();
        cycleCandidates(1);
      }

      // Alt + [: 上一个候选
      if (e.altKey && e.keyCode === 87 /* [ */ && candidates.length > 1) {
        e.preventDefault();
        cycleCandidates(-1);
      }
    });

    return () => disposable.dispose();
  }, [editor, ghostText, candidates, acceptSuggestion, cancelSuggestion, cycleCandidates]);

  /**
   * 监听 IME 输入法状态
   */
  useEffect(() => {
    const handleCompositionStart = () => {
      isComposingRef.current = true;
    };

    const handleCompositionEnd = () => {
      isComposingRef.current = false;
      triggerSuggestion();
    };

    window.addEventListener('compositionstart', handleCompositionStart);
    window.addEventListener('compositionend', handleCompositionEnd);

    return () => {
      window.removeEventListener('compositionstart', handleCompositionStart);
      window.removeEventListener('compositionend', handleCompositionEnd);
    };
  }, [triggerSuggestion]);

  /**
   * 清理资源
   */
  useEffect(() => {
    return () => {
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
      if (debounceTimerRef.current) {
        clearTimeout(debounceTimerRef.current);
      }
    };
  }, []);

  return null; // 无需渲染 UI，仅作为逻辑组件
}
