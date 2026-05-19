# 快速开始 - 缓存和评分系统

## 1. 启动服务器

```bash
cd /datacenter/ALEX_undergraduate/workspaces/hanszhao/paper-agent/backend
python3 app.py
```

或使用uvicorn：

```bash
cd /datacenter/ALEX_undergraduate/workspaces/hanszhao/paper-agent/backend
uvicorn app:app --host 0.0.0.0 --port 8000
```

服务器启动后，你会看到：
```
INFO:     - Auto-scoring: every 2 hours
INFO:     - Daily cache & score: 02:00 daily
INFO:     Application startup complete
```

## 2. 验证系统运行

访问健康检查端点：

```bash
curl http://localhost:8000/health
```

你应该看到类似的响应：

```json
{
  "status": "healthy",
  "version": "3.0.0",
  "timestamp": "2025-10-22T13:45:00",
  "daily_cache": {
    "last_cache_run": null,
    "last_cache_count": 0,
    "last_score_run": null,
    "last_score_count": 0
  }
}
```

## 3. 使用网站评分API

### 评分单篇论文

```bash
curl -X POST http://localhost:8000/api/web/score/simple \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Attention Is All You Need",
    "abstract": "The dominant sequence transduction models are based on complex recurrent or convolutional neural networks."
  }'
```

响应示例：

```json
{
  "arxiv_id": "",
  "weighted_score": 95.0,
  "scores": {
    "novelty": {
      "score": 95,
      "reason": "提出了创新的Transformer架构..."
    },
    "technical_depth": {
      "score": 95,
      "reason": "技术实现深度出色..."
    },
    // ... 其他维度
  },
  "overall_assessment": "这是一篇具有极高创新性的论文...",
  "recommendation": "accept",
  "scored_at": "2025-10-22T13:45:54"
}
```

### 获取缓存的论文

```bash
# 获取最近7天已评分的论文
curl "http://localhost:8000/api/web/score/cached-papers?days=7&scored_only=true&limit=20"
```

### 获取高分论文

```bash
# 获取最近7天评分最高的20篇论文
curl "http://localhost:8000/api/web/score/top-scored?days=7&limit=20"
```

### 查看统计信息

```bash
curl http://localhost:8000/api/web/score/stats
```

## 4. 手动触发缓存和评分任务

虽然系统会每天凌晨2点自动运行，但你也可以手动触发：

### Python脚本

```python
import asyncio
from backend.services.daily_cache import daily_cache_and_score_job

async def manual_run():
    await daily_cache_and_score_job(
        categories=['cs.AI', 'cs.LG'],
        max_papers_to_fetch=50,
        max_papers_to_score=10
    )

asyncio.run(manual_run())
```

### 使用API（待添加管理员端点）

## 5. 在前端集成

### React示例

```jsx
import React, { useState } from 'react';

function PaperScorer() {
  const [title, setTitle] = useState('');
  const [abstract, setAbstract] = useState('');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);

  const scorePaper = async () => {
    setLoading(true);
    try {
      const response = await fetch('http://localhost:8000/api/web/score/simple', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ title, abstract })
      });

      const data = await response.json();
      setResult(data);
    } catch (error) {
      console.error('评分失败:', error);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <h2>论文评分</h2>

      <input
        type="text"
        placeholder="论文标题"
        value={title}
        onChange={(e) => setTitle(e.target.value)}
      />

      <textarea
        placeholder="论文摘要"
        value={abstract}
        onChange={(e) => setAbstract(e.target.value)}
      />

      <button onClick={scorePaper} disabled={loading}>
        {loading ? '评分中...' : '开始评分'}
      </button>

      {result && (
        <div>
          <h3>评分结果: {result.weighted_score}/100</h3>
          <p>推荐: {result.recommendation}</p>
          <p>评价: {result.overall_assessment}</p>

          <h4>各维度分数：</h4>
          <ul>
            {Object.entries(result.scores).map(([dim, data]) => (
              <li key={dim}>
                {dim}: {data.score}/100 - {data.reason}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

export default PaperScorer;
```

### Vue示例

```vue
<template>
  <div class="paper-scorer">
    <h2>论文评分</h2>

    <input v-model="title" placeholder="论文标题" />
    <textarea v-model="abstract" placeholder="论文摘要"></textarea>

    <button @click="scorePaper" :disabled="loading">
      {{ loading ? '评分中...' : '开始评分' }}
    </button>

    <div v-if="result" class="result">
      <h3>评分结果: {{ result.weighted_score }}/100</h3>
      <p>推荐: {{ result.recommendation }}</p>
      <p>评价: {{ result.overall_assessment }}</p>

      <h4>各维度分数：</h4>
      <ul>
        <li v-for="(data, dim) in result.scores" :key="dim">
          {{ dim }}: {{ data.score }}/100 - {{ data.reason }}
        </li>
      </ul>
    </div>
  </div>
</template>

<script>
export default {
  data() {
    return {
      title: '',
      abstract: '',
      result: null,
      loading: false
    }
  },
  methods: {
    async scorePaper() {
      this.loading = true;
      try {
        const response = await fetch('http://localhost:8000/api/web/score/simple', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            title: this.title,
            abstract: this.abstract
          })
        });

        this.result = await response.json();
      } catch (error) {
        console.error('评分失败:', error);
      } finally {
        this.loading = false;
      }
    }
  }
}
</script>
```

## 6. 常用操作

### 查看日志

```bash
# 查看所有日志
tail -f backend/logs/app.log

# 仅查看缓存相关日志
tail -f backend/logs/app.log | grep cache

# 仅查看评分相关日志
tail -f backend/logs/app.log | grep score
```

### 清空缓存

```bash
# 删除数据库（谨慎操作！）
rm paper_agent.db

# 重启服务器，数据库会自动重新初始化
```

### 修改定时任务时间

编辑 `backend/services/background_tasks.py`:

```python
# 修改为每天凌晨3点
scheduler.add_job(
    daily_cache_and_score_job,
    'cron',
    hour=3,  # 修改这里
    minute=0,
    ...
)
```

### 修改评分权重

编辑 `backend/settings.py`:

```python
default_weights: dict[str, float] = {
    "novelty": 0.30,           # 增加创新性权重
    "technical_depth": 0.25,
    "empirical_rigor": 0.20,
    "clarity": 0.15,
    "relevance": 0.10
}
```

## 7. 故障排查

### 问题：评分失败

**检查GLM API密钥**：
```bash
grep GLM_API_KEY .env
```

**查看错误日志**：
```bash
grep ERROR backend/logs/app.log | tail -20
```

### 问题：定时任务未运行

**检查scheduler状态**：
```bash
curl http://localhost:8000/health | jq .daily_cache
```

**手动触发测试**：
```bash
python3 test_cache_system.py
```

### 问题：数据库锁定

```bash
# 关闭所有进程
pkill -f "python.*app.py"

# 删除锁文件（如果存在）
rm paper_agent.db-journal

# 重启服务器
```

## 8. 性能优化建议

1. **限制并发请求**：使用rate limiting中间件
2. **缓存结果**：相同论文1小时内返回缓存
3. **批量处理**：使用batch API处理多篇论文
4. **数据库索引**：已自动创建在关键字段上

## 9. 下一步

- 阅读详细文档：`CACHE_SYSTEM_README.md`
- 查看API文档：访问 `http://localhost:8000/docs`
- 运行完整测试：`python3 test_cache_system.py`
- 自定义评分提示词：编辑 `services/simple_score.py`

## 10. 获取帮助

如有问题：
1. 查看日志文件
2. 运行测试脚本诊断
3. 检查健康检查端点
4. 阅读详细文档
