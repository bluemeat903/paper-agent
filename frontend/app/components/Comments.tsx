'use client';

import { useState } from 'react';
import { MessageSquare, Send, Trash2, Edit2, Check, X } from 'lucide-react';
import { marked } from 'marked';
import DOMPurify from 'dompurify';
import { useUser } from '../stores/user';

interface Comment {
  id: number;
  user_id: number;
  user_email: string;
  content: string;
  created_at: string;
  updated_at?: string;
}

interface CommentsProps {
  paperId: string;
  comments: Comment[];
  onAddComment: (content: string) => Promise<void>;
  onDeleteComment?: (commentId: number) => Promise<void>;
  onEditComment?: (commentId: number, content: string) => Promise<void>;
}

export default function Comments({
  paperId,
  comments,
  onAddComment,
  onDeleteComment,
  onEditComment,
}: CommentsProps) {
  const { user, isAuthenticated } = useUser();
  const [newComment, setNewComment] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editContent, setEditContent] = useState('');
  const [showPreview, setShowPreview] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!newComment.trim() || !isAuthenticated) return;

    setIsSubmitting(true);
    try {
      await onAddComment(newComment);
      setNewComment('');
      setShowPreview(false);
    } catch (error) {
      console.error('评论失败:', error);
      alert('评论失败，请稍后重试');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleEdit = async (commentId: number) => {
    if (!editContent.trim() || !onEditComment) return;

    try {
      await onEditComment(commentId, editContent);
      setEditingId(null);
      setEditContent('');
    } catch (error) {
      console.error('编辑失败:', error);
      alert('编辑失败，请稍后重试');
    }
  };

  const handleDelete = async (commentId: number) => {
    if (!confirm('确定要删除这条评论吗？') || !onDeleteComment) return;

    try {
      await onDeleteComment(commentId);
    } catch (error) {
      console.error('删除失败:', error);
      alert('删除失败，请稍后重试');
    }
  };

  const startEdit = (comment: Comment) => {
    setEditingId(comment.id);
    setEditContent(comment.content);
  };

  const cancelEdit = () => {
    setEditingId(null);
    setEditContent('');
  };

  const renderMarkdown = (content: string) => {
    const html = marked.parse(content, { async: false }) as string;
    const sanitized = DOMPurify.sanitize(html);
    return { __html: sanitized };
  };

  const formatDate = (dateString: string) => {
    const date = new Date(dateString);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMins = Math.floor(diffMs / 60000);

    if (diffMins < 1) return '刚刚';
    if (diffMins < 60) return `${diffMins} 分钟前`;

    const diffHours = Math.floor(diffMins / 60);
    if (diffHours < 24) return `${diffHours} 小时前`;

    const diffDays = Math.floor(diffHours / 24);
    if (diffDays < 7) return `${diffDays} 天前`;

    return date.toLocaleDateString('zh-CN', {
      year: 'numeric',
      month: 'long',
      day: 'numeric',
    });
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center gap-2">
        <MessageSquare className="w-5 h-5 text-gray-600 dark:text-gray-400" />
        <h2 className="text-xl font-semibold text-gray-900 dark:text-gray-100">
          评论 {comments.length > 0 && `(${comments.length})`}
        </h2>
      </div>

      {/* Comment Form */}
      {isAuthenticated ? (
        <div className="bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 p-4">
          <form onSubmit={handleSubmit} className="space-y-3">
            {/* Tabs */}
            <div className="flex gap-4 border-b border-gray-200 dark:border-gray-700">
              <button
                type="button"
                onClick={() => setShowPreview(false)}
                className={`pb-2 px-1 text-sm font-medium border-b-2 transition-colors ${
                  !showPreview
                    ? 'border-blue-600 text-blue-600'
                    : 'border-transparent text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-300'
                }`}
              >
                编辑
              </button>
              <button
                type="button"
                onClick={() => setShowPreview(true)}
                className={`pb-2 px-1 text-sm font-medium border-b-2 transition-colors ${
                  showPreview
                    ? 'border-blue-600 text-blue-600'
                    : 'border-transparent text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-300'
                }`}
              >
                预览
              </button>
            </div>

            {/* Textarea or Preview */}
            {!showPreview ? (
              <textarea
                value={newComment}
                onChange={(e) => setNewComment(e.target.value)}
                placeholder="支持 Markdown 格式..."
                className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 resize-none"
                rows={4}
                disabled={isSubmitting}
              />
            ) : (
              <div
                className="prose dark:prose-invert max-w-none p-3 border border-gray-300 dark:border-gray-600 rounded-lg min-h-[100px] bg-gray-50 dark:bg-gray-900"
                dangerouslySetInnerHTML={
                  newComment.trim()
                    ? renderMarkdown(newComment)
                    : { __html: '<p class="text-gray-400">暂无内容</p>' }
                }
              />
            )}

            {/* Actions */}
            <div className="flex justify-between items-center">
              <p className="text-xs text-gray-500">
                支持 Markdown 语法：**加粗**、*斜体*、`代码`、[链接](url) 等
              </p>
              <button
                type="submit"
                disabled={!newComment.trim() || isSubmitting}
                className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <Send className="w-4 h-4" />
                {isSubmitting ? '发布中...' : '发布评论'}
              </button>
            </div>
          </form>
        </div>
      ) : (
        <div className="bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg p-6 text-center">
          <p className="text-gray-600 dark:text-gray-400">
            请先登录以发表评论
          </p>
        </div>
      )}

      {/* Comments List */}
      <div className="space-y-4">
        {comments.length === 0 ? (
          <div className="text-center py-8 text-gray-500 dark:text-gray-400">
            暂无评论，来发表第一条评论吧
          </div>
        ) : (
          comments.map((comment) => (
            <div
              key={comment.id}
              className="bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 p-4"
            >
              {/* Comment Header */}
              <div className="flex items-start justify-between mb-3">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 bg-blue-600 text-white rounded-full flex items-center justify-center font-medium">
                    {comment.user_email[0].toUpperCase()}
                  </div>
                  <div>
                    <p className="font-medium text-gray-900 dark:text-gray-100">
                      {comment.user_email.split('@')[0]}
                    </p>
                    <p className="text-sm text-gray-500 dark:text-gray-400">
                      {formatDate(comment.created_at)}
                      {comment.updated_at &&
                        comment.updated_at !== comment.created_at &&
                        ' · 已编辑'}
                    </p>
                  </div>
                </div>

                {/* Actions (only for comment owner) */}
                {user && user.id === comment.user_id && (
                  <div className="flex items-center gap-2">
                    {editingId !== comment.id && (
                      <>
                        <button
                          onClick={() => startEdit(comment)}
                          className="p-1 text-gray-400 hover:text-blue-600 dark:hover:text-blue-400 transition-colors"
                          title="编辑"
                        >
                          <Edit2 className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => handleDelete(comment.id)}
                          className="p-1 text-gray-400 hover:text-red-600 dark:hover:text-red-400 transition-colors"
                          title="删除"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </>
                    )}
                  </div>
                )}
              </div>

              {/* Comment Content */}
              {editingId === comment.id ? (
                <div className="space-y-3">
                  <textarea
                    value={editContent}
                    onChange={(e) => setEditContent(e.target.value)}
                    className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 resize-none"
                    rows={4}
                  />
                  <div className="flex gap-2">
                    <button
                      onClick={() => handleEdit(comment.id)}
                      className="flex items-center gap-1 px-3 py-1.5 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors text-sm"
                    >
                      <Check className="w-4 h-4" />
                      保存
                    </button>
                    <button
                      onClick={cancelEdit}
                      className="flex items-center gap-1 px-3 py-1.5 bg-gray-200 dark:bg-gray-700 text-gray-700 dark:text-gray-300 rounded-lg hover:bg-gray-300 dark:hover:bg-gray-600 transition-colors text-sm"
                    >
                      <X className="w-4 h-4" />
                      取消
                    </button>
                  </div>
                </div>
              ) : (
                <div
                  className="prose dark:prose-invert max-w-none text-gray-700 dark:text-gray-300"
                  dangerouslySetInnerHTML={renderMarkdown(comment.content)}
                />
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
