'use client';

import { useState, useEffect, useRef, useCallback } from 'react';
import { PageHeader } from '../components/Header';
import { Upload, Save, Sparkles, FileText, AlertCircle, CheckCircle, Download, PenTool } from 'lucide-react';
import { Editor } from '@monaco-editor/react';
import { useUser } from '../stores/user';
import SelectionActions from '../components/copilot/SelectionActions';
import SuggestionPanel, { Suggestion } from '../components/copilot/SuggestionPanel';
import type { editor as MonacoEditor } from 'monaco-editor';

interface AISuggestion {
  original_text: string;
  rewritten_text: string;
  intent: string;
  tone: string;
  explanation?: string;
}

export default function WriterPage() {
  const { user, isAuthenticated } = useUser();

  // Basic state
  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');
  const [saveStatus, setSaveStatus] = useState<'saved' | 'saving' | 'unsaved'>('saved');

  // AI suggestions state
  const [showSuggestions, setShowSuggestions] = useState(false);
  const [aiSuggestions, setAiSuggestions] = useState<AISuggestion[]>([]);
  const [isLoadingSuggestions, setIsLoadingSuggestions] = useState(false);
  const [suggestionError, setSuggestionError] = useState<string | null>(null);

  // Text selection state
  const [selectedText, setSelectedText] = useState('');
  const [selectionPosition, setSelectionPosition] = useState<{ top: number; left: number } | null>(null);
  const [suggestions, setSuggestions] = useState<Suggestion[]>([]);

  // Monaco editor reference
  const editorRef = useRef<MonacoEditor.IStandaloneCodeEditor | null>(null);

  // Auto-save
  const saveTimeoutRef = useRef<NodeJS.Timeout>();

  useEffect(() => {
    // Load from localStorage
    const savedTitle = localStorage.getItem('writer_title');
    const savedContent = localStorage.getItem('writer_content');
    if (savedTitle) setTitle(savedTitle);
    if (savedContent) setContent(savedContent);
  }, []);

  useEffect(() => {
    // Auto-save with debounce
    if (saveTimeoutRef.current) {
      clearTimeout(saveTimeoutRef.current);
    }

    setSaveStatus('unsaved');

    saveTimeoutRef.current = setTimeout(() => {
      handleSave();
    }, 2000);

    return () => {
      if (saveTimeoutRef.current) {
        clearTimeout(saveTimeoutRef.current);
      }
    };
  }, [title, content]);

  const handleSave = () => {
    setSaveStatus('saving');
    try {
      localStorage.setItem('writer_title', title);
      localStorage.setItem('writer_content', content);
      setSaveStatus('saved');
    } catch (error) {
      console.error('保存失败:', error);
      setSaveStatus('unsaved');
    }
  };

  // Handle editor mount
  const handleEditorDidMount = (editor: MonacoEditor.IStandaloneCodeEditor) => {
    editorRef.current = editor;

    // Listen for selection changes
    editor.onDidChangeCursorSelection((e) => {
      const selection = editor.getSelection();
      if (selection && !selection.isEmpty()) {
        const text = editor.getModel()?.getValueInRange(selection);
        if (text && text.trim()) {
          setSelectedText(text);

          // Calculate position for floating toolbar
          const position = editor.getScrolledVisiblePosition(selection.getStartPosition());
          if (position) {
            const editorDom = editor.getDomNode();
            const editorRect = editorDom?.getBoundingClientRect();
            if (editorRect) {
              setSelectionPosition({
                top: editorRect.top + position.top,
                left: editorRect.left + position.left + editorRect.width / 2,
              });
            }
          }
        } else {
          setSelectedText('');
          setSelectionPosition(null);
        }
      } else {
        setSelectedText('');
        setSelectionPosition(null);
      }
    });
  };

  // Handle suggestion created
  const handleSuggestionCreated = (suggestion: Suggestion) => {
    setSuggestions((prev) => [suggestion, ...prev]);
    setShowSuggestions(true);
  };

  // Handle replace selection
  const handleReplaceSuggestion = (suggestion: Suggestion) => {
    if (editorRef.current) {
      const selection = editorRef.current.getSelection();
      if (selection) {
        editorRef.current.executeEdits('', [{
          range: selection,
          text: suggestion.rewritten,
          forceMoveMarkers: true,
        }]);
        setSelectedText('');
        setSelectionPosition(null);
      }
    }
  };

  // Handle insert at cursor
  const handleInsertSuggestion = (suggestion: Suggestion) => {
    if (editorRef.current) {
      const position = editorRef.current.getPosition();
      if (position) {
        editorRef.current.executeEdits('', [{
          range: {
            startLineNumber: position.lineNumber,
            startColumn: position.column,
            endLineNumber: position.lineNumber,
            endColumn: position.column,
          },
          text: suggestion.rewritten,
          forceMoveMarkers: true,
        }]);
      }
    }
  };

  // Handle delete suggestion
  const handleDeleteSuggestion = (id: string) => {
    setSuggestions((prev) => prev.filter((s) => s.id !== id));
  };

  // Handle clear all suggestions
  const handleClearSuggestions = () => {
    setSuggestions([]);
  };

  // Close selection actions
  const handleCloseSelectionActions = () => {
    setSelectedText('');
    setSelectionPosition(null);
  };

  const handleImportWord = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    const formData = new FormData();
    formData.append('file', file);

    try {
      const response = await fetch('http://10.176.42.41:2222/api/writer/import', {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        throw new Error('导入失败');
      }

      const data = await response.json();
      setContent(data.content || '');
      setTitle(file.name.replace(/\.[^/.]+$/, ''));
    } catch (error) {
      console.error('导入Word文档失败:', error);
      alert('导入文档失败，请重试');
    }
  };

  const handleGetAISuggestions = async () => {
    if (!content.trim()) {
      setSuggestionError('请先输入一些文本内容');
      return;
    }

    setIsLoadingSuggestions(true);
    setSuggestionError(null);
    setShowSuggestions(true);

    try {
      const response = await fetch('http://10.176.42.41:2222/api/writer/rewrite', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          mode: 'doc',
          text: content,
          intent: 'polish',
          tone: 'academic_rigorous',
        }),
      });

      if (!response.ok) {
        throw new Error('获取AI建议失败');
      }

      const data = await response.json();

      // Create suggestion object
      const suggestion: AISuggestion = {
        original_text: content,
        rewritten_text: data.rewritten || '',
        intent: 'polish',
        tone: 'academic_rigorous',
        explanation: '优化文本的学术表达和专业性，提升文章质量',
      };

      setAiSuggestions([suggestion]);
    } catch (error) {
      console.error('获取AI建议失败:', error);
      setSuggestionError('获取AI建议失败，请重试');
    } finally {
      setIsLoadingSuggestions(false);
    }
  };

  const handleApplySuggestion = (suggestion: AISuggestion) => {
    setContent(suggestion.rewritten_text);
    setAiSuggestions([]);
    setSaveStatus('unsaved');
  };

  const handleExportWord = async () => {
    try {
      const response = await fetch('http://10.176.42.41:2222/api/writer/export/docx', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          content: content,
          title: title || 'document',
        }),
      });

      if (!response.ok) {
        throw new Error('导出失败');
      }

      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${title || 'document'}.docx`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (error) {
      console.error('导出Word文档失败:', error);
      alert('导出文档失败，请重试');
    }
  };

  const getSaveStatusIcon = () => {
    switch (saveStatus) {
      case 'saved':
        return <CheckCircle className="w-4 h-4 text-success" />;
      case 'saving':
        return <div className="loading-spinner w-4 h-4" />;
      case 'unsaved':
        return <AlertCircle className="w-4 h-4 text-warning" />;
    }
  };

  const getSaveStatusText = () => {
    switch (saveStatus) {
      case 'saved':
        return '已保存';
      case 'saving':
        return '保存中...';
      case 'unsaved':
        return '未保存';
    }
  };

  return (
    <div className="main-layout bg-gradient-to-br from-background via-background to-primary/5">
      <div className="container py-8">
        {/* Enhanced Page Header with Gradient Background */}
        <div className="mb-8 text-center relative">
          <div className="absolute inset-0 bg-gradient-to-r from-indigo-500/10 via-purple-500/10 to-pink-500/10 rounded-3xl blur-3xl -z-10" />
          <div className="inline-block mb-4">
            <div className="relative">
              <div className="absolute inset-0 bg-gradient-to-r from-indigo-600 via-purple-600 to-pink-600 rounded-full blur-xl opacity-40 animate-pulse" />
              <PenTool className="w-16 h-16 text-primary relative z-10 animate-float" />
            </div>
          </div>
          <h1 className="text-4xl md:text-5xl font-bold bg-gradient-to-r from-indigo-600 via-purple-600 to-pink-600 bg-clip-text text-transparent mb-3 animate-fade-in">
            写作工作台
          </h1>
          <p className="text-lg text-muted-foreground max-w-2xl mx-auto animate-fade-in">
            使用 <span className="font-semibold text-primary">GLM-4</span> AI 助手提升写作质量，让每一个字都精准有力
          </p>
        </div>

        {/* Enhanced Toolbar with Better Visual Hierarchy */}
        <div className="card mb-6 animate-fade-in border-2 border-transparent hover:border-primary/20 transition-all duration-300 shadow-lg hover:shadow-xl">
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between p-5 gap-4">
            <div className="flex items-center gap-3 flex-wrap">
              {/* Document Operations Group */}
              <div className="flex items-center gap-2 p-2 rounded-lg bg-gradient-to-r from-muted/50 to-transparent">
                <label className="btn btn-outline btn-sm cursor-pointer group hover:scale-105 transition-all duration-300 hover:shadow-md">
                  <Upload className="w-4 h-4 group-hover:animate-bounce" />
                  <span className="hidden sm:inline">导入 Word</span>
                  <input
                    type="file"
                    accept=".docx,.doc"
                    onChange={handleImportWord}
                    className="hidden"
                  />
                </label>

                <button
                  onClick={handleExportWord}
                  className="btn btn-outline btn-sm group hover:scale-105 transition-all duration-300 hover:shadow-md"
                  disabled={!content.trim()}
                >
                  <Download className="w-4 h-4 group-hover:scale-110 transition-transform" />
                  <span className="hidden sm:inline">导出 Word</span>
                </button>
              </div>

            </div>

            {/* Enhanced Save Status Indicator */}
            <div className="flex items-center gap-2 px-4 py-2 rounded-lg bg-gradient-to-r from-muted/50 to-transparent">
              <div className="flex items-center gap-2">
                {getSaveStatusIcon()}
                <span className="text-sm font-medium">{getSaveStatusText()}</span>
              </div>
            </div>
          </div>
        </div>

        {/* Main Content Area */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Editor Section */}
          <div className={`${showSuggestions ? 'lg:col-span-2' : 'lg:col-span-3'} space-y-5 animate-fade-in`}>
            {/* Enhanced Title Input */}
            <div className="card p-5 border-2 border-transparent hover:border-primary/20 transition-all duration-300 shadow-md hover:shadow-lg group">
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-lg bg-gradient-to-br from-primary/10 to-purple-500/10 group-hover:scale-110 transition-transform duration-300">
                  <FileText className="w-5 h-5 text-primary" />
                </div>
                <input
                  type="text"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="为您的文档起个标题..."
                  className="input flex-1 text-xl font-semibold border-0 focus:ring-0 bg-transparent placeholder:text-muted-foreground/50"
                />
              </div>
            </div>

            {/* Enhanced Monaco Editor Container */}
            <div className="card overflow-hidden group border-2 border-transparent hover:border-primary/20 transition-all duration-300 shadow-lg hover:shadow-2xl">
              <div className="h-[600px] relative">
                <div className="absolute inset-0 bg-gradient-to-br from-primary/5 via-transparent to-purple-500/5 opacity-0 group-hover:opacity-100 transition-opacity duration-500 pointer-events-none -z-10" />
                <Editor
                  height="100%"
                  defaultLanguage="markdown"
                  value={content}
                  onChange={(value) => setContent(value || '')}
                  onMount={handleEditorDidMount}
                  theme="vs-light"
                  options={{
                    minimap: { enabled: false },
                    fontSize: 15,
                    lineHeight: 24,
                    lineNumbers: 'on',
                    wordWrap: 'on',
                    automaticLayout: true,
                    scrollBeyondLastLine: false,
                    padding: { top: 20, bottom: 20 },
                    fontFamily: "'Inter', 'SF Pro Text', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
                  }}
                />
              </div>
            </div>
          </div>

          {/* Enhanced AI Suggestions Sidebar - New SuggestionPanel */}
          {showSuggestions && suggestions.length > 0 && (
            <div className="lg:col-span-1 animate-slide-in-right">
              <div className="sticky top-24 h-[calc(100vh-120px)]">
                <SuggestionPanel
                  suggestions={suggestions}
                  onReplace={handleReplaceSuggestion}
                  onInsert={handleInsertSuggestion}
                  onDelete={handleDeleteSuggestion}
                  onClear={handleClearSuggestions}
                />
              </div>
            </div>
          )}
        </div>

        {/* Enhanced Quick Tips Section */}
        <div className="mt-10 card border-2 border-transparent hover:border-primary/20 bg-gradient-to-br from-primary/5 via-primary/3 to-purple-500/5 transition-all duration-300 shadow-lg hover:shadow-xl animate-fade-in">
          <div className="card-content p-6">
            <div className="flex items-center gap-3 mb-5">
              <div className="p-3 rounded-xl bg-gradient-to-br from-primary/20 to-purple-500/20 shadow-md">
                <Sparkles className="w-6 h-6 text-primary animate-pulse" />
              </div>
              <h3 className="text-xl font-bold bg-gradient-to-r from-primary to-purple-600 bg-clip-text text-transparent">
                使用提示
              </h3>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="group flex items-start gap-3 p-4 rounded-lg bg-background/50 border border-border/50 hover:border-primary/30 hover:shadow-md transition-all duration-300">
                <div className="mt-0.5 p-1.5 rounded-md bg-gradient-to-br from-blue-500/20 to-indigo-500/20 group-hover:scale-110 transition-transform">
                  <FileText className="w-4 h-4 text-blue-600" />
                </div>
                <div className="flex-1">
                  <p className="text-sm font-medium text-foreground mb-1">选择段落改写</p>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    在编辑器中选中任意文本段落，会自动弹出改写工具栏
                  </p>
                </div>
              </div>

              <div className="group flex items-start gap-3 p-4 rounded-lg bg-background/50 border border-border/50 hover:border-primary/30 hover:shadow-md transition-all duration-300">
                <div className="mt-0.5 p-1.5 rounded-md bg-gradient-to-br from-purple-500/20 to-pink-500/20 group-hover:scale-110 transition-transform">
                  <Sparkles className="w-4 h-4 text-purple-600" />
                </div>
                <div className="flex-1">
                  <p className="text-sm font-medium text-foreground mb-1">多种改写选项</p>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    支持润色、学术化、精简、扩写、换语气等多种改写方式
                  </p>
                </div>
              </div>

              <div className="group flex items-start gap-3 p-4 rounded-lg bg-background/50 border border-border/50 hover:border-primary/30 hover:shadow-md transition-all duration-300">
                <div className="mt-0.5 p-1.5 rounded-md bg-gradient-to-br from-green-500/20 to-emerald-500/20 group-hover:scale-110 transition-transform">
                  <Save className="w-4 h-4 text-green-600" />
                </div>
                <div className="flex-1">
                  <p className="text-sm font-medium text-foreground mb-1">自动保存</p>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    文档会自动保存到本地存储，无需担心数据丢失
                  </p>
                </div>
              </div>

              <div className="group flex items-start gap-3 p-4 rounded-lg bg-background/50 border border-border/50 hover:border-primary/30 hover:shadow-md transition-all duration-300">
                <div className="mt-0.5 p-1.5 rounded-md bg-gradient-to-br from-orange-500/20 to-red-500/20 group-hover:scale-110 transition-transform">
                  <Download className="w-4 h-4 text-orange-600" />
                </div>
                <div className="flex-1">
                  <p className="text-sm font-medium text-foreground mb-1">便捷导出</p>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    完成编辑后，可以将文档导出为 Word 格式
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Text Selection Floating Toolbar */}
      <SelectionActions
        selectedText={selectedText}
        selectionPosition={selectionPosition}
        tone="academic_rigorous"
        onSuggestionCreated={handleSuggestionCreated}
        onClose={handleCloseSelectionActions}
      />
    </div>
  );
}
