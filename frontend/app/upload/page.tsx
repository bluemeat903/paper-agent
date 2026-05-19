'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { Upload, FileText, AlertCircle, CheckCircle, Loader2, ArrowLeft, PenTool, Trash2, Eye } from 'lucide-react';
import { apiClient } from '../api/client';
import { useDocuments } from '../stores/documents';
import Link from 'next/link';

export default function UploadPage() {
  const router = useRouter();
  const { documents, addDocument, removeDocument, selectDocument, selectedDocId, updateDocumentScore } = useDocuments();

  const [file, setFile] = useState<File | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [parsing, setParsing] = useState(false);
  const [scoring, setScoring] = useState(false);
  const [error, setError] = useState('');
  const [uploadResult, setUploadResult] = useState<any>(null);
  const [scoreResult, setScoreResult] = useState<any>(null);

  // 文本评分模式
  const [textMode, setTextMode] = useState(false);
  const [pastedTitle, setPastedTitle] = useState('');
  const [pastedAbstract, setPastedAbstract] = useState('');

  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true);
    } else if (e.type === 'dragleave') {
      setDragActive(false);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);

    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileSelect(e.dataTransfer.files[0]);
    }
  };

  const handleFileSelect = (selectedFile: File) => {
    const validExtensions = ['.pdf', '.docx', '.md', '.txt'];
    const ext = selectedFile.name.substring(selectedFile.name.lastIndexOf('.')).toLowerCase();

    if (!validExtensions.includes(ext)) {
      setError(`不支持的文件格式。仅支持：${validExtensions.join(', ')}`);
      return;
    }

    if (selectedFile.size > 20 * 1024 * 1024) {
      setError('文件大小超过20MB限制');
      return;
    }

    setFile(selectedFile);
    setError('');
    setUploadResult(null);
    setScoreResult(null);
  };

  const handleUploadAndScore = async () => {
    if (!file) return;

    setUploading(true);
    setParsing(true);
    setError('');
    setUploadResult(null);
    setScoreResult(null);

    try {
      // 1. 上传并解析
      const formData = new FormData();
      formData.append('file', file);

      const uploadRes = await apiClient.upload(formData);

      if (!uploadRes.success) {
        throw new Error(uploadRes.error || '文件解析失败');
      }

      setUploadResult(uploadRes);
      setParsing(false);

      // Add document to store
      addDocument({
        upload_id: uploadRes.upload_id,
        title: uploadRes.title,
        abstract: uploadRes.abstract,
        word_count: uploadRes.word_count,
        file_url: `${process.env.NEXT_PUBLIC_API_URL || 'http://10.176.42.41:2222'}/static/uploads/${uploadRes.upload_id}`,
        file_name: file.name,
        created_at: new Date().toISOString(),
      });

      // 2. 评分
      setScoring(true);
      const scoreRes = await apiClient.score({
        paper_id: uploadRes.upload_id,
        title: uploadRes.title,
        abstract: uploadRes.abstract,
      });

      setScoreResult(scoreRes);
      setScoring(false);

      // Update document with score
      updateDocumentScore(uploadRes.upload_id, {
        weighted_total: scoreRes.weighted_total,
        recommendation: scoreRes.scores.recommendation,
      });

      // Redirect to score page
      setTimeout(() => {
        router.push(`/score/${uploadRes.upload_id}`);
      }, 1000); // 1秒延迟，让用户看到成功提示

    } catch (err: any) {
      setError(err.message || '处理失败');
      setParsing(false);
      setScoring(false);
    } finally {
      setUploading(false);
    }
  };

  const handleTextScore = async () => {
    if (!pastedTitle.trim() || !pastedAbstract.trim()) {
      setError('请输入标题和摘要');
      return;
    }

    setScoring(true);
    setError('');
    setScoreResult(null);

    try {
      const scoreRes = await apiClient.score({
        paper_id: `text_${Date.now()}`,
        title: pastedTitle.trim(),
        abstract: pastedAbstract.trim(),
      });

      setScoreResult(scoreRes);
    } catch (err: any) {
      setError(err.message || '评分失败');
    } finally {
      setScoring(false);
    }
  };

  const resetForm = () => {
    setFile(null);
    setError('');
    setUploadResult(null);
    setScoreResult(null);
    setPastedTitle('');
    setPastedAbstract('');
  };

  const handleDeleteDocument = (upload_id: string) => {
    if (confirm('确定要删除这个文档吗？')) {
      removeDocument(upload_id);
    }
  };

  const handleViewDocument = (upload_id: string) => {
    router.push(`/score/${upload_id}`);
  };

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900 py-12 px-4">
      <div className="max-w-6xl mx-auto">
        {/* Header */}
        <div className="mb-8">
          <div className="flex items-center gap-4 mb-4">
            <Link
              href="/papers"
              className="inline-flex items-center gap-2 text-blue-600 dark:text-blue-400 hover:underline"
            >
              <ArrowLeft className="w-4 h-4" />
              返回论文列表
            </Link>
            <Link
              href="/writer"
              className="inline-flex items-center gap-2 text-purple-600 dark:text-purple-400 hover:underline"
            >
              <PenTool className="w-4 h-4" />
              写作工作台
            </Link>
          </div>
          <h1 className="text-3xl font-bold text-gray-900 dark:text-gray-100 mb-2">
            上传论文并评分
          </h1>
          <p className="text-gray-600 dark:text-gray-400">
            支持 PDF、DOCX、Markdown、TXT 格式，最大 20MB
          </p>
        </div>

        {/* 已上传的文档列表 */}
        {documents.length > 0 && (
          <div className="mb-8 bg-white dark:bg-gray-800 rounded-xl border border-gray-200 dark:border-gray-700 p-6">
            <h2 className="text-xl font-bold text-gray-900 dark:text-gray-100 mb-4">
              已上传文档 ({documents.length})
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {documents.map((doc) => (
                <div
                  key={doc.upload_id}
                  className={`border rounded-lg p-4 hover:shadow-md transition-shadow ${
                    selectedDocId === doc.upload_id
                      ? 'border-blue-500 dark:border-blue-400 bg-blue-50 dark:bg-blue-900/20'
                      : 'border-gray-200 dark:border-gray-700'
                  }`}
                >
                  <div className="flex items-start justify-between mb-2">
                    <FileText className="w-5 h-5 text-gray-400 dark:text-gray-500 flex-shrink-0" />
                    <div className="flex gap-1 ml-2">
                      <button
                        onClick={() => handleViewDocument(doc.upload_id)}
                        className="p-1 text-blue-600 dark:text-blue-400 hover:bg-blue-50 dark:hover:bg-blue-900/30 rounded"
                        title="在编辑器中查看"
                      >
                        <Eye className="w-4 h-4" />
                      </button>
                      <button
                        onClick={() => handleDeleteDocument(doc.upload_id)}
                        className="p-1 text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-900/30 rounded"
                        title="删除"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                  <h3 className="font-medium text-gray-900 dark:text-gray-100 text-sm mb-2 line-clamp-2">
                    {doc.title}
                  </h3>
                  <div className="flex items-center justify-between text-xs text-gray-500 dark:text-gray-400">
                    <span>{doc.word_count} 字</span>
                    {doc.score && (
                      <span className={`px-2 py-0.5 rounded font-medium ${
                        doc.score.recommendation === 'accept'
                          ? 'bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-400'
                          : doc.score.recommendation === 'weak-accept'
                          ? 'bg-blue-100 dark:bg-blue-900/30 text-blue-700 dark:text-blue-400'
                          : doc.score.recommendation === 'borderline'
                          ? 'bg-yellow-100 dark:bg-yellow-900/30 text-yellow-700 dark:text-yellow-400'
                          : 'bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-400'
                      }`}>
                        {doc.score.weighted_total.toFixed(1)}
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-gray-400 dark:text-gray-500 mt-2">
                    {new Date(doc.created_at).toLocaleDateString('zh-CN')}
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* 模式切换 */}
        <div className="flex gap-4 mb-6">
          <button
            onClick={() => {
              setTextMode(false);
              resetForm();
            }}
            className={`px-4 py-2 rounded-lg font-medium transition-colors ${
              !textMode
                ? 'bg-blue-600 text-white'
                : 'bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 border border-gray-300 dark:border-gray-600 hover:bg-gray-50 dark:hover:bg-gray-700'
            }`}
          >
            文件上传
          </button>
          <button
            onClick={() => {
              setTextMode(true);
              resetForm();
            }}
            className={`px-4 py-2 rounded-lg font-medium transition-colors ${
              textMode
                ? 'bg-blue-600 text-white'
                : 'bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 border border-gray-300 dark:border-gray-600 hover:bg-gray-50 dark:hover:bg-gray-700'
            }`}
          >
            粘贴文本
          </button>
        </div>

        {!textMode ? (
          /* 文件上传模式 */
          <div className="bg-white dark:bg-gray-800 rounded-xl border border-gray-200 dark:border-gray-700 p-6">
            <div
              onDragEnter={handleDrag}
              onDragLeave={handleDrag}
              onDragOver={handleDrag}
              onDrop={handleDrop}
              className={`border-2 border-dashed rounded-xl p-12 text-center transition-colors ${
                dragActive
                  ? 'border-blue-500 bg-blue-50 dark:bg-blue-900/20'
                  : 'border-gray-300 dark:border-gray-600 hover:border-gray-400 dark:hover:border-gray-500'
              }`}
            >
              {file ? (
                <div>
                  <FileText className="w-12 h-12 mx-auto text-blue-600 dark:text-blue-400 mb-3" />
                  <p className="text-base font-medium text-gray-900 dark:text-gray-100 mb-1">
                    {file.name}
                  </p>
                  <p className="text-sm text-gray-500 dark:text-gray-400">
                    {(file.size / 1024).toFixed(1)} KB
                  </p>
                  <button
                    onClick={() => setFile(null)}
                    className="mt-3 text-sm text-red-600 dark:text-red-400 hover:underline"
                  >
                    移除文件
                  </button>
                </div>
              ) : (
                <div>
                  <Upload className="w-12 h-12 mx-auto text-gray-400 dark:text-gray-500 mb-4" />
                  <p className="text-gray-600 dark:text-gray-400 mb-3">
                    拖拽文件到这里，或点击选择文件
                  </p>
                  <p className="text-xs text-gray-500 dark:text-gray-500 mb-4">
                    支持 PDF、DOCX、Markdown、TXT（最大 20MB）
                  </p>
                  <input
                    type="file"
                    accept=".pdf,.docx,.md,.txt"
                    onChange={(e) => e.target.files && handleFileSelect(e.target.files[0])}
                    className="hidden"
                    id="file-input"
                  />
                  <label
                    htmlFor="file-input"
                    className="inline-block px-4 py-2 bg-blue-600 text-white rounded-lg cursor-pointer hover:bg-blue-700 transition-colors"
                  >
                    选择文件
                  </label>
                </div>
              )}
            </div>

            {file && !uploading && !scoreResult && (
              <button
                onClick={handleUploadAndScore}
                className="mt-6 w-full px-6 py-3 bg-green-600 text-white rounded-lg hover:bg-green-700 font-medium transition-colors"
              >
                上传并评分
              </button>
            )}
          </div>
        ) : (
          /* 文本模式 */
          <div className="bg-white dark:bg-gray-800 rounded-xl border border-gray-200 dark:border-gray-700 p-6">
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                  论文标题 *
                </label>
                <input
                  type="text"
                  value={pastedTitle}
                  onChange={(e) => setPastedTitle(e.target.value)}
                  placeholder="输入论文标题..."
                  className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 placeholder-gray-400 dark:placeholder-gray-500"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                  论文摘要 *
                </label>
                <textarea
                  value={pastedAbstract}
                  onChange={(e) => setPastedAbstract(e.target.value)}
                  placeholder="粘贴论文摘要或正文..."
                  className="w-full h-64 px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg resize-none bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 placeholder-gray-400 dark:placeholder-gray-500"
                />
                <p className="mt-2 text-xs text-gray-500 dark:text-gray-400">
                  最少50字符，建议提供完整摘要以获得更准确的评分
                </p>
              </div>

              <button
                onClick={handleTextScore}
                disabled={scoring || !pastedTitle.trim() || pastedAbstract.trim().length < 50}
                className="w-full px-6 py-3 bg-green-600 text-white rounded-lg hover:bg-green-700 disabled:opacity-50 disabled:cursor-not-allowed font-medium transition-colors"
              >
                {scoring ? (
                  <span className="flex items-center justify-center gap-2">
                    <Loader2 className="w-4 h-4 animate-spin" />
                    评分中...
                  </span>
                ) : (
                  '立即评分'
                )}
              </button>
            </div>
          </div>
        )}

        {/* 错误提示 */}
        {error && (
          <div className="mt-6 p-4 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg flex items-start gap-3">
            <AlertCircle className="w-5 h-5 text-red-600 dark:text-red-400 mt-0.5 flex-shrink-0" />
            <p className="text-red-800 dark:text-red-300">{error}</p>
          </div>
        )}

        {/* 进度提示 */}
        {uploading && (
          <div className="mt-6 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl p-6 space-y-4">
            {parsing && (
              <div className="flex items-center gap-3">
                <Loader2 className="w-5 h-5 animate-spin text-blue-600 dark:text-blue-400" />
                <span className="text-gray-700 dark:text-gray-300">正在解析文件...</span>
              </div>
            )}
            {uploadResult && (
              <div className="space-y-2">
                <div className="flex items-center gap-3 text-green-600 dark:text-green-400">
                  <CheckCircle className="w-5 h-5" />
                  <span className="font-medium">解析完成</span>
                </div>
                <div className="ml-8 text-sm text-gray-600 dark:text-gray-400">
                  <p>
                    <span className="font-medium">标题：</span>
                    {uploadResult.title}
                  </p>
                  <p className="mt-1">
                    <span className="font-medium">字数：</span>
                    {uploadResult.word_count} 字符
                  </p>
                </div>
              </div>
            )}
            {scoring && (
              <div className="flex items-center gap-3">
                <Loader2 className="w-5 h-5 animate-spin text-blue-600 dark:text-blue-400" />
                <span className="text-gray-700 dark:text-gray-300">
                  正在使用 GLM-4V 评分（可能需要 10-30 秒）...
                </span>
              </div>
            )}
          </div>
        )}

        {/* 详细评分结果 */}
        {scoreResult && (
          <div className="mt-8 space-y-6">
            {/* 标题栏 */}
            <div className="flex items-center justify-between">
              <h2 className="text-2xl font-bold text-gray-900 dark:text-gray-100">评分报告</h2>
              <button
                type="button"
                onClick={resetForm}
                className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
              >
                评分新论文
              </button>
            </div>

            {/* 综合评分卡片 */}
            <div className="bg-gradient-to-br from-blue-50 to-indigo-50 dark:from-blue-900/20 dark:to-indigo-900/20 rounded-xl border-2 border-blue-200 dark:border-blue-800 p-8">
              <div className="text-center">
                <div className="text-6xl font-bold text-blue-600 dark:text-blue-400 mb-3">
                  {scoreResult.weighted_total.toFixed(1)}
                </div>
                <p className="text-lg text-gray-600 dark:text-gray-400 mb-4">满分 100</p>
                <div className={`inline-block px-4 py-2 rounded-full text-sm font-semibold ${
                  scoreResult.scores.recommendation === 'accept' ? 'bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-400' :
                  scoreResult.scores.recommendation === 'weak-accept' ? 'bg-blue-100 dark:bg-blue-900/30 text-blue-700 dark:text-blue-400' :
                  scoreResult.scores.recommendation === 'borderline' ? 'bg-yellow-100 dark:bg-yellow-900/30 text-yellow-700 dark:text-yellow-400' :
                  'bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-400'
                }`}>
                  推荐：{
                    scoreResult.scores.recommendation === 'accept' ? '接受' :
                    scoreResult.scores.recommendation === 'weak-accept' ? '弱接受' :
                    scoreResult.scores.recommendation === 'borderline' ? '边缘' : '拒绝'
                  }
                </div>
                {scoreResult.scores.confidence && (
                  <p className="mt-3 text-sm text-gray-600 dark:text-gray-400">
                    信心度：{scoreResult.scores.confidence}/100
                  </p>
                )}
              </div>
            </div>

            {/* 总体评价 */}
            <div className="bg-white dark:bg-gray-800 rounded-xl border border-gray-200 dark:border-gray-700 p-6">
              <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-3 flex items-center gap-2">
                <span>💬</span> 总体评价
              </h3>
              <p className="text-gray-700 dark:text-gray-300 leading-relaxed">
                {scoreResult.scores.overall_comment}
              </p>
            </div>

            {/* 维度评分 */}
            <div className="bg-white dark:bg-gray-800 rounded-xl border border-gray-200 dark:border-gray-700 p-6">
              <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-4 flex items-center gap-2">
                <span>📐</span> 维度评分
              </h3>
              <div className="space-y-4">
                {Object.entries(scoreResult.scores.scores).map(([key, value]: [string, any]) => (
                  <div key={key} className="border-b border-gray-100 dark:border-gray-700 last:border-0 pb-4 last:pb-0">
                    <div className="flex items-center justify-between mb-2">
                      <span className="font-medium text-gray-900 dark:text-gray-100">
                        {key === 'novelty' ? '创新性' :
                         key === 'technical_depth' ? '技术深度' :
                         key === 'empirical_rigor' ? '实证严谨性' :
                         key === 'clarity' ? '表述清晰度' :
                         key === 'relevance' ? '相关性' : key}
                      </span>
                      <span className="text-2xl font-bold text-blue-600 dark:text-blue-400">
                        {value.score}
                      </span>
                    </div>
                    <div className="w-full bg-gray-200 dark:bg-gray-700 rounded-full h-2 mb-2">
                      <div
                        className="bg-blue-600 dark:bg-blue-400 h-2 rounded-full transition-all"
                        style={{ width: `${value.score}%` }}
                      />
                    </div>
                    <p className="text-sm text-gray-600 dark:text-gray-400">{value.reason}</p>
                  </div>
                ))}
              </div>
            </div>

            {/* 亮点 */}
            {scoreResult.scores.highlights && scoreResult.scores.highlights.length > 0 && (
              <div className="bg-white dark:bg-gray-800 rounded-xl border border-gray-200 dark:border-gray-700 p-6">
                <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-4 flex items-center gap-2">
                  <span>✨</span> 论文亮点
                </h3>
                <ul className="space-y-2">
                  {scoreResult.scores.highlights.map((highlight: string, idx: number) => (
                    <li key={idx} className="flex gap-3">
                      <span className="text-green-600 dark:text-green-400 font-bold">•</span>
                      <span className="text-gray-700 dark:text-gray-300 flex-1">{highlight}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* 风险与问题 */}
            {scoreResult.scores.risks && scoreResult.scores.risks.length > 0 && (
              <div className="bg-white dark:bg-gray-800 rounded-xl border border-gray-200 dark:border-gray-700 p-6">
                <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-4 flex items-center gap-2">
                  <span>⚠️</span> 潜在风险与问题
                </h3>
                <ul className="space-y-2">
                  {scoreResult.scores.risks.map((risk: string, idx: number) => (
                    <li key={idx} className="flex gap-3">
                      <span className="text-orange-600 dark:text-orange-400 font-bold">•</span>
                      <span className="text-gray-700 dark:text-gray-300 flex-1">{risk}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* 证据片段 */}
            {scoreResult.scores.evidence_spans && scoreResult.scores.evidence_spans.length > 0 && (
              <div className="bg-white dark:bg-gray-800 rounded-xl border border-gray-200 dark:border-gray-700 p-6">
                <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-4 flex items-center gap-2">
                  <span>📑</span> 关键证据片段
                </h3>
                <div className="space-y-3">
                  {scoreResult.scores.evidence_spans.map((evidence: string, idx: number) => (
                    <div key={idx} className="pl-4 border-l-4 border-blue-400 dark:border-blue-600 bg-blue-50 dark:bg-blue-900/10 p-3 rounded-r">
                      <p className="text-sm text-gray-700 dark:text-gray-300 italic">"{evidence}"</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
