#!/bin/bash
# Paper Agent v4.0 完成度验证脚本

echo "=========================================="
echo "Paper Agent v4.0 完成度验证"
echo "=========================================="
echo ""

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

TOTAL=0
PASSED=0
FAILED=0

check_file() {
    local file=$1
    local name=$2
    TOTAL=$((TOTAL + 1))
    
    if [ -f "$file" ]; then
        echo -e "${GREEN}✓${NC} $name"
        PASSED=$((PASSED + 1))
    else
        echo -e "${RED}✗${NC} $name (缺失: $file)"
        FAILED=$((FAILED + 1))
    fi
}

check_in_file() {
    local file=$1
    local pattern=$2
    local name=$3
    TOTAL=$((TOTAL + 1))
    
    if [ -f "$file" ] && grep -q "$pattern" "$file"; then
        echo -e "${GREEN}✓${NC} $name"
        PASSED=$((PASSED + 1))
    else
        echo -e "${RED}✗${NC} $name"
        FAILED=$((FAILED + 1))
    fi
}

echo "📦 第一部分：修复三处核心漏洞"
echo "---"
check_file "backend/services/writing_prompts.py" "1. 写作提示词（tones + intents）"
check_in_file "backend/services/glm_client.py" "chat_stream" "2. GLM SSE流式支持（chat_stream）"
check_in_file "backend/routes/writer.py" "/api/writer/suggest" "3. 写作建议API（SSE）"
check_in_file "backend/routes/writer.py" "/api/writer/rewrite" "4. 改写API"
check_in_file "backend/services/doc_io.py" "read_pdf" "5. PDF导入支持"
check_in_file "backend/services/doc_io.py" "ocr_suggest" "6. 图片型PDF检测"

echo ""
echo "🆕 第二部分：新增三类功能"
echo "---"
check_file "backend/services/aligner.py" "7. PDF×LaTeX对齐服务"
check_in_file "backend/routes/writer.py" "/api/writer/align" "8. 对齐API端点"
check_file "backend/routes/papers.py" "9. 论文数据库API"
check_in_file "backend/db.py" "papers_fts" "10. FTS5虚表创建"
check_in_file "backend/routes/papers.py" "papers_fts MATCH" "11. FTS5搜索实现"
check_file "backend/routes/auth.py" "12. 用户认证API"
check_file "backend/middlewares/auth.py" "13. JWT认证中间件"
check_in_file "backend/routes/papers.py" "POST.*favorite" "14. 用户互动（收藏）"
check_in_file "backend/routes/papers.py" "POST.*vote" "15. 用户互动（投票）"
check_in_file "backend/routes/papers.py" "POST.*comments" "16. 用户互动（评论）"
check_in_file "backend/routes/papers.py" "bleach.clean" "17. 评论清洗（bleach）"

echo ""
echo "✨ 第三部分：GPT-5 Pro 改进"
echo "---"
check_in_file "backend/app.py" "force.*true" "18. 评分force参数"
check_in_file "backend/services/glm_client.py" "finish_reason.*sensitive" "19. finish_reason重试"
check_in_file "backend/app.py" "POST.*score/batch" "20. 批量评分API"
check_in_file "backend/app.py" "asyncio.sleep" "21. 批量评分串行限速"
check_in_file "backend/app.py" "etag_middleware" "22. ETag缓存中间件"
check_in_file "backend/app.py" "export-scores" "23. 数据导出API"

echo ""
echo "🧪 测试（至少5个）"
echo "---"
check_file "backend/tests/test_doc_io_pdf.py" "24. PDF解析测试"
check_file "backend/tests/test_sse_suggest.py" "25. SSE建议测试"
check_file "backend/tests/test_aligner.py" "26. 段落对齐测试"
check_file "backend/tests/test_auth_and_votes.py" "27. 认证投票测试"
check_file "backend/tests/test_paper_search_fts.py" "28. FTS5搜索测试"

echo ""
echo "📚 文档与脚本"
echo "---"
check_file "UPGRADE_GUIDE_V4.md" "29. 升级指南文档"
check_file "start-server.sh" "30. 一键启动脚本"
check_file "stop-server.sh" "31. 停止脚本"
check_file "backend/db_init.py" "32. 数据库初始化脚本"
check_file "V4_COMPLETION_CHECKLIST.md" "33. 完成度清单"

echo ""
echo "📦 关键依赖"
echo "---"
check_in_file "backend/requirements.txt" "rapidfuzz" "34. rapidfuzz（段落对齐）"
check_in_file "backend/requirements.txt" "passlib" "35. passlib（密码加密）"
check_in_file "backend/requirements.txt" "pyjwt" "36. pyjwt（JWT认证）"
check_in_file "backend/requirements.txt" "bleach" "37. bleach（HTML清洗）"

echo ""
echo "🔧 路由注册"
echo "---"
check_in_file "backend/app.py" "include_router.*writer_router" "38. writer路由注册"
check_in_file "backend/app.py" "include_router.*auth_router" "39. auth路由注册"
check_in_file "backend/app.py" "include_router.*papers_router" "40. papers路由注册"

echo ""
echo "=========================================="
echo "验证结果"
echo "=========================================="
echo -e "总计: $TOTAL 项"
echo -e "${GREEN}通过: $PASSED 项${NC}"
if [ $FAILED -gt 0 ]; then
    echo -e "${RED}失败: $FAILED 项${NC}"
else
    echo -e "${GREEN}失败: $FAILED 项${NC}"
fi
echo ""

PERCENTAGE=$((PASSED * 100 / TOTAL))
echo "完成度: $PERCENTAGE%"
echo ""

if [ $PERCENTAGE -ge 95 ]; then
    echo -e "${GREEN}✅ Paper Agent v4.0 后端实现完成！${NC}"
    echo "可以开始前端开发或测试后端API。"
elif [ $PERCENTAGE -ge 80 ]; then
    echo -e "${YELLOW}⚠ 大部分功能已完成，但仍有遗漏项。${NC}"
else
    echo -e "${RED}❌ 存在较多缺失，请检查上述失败项。${NC}"
fi

echo ""
echo "详细文档: UPGRADE_GUIDE_V4.md"
echo "完成清单: V4_COMPLETION_CHECKLIST.md"
echo "=========================================="

exit $([ $FAILED -eq 0 ] && echo 0 || echo 1)
