"""
Writing assistance routes
提供 Copilot 式写作支持的 API 端点
"""
import os
import json
import logging
import tempfile
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from fastapi.responses import StreamingResponse, Response
from pydantic import BaseModel

from services.glm_client import get_glm_client
from services.writing_prompts import (
    build_suggest_prompt,
    build_rewrite_prompt,
    build_outline_prompt,
    TONE_PRESETS,
    REWRITE_INTENTS
)
from services.doc_io import (
    import_file,
    export_docx,
    export_tex,
    detect_file_type
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/writer", tags=["writer"])

# 确保上传目录存在
UPLOAD_DIR = Path("static/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


# ========== Pydantic Models ==========

class SuggestRequest(BaseModel):
    mode: str  # "latex" or "doc"
    tone: str = "academic_rigorous"
    cursor_context: str  # 光标前后文本，最近 3000-6000 字
    doc_context: str = ""  # 可选：整个文档的上下文


class RewriteRequest(BaseModel):
    mode: str  # "latex" or "doc"
    tone: str = "academic_rigorous"
    intent: str  # polish/formalize/concise/expand/compress/change_tone/continue
    text: str  # 选中的文本


class OutlineRequest(BaseModel):
    title: str
    abstract: str = ""
    doc_context: str = ""


class ExportDocxRequest(BaseModel):
    markdown: str


class ExportTexRequest(BaseModel):
    latex: str
    template: str = "article"


# ========== Helper Functions ==========

def truncate_context(text: str, max_chars: int = 6000) -> str:
    """截取上下文到合适长度"""
    if len(text) <= max_chars:
        return text
    # 保留最近的内容
    return "..." + text[-max_chars:]


async def sse_generator(text_stream):
    """将异步生成器转换为 SSE 格式"""
    try:
        async for chunk in text_stream:
            if chunk:
                # SSE 格式：data: <content>\n\n
                yield f"data: {json.dumps({'text': chunk})}\n\n"
        # 发送结束信号
        yield "data: [DONE]\n\n"
    except Exception as e:
        logger.error(f"Stream error: {e}")
        yield f"data: {json.dumps({'error': str(e)})}\n\n"


# ========== API Endpoints ==========

@router.post("/suggest")
async def suggest_stream(request: SuggestRequest):
    """
    流式续写建议（SSE）

    返回 text/event-stream，每个事件包含文本增量
    """
    try:
        # 验证参数
        if request.mode not in ["latex", "doc"]:
            raise HTTPException(status_code=400, detail="mode 必须是 'latex' 或 'doc'")

        if request.tone not in TONE_PRESETS:
            raise HTTPException(status_code=400, detail=f"不支持的 tone: {request.tone}")

        # 截取上下文
        context = truncate_context(request.cursor_context, max_chars=6000)

        # 构建 prompt
        prompt = build_suggest_prompt(
            mode=request.mode,
            tone=request.tone,
            context=context
        )

        messages = [
            {"role": "user", "content": prompt}
        ]

        # 获取 GLM 客户端并启动流式生成
        client = get_glm_client()
        text_stream = client.chat_stream(
            messages=messages,
            model="glm-4-flash",
            temperature=0.2,
            top_p=0.6,
            max_tokens=2048
        )

        # 返回 SSE 流
        return StreamingResponse(
            sse_generator(text_stream),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no"  # 禁用 nginx 缓冲
            }
        )

    except Exception as e:
        logger.error(f"Suggest stream error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/rewrite")
async def rewrite_text(request: RewriteRequest):
    """
    改写选中文本

    根据 intent 和 tone 改写文本
    """
    try:
        # 验证参数
        if request.mode not in ["latex", "doc"]:
            raise HTTPException(status_code=400, detail="mode 必须是 'latex' 或 'doc'")

        if request.tone not in TONE_PRESETS:
            raise HTTPException(status_code=400, detail=f"不支持的 tone: {request.tone}")

        if request.intent not in REWRITE_INTENTS:
            raise HTTPException(status_code=400, detail=f"不支持的 intent: {request.intent}")

        if not request.text.strip():
            raise HTTPException(status_code=400, detail="文本不能为空")

        # 构建 prompt
        prompt = build_rewrite_prompt(
            mode=request.mode,
            tone=request.tone,
            intent=request.intent,
            original_text=request.text
        )

        messages = [
            {"role": "user", "content": prompt}
        ]

        # 调用 GLM（非流式）
        client = get_glm_client()
        rewritten = await client.chat(
            messages=messages,
            model="glm-4-flash",
            temperature=0.2,
            top_p=0.6,
            max_tokens=4096
        )

        return {
            "rewritten": rewritten.strip(),
            "original_length": len(request.text),
            "rewritten_length": len(rewritten)
        }

    except Exception as e:
        logger.error(f"Rewrite error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/outline")
async def generate_outline(request: OutlineRequest):
    """
    生成论文大纲

    根据标题、摘要和现有内容生成结构化大纲
    """
    try:
        if not request.title.strip():
            raise HTTPException(status_code=400, detail="标题不能为空")

        # 构建 prompt
        prompt = build_outline_prompt(
            title=request.title,
            abstract=request.abstract,
            doc_context=request.doc_context[:2000] if request.doc_context else ""
        )

        messages = [
            {"role": "user", "content": prompt}
        ]

        # 调用 GLM 并解析 JSON
        client = get_glm_client()
        result = await client.chat_json(
            messages=messages,
            model="glm-4-flash",
            temperature=0.3,
            top_p=0.7,
            max_tokens=4096
        )

        return result

    except json.JSONDecodeError as e:
        logger.error(f"Outline JSON parse error: {e}")
        raise HTTPException(status_code=500, detail="大纲生成失败：返回格式错误")
    except Exception as e:
        logger.error(f"Outline generation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/import")
async def import_document(
    file: UploadFile = File(...),
    mode: str = Form("auto")
):
    """
    导入文档（.docx, .tex, .md, .txt）

    返回解析后的文本内容和推荐模式
    """
    try:
        # 保存上传文件到临时目录
        suffix = Path(file.filename).suffix
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name

        try:
            # 导入文件（注意：import_file返回3个值）
            text_content, recommended_mode, metadata = import_file(tmp_path, mode)

            response = {
                "success": True,
                "content": text_content,
                "recommended_mode": recommended_mode,
                "filename": file.filename,
                "size": len(text_content),
                "metadata": metadata
            }

            # 如果是PDF且建议OCR，添加提示
            if metadata.get('ocr_suggest'):
                response["ocr_suggest"] = True
                response["message"] = "该PDF为图片格式，文字提取不完整，建议手动粘贴文本或使用OCR工具"

            return response

        finally:
            # 清理临时文件
            try:
                os.unlink(tmp_path)
            except:
                pass

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Import error: {e}")
        raise HTTPException(status_code=500, detail=f"导入失败: {str(e)}")


@router.post("/export/docx")
async def export_to_docx(request: ExportDocxRequest):
    """
    导出为 .docx 文件

    将 Markdown 转换为 Word 文档
    """
    try:
        if not request.markdown.strip():
            raise HTTPException(status_code=400, detail="内容不能为空")

        # 导出为 .docx
        docx_bytes = export_docx(request.markdown)

        return Response(
            content=docx_bytes,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={
                "Content-Disposition": 'attachment; filename="document.docx"'
            }
        )

    except Exception as e:
        logger.error(f"Export docx error: {e}")
        raise HTTPException(status_code=500, detail=f"导出失败: {str(e)}")


@router.post("/export/tex")
async def export_to_tex(request: ExportTexRequest):
    """
    导出为 .tex 文件

    生成 LaTeX 文档
    """
    try:
        if not request.latex.strip():
            raise HTTPException(status_code=400, detail="内容不能为空")

        # 导出为 .tex
        tex_bytes = export_tex(request.latex, template=request.template)

        return Response(
            content=tex_bytes,
            media_type="application/x-latex",
            headers={
                "Content-Disposition": 'attachment; filename="document.tex"'
            }
        )

    except Exception as e:
        logger.error(f"Export tex error: {e}")
        raise HTTPException(status_code=500, detail=f"导出失败: {str(e)}")


@router.get("/tones")
async def get_tones():
    """获取所有可用的写作氛围"""
    return {
        "tones": {
            key: {
                "name": value["name"],
                "description": value["description"],
                "keywords": value["keywords"],
                "avoid": value["avoid"]
            }
            for key, value in TONE_PRESETS.items()
        }
    }


@router.get("/intents")
async def get_intents():
    """获取所有可用的改写意图"""
    return {
        "intents": {
            key: {
                "name": value["name"],
                "description": value["description"]
            }
            for key, value in REWRITE_INTENTS.items()
        }
    }


@router.post("/align")
async def align_pdf_latex(
    pdf_id: str = Form(...),
    latex_source: str = Form(...),
    threshold: float = Form(70.0)
):
    """
    PDF×LaTeX 段落对齐

    Args:
        pdf_id: PDF文件ID或路径
        latex_source: LaTeX源代码
        threshold: 相似度阈值（0-100）

    Returns:
        对齐结果
    """
    try:
        from services.aligner import align_from_files

        # 构建PDF路径
        if pdf_id.startswith("upload_"):
            pdf_path = UPLOAD_DIR / f"{pdf_id}.pdf"
        else:
            pdf_path = UPLOAD_DIR / pdf_id

        pdf_path_str = str(pdf_path)

        if not pdf_path.exists():
            raise HTTPException(status_code=404, detail="PDF文件不存在")

        # 执行对齐
        result = align_from_files(pdf_path_str, latex_source, threshold)

        logger.info(f"Aligned {result['matched_count']} paragraphs")
        return result

    except Exception as e:
        logger.error(f"Alignment error: {e}")
        raise HTTPException(status_code=500, detail=f"对齐失败: {str(e)}")
