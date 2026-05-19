# 论文缓存和自动评分系统

## 概述

本系统实现了每日自动获取、缓存和评分arXiv论文的功能，包含：

1. **每日论文缓存** - 每天自动从arXiv获取最新论文并存储到数据库
2. **自动评分** - 使用GLM-4对缓存的论文进行自动评分
3. **简单评分模块** - 为网站提供简化的评分API
4. **定时任务** - 每天凌晨2点自动运行缓存和评分任务

## 系统架构

### 数据库模型

#### DailyPaperCache
每日论文缓存表，存储自动获取的论文信息：

```python
- arxiv_id: arXiv论文ID（唯一索引）
- title: 论文标题
- authors: 作者列表（JSON）
- abstract: 论文摘要
- categories: 类别列表（JSON）
- primary_category: 主要类别
- pdf_url: PDF链接
- published_date: 发表日期
- cached_at: 缓存时间
- fetch_date: 获取日期（YYYY-MM-DD）
- is_scored: 是否已评分
- score_id: 关联的评分ID
- scored_at: 评分时间
```

### 核心模块

#### 1. `services/simple_score.py` - 简单评分模块
提供单篇论文快速评分功能，使用GLM-4：

```python
async def score_paper_simple(
    title: str,
    abstract: str,
    arxiv_id: str = "",
    weights: Optional[Dict[str, float]] = None,
    max_retries: int = 2
) -> Dict
```

**评分维度**（0-100分）：
- novelty（创新性）
- technical_depth（技术深度）
- empirical_rigor（实证严谨性）
- clarity（清晰度）
- relevance（相关性）

#### 2. `services/daily_cache.py` - 每日缓存服务
提供论文缓存和自动评分功能：

```python
# 缓存今日论文
async def cache_daily_papers(
    categories: Optional[List[str]] = None,
    max_papers: int = 100
) -> int

# 评分缓存的论文
async def score_cached_papers(
    max_papers: int = 20,
    categories: Optional[List[str]] = None
) -> int

# 每日缓存和评分任务（组合）
async def daily_cache_and_score_job(
    categories: Optional[List[str]] = None,
    max_papers_to_fetch: int = 100,
    max_papers_to_score: int = 20
)
```

### 定时任务

在 `services/background_tasks.py` 中配置：

```python
# 每天凌晨2点执行
scheduler.add_job(
    daily_cache_and_score_job,
    'cron',
    hour=2,
    minute=0,
    id='daily_cache_and_score',
    kwargs={
        'categories': ['cs.AI', 'cs.LG', 'cs.CL', 'cs.CV'],
        'max_papers_to_fetch': 100,
        'max_papers_to_score': 30
    }
)
```

## 网站API

### 基础路径
`/api/web/score`

### 端点

#### 1. POST `/simple` - 评分单篇论文

**请求体**：
```json
{
  "title": "论文标题",
  "abstract": "论文摘要",
  "arxiv_id": "2301.00001"  // 可选
}
```

**响应**：
```json
{
  "arxiv_id": "2301.00001",
  "weighted_score": 85.5,
  "scores": {
    "novelty": {
      "score": 88,
      "reason": "提出了创新的方法..."
    },
    // ... 其他维度
  },
  "overall_assessment": "总体评价...",
  "recommendation": "accept",
  "scored_at": "2025-10-22T10:30:00"
}
```

#### 2. GET `/cached-papers` - 获取缓存论文列表

**查询参数**：
- `days`: 最近N天（1-30，默认7）
- `category`: 类别筛选（如 'cs.AI'）
- `scored_only`: 仅返回已评分论文（默认false）
- `limit`: 最大返回数量（1-200，默认50）

**响应**：
```json
[
  {
    "arxiv_id": "2301.00001",
    "title": "论文标题",
    "abstract": "论文摘要",
    "categories": ["cs.AI", "cs.LG"],
    "primary_category": "cs.AI",
    "published_date": "2023-01-01T00:00:00",
    "is_scored": true,
    "weighted_score": 85.5
  }
]
```

#### 3. GET `/stats` - 获取统计信息

**响应**：
```json
{
  "last_cache_run": "2025-10-22T02:00:00",
  "last_cache_count": 95,
  "last_score_run": "2025-10-22T02:05:00",
  "last_score_count": 28,
  "total_cached_papers": 1250,
  "total_scored_papers": 856
}
```

#### 4. GET `/top-scored` - 获取高分论文

**查询参数**：
- `days`: 最近N天（1-30，默认7）
- `limit`: 返回数量（1-100，默认20）

**响应**：与 `/cached-papers` 相同格式

## 使用示例

### Python客户端

```python
import httpx
import asyncio

async def score_paper():
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://localhost:8000/api/web/score/simple",
            json={
                "title": "Attention Is All You Need",
                "abstract": "The dominant sequence transduction models..."
            }
        )
        result = response.json()
        print(f"加权总分: {result['weighted_score']}/100")
        print(f"推荐: {result['recommendation']}")

asyncio.run(score_paper())
```

### JavaScript/前端

```javascript
async function scorePaper(title, abstract) {
  const response = await fetch('http://localhost:8000/api/web/score/simple', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ title, abstract })
  });

  const result = await response.json();
  console.log(`加权总分: ${result.weighted_score}/100`);
  console.log(`推荐: ${result.recommendation}`);
  return result;
}
```

### 获取缓存论文

```javascript
async function getCachedPapers() {
  const response = await fetch(
    'http://localhost:8000/api/web/score/cached-papers?days=7&scored_only=true&limit=20'
  );
  const papers = await response.json();

  papers.forEach(paper => {
    console.log(`${paper.title}: ${paper.weighted_score}/100`);
  });
}
```

## 测试

运行测试脚本验证系统功能：

```bash
cd /datacenter/ALEX_undergraduate/workspaces/hanszhao/paper-agent
python3 test_cache_system.py
```

测试内容：
1. 数据库初始化
2. 简单评分模块
3. 每日论文缓存
4. 评分缓存论文

## 配置

### 环境变量

在 `.env` 文件中配置：

```bash
# GLM API配置
GLM_API_KEY=your_api_key_here

# 数据库
DATABASE_URL=sqlite+aiosqlite:///./paper_agent.db

# 默认权重
# 在settings.py中配置default_weights
```

### 调整定时任务

编辑 `backend/services/background_tasks.py`：

```python
# 修改时间（例如改为每天凌晨3点）
scheduler.add_job(
    daily_cache_and_score_job,
    'cron',
    hour=3,  # 修改这里
    minute=0,
    ...
)

# 修改类别和数量
kwargs={
    'categories': ['cs.AI', 'cs.LG', 'cs.CL', 'cs.CV'],  # 添加或删除类别
    'max_papers_to_fetch': 100,  # 修改获取数量
    'max_papers_to_score': 30    # 修改评分数量
}
```

## 与leaderboard_scoring_hanszhao的区别

本系统是**独立的简单评分系统**，与复杂的leaderboard_scoring_hanszhao系统完全分离：

| 特性 | 简单评分系统 | leaderboard_scoring_hanszhao |
|------|-------------|----------|
| 评分模式 | 单次GLM-4调用 | 多体系、共识、校准 |
| 适用场景 | 网站快速评分 | 深度学术评审 |
| 评分时间 | 2-5秒 | 10-30秒 |
| 复杂度 | 低 | 高 |
| 路由 | `/api/web/score` | `/api/scoring` |

## 监控

### 健康检查

```bash
curl http://localhost:8000/health
```

响应包含缓存统计：

```json
{
  "status": "healthy",
  "version": "3.0.0",
  "daily_cache": {
    "last_cache_run": "2025-10-22T02:00:00",
    "last_cache_count": 95,
    "last_score_run": "2025-10-22T02:05:00",
    "last_score_count": 28
  }
}
```

### 查看日志

```bash
tail -f backend/logs/app.log | grep -E "(cache|score)"
```

## 故障排查

### 问题1: 定时任务没有运行

检查scheduler是否启动：
```bash
curl http://localhost:8000/health
```

查看日志：
```bash
grep "scheduler" backend/logs/app.log
```

### 问题2: 评分失败

检查GLM API配置：
```bash
echo $GLM_API_KEY
```

查看详细错误：
```bash
grep "ERROR" backend/logs/app.log | grep "score"
```

### 问题3: 数据库错误

重新初始化数据库：
```bash
rm paper_agent.db
# 重启应用，数据库会自动初始化
```

## 性能优化

1. **批量评分限流**：每篇论文之间延迟2秒，避免API限流
2. **缓存机制**：1小时内重复请求返回缓存结果
3. **索引优化**：arxiv_id、cached_at、is_scored等字段已建立索引

## 后续扩展

可能的扩展方向：

1. 添加更多评分维度
2. 支持自定义评分模板
3. 实现评分历史记录和趋势分析
4. 添加论文推荐功能
5. 集成邮件通知高分论文

## 支持

如有问题，请查看：
- 项目文档：`README.md`
- 评分系统文档：`SCORING_SYSTEM_README.md`
- 日志文件：`backend/logs/`
