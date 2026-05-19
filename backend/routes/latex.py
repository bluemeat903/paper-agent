"""
LaTeX Compilation Routes
处理 LaTeX 编译、验证和 PDF 转换的 API 路由
"""
import logging
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from pydantic import BaseModel
from fastapi.responses import Response

from services.latex_service import get_latex_service, LaTeXCompilationError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/latex", tags=["latex"])


# Request/Response Models
class CompileRequest(BaseModel):
    """LaTeX 编译请求"""
    latex_content: str
    filename: Optional[str] = "document"


class CompileResponse(BaseModel):
    """LaTeX 编译响应"""
    success: bool
    pdf_size: Optional[int] = None
    log: Optional[str] = None
    error: Optional[str] = None


class ValidateRequest(BaseModel):
    """LaTeX 语法验证请求"""
    latex_content: str


class ValidateResponse(BaseModel):
    """LaTeX 语法验证响应"""
    valid: bool
    errors: Optional[str] = None


class PDFToLatexResponse(BaseModel):
    """PDF 转 LaTeX 响应"""
    success: bool
    latex_content: Optional[str] = None
    error: Optional[str] = None


@router.post("/compile", response_model=CompileResponse)
async def compile_latex(request: CompileRequest):
    """
    编译 LaTeX 代码为 PDF
    优先使用本地 pdflatex，如果不可用则自动使用在线编译服务

    Args:
        request: CompileRequest with latex_content and optional filename

    Returns:
        CompileResponse with success status and PDF download info
    """
    try:
        latex_service = get_latex_service()

        # Try local compilation first
        try:
            pdf_bytes, log_output = latex_service.compile_latex_to_pdf(
                latex_content=request.latex_content,
                filename=request.filename
            )
            logger.info(f"LaTeX compiled successfully (local): {len(pdf_bytes)} bytes")

        except LaTeXCompilationError as local_error:
            # If local compilation fails due to missing pdflatex, try online
            if "未安装 pdflatex" in str(local_error):
                logger.warning("Local pdflatex not available, trying online compilation...")

                try:
                    pdf_bytes, log_output = await latex_service.compile_latex_online(
                        latex_content=request.latex_content,
                        filename=request.filename
                    )
                    logger.info(f"LaTeX compiled successfully (online): {len(pdf_bytes)} bytes")
                except Exception as online_error:
                    raise LaTeXCompilationError(
                        f"LaTeX 编译失败。\n\n"
                        f"本地编译失败: 未安装 pdflatex\n"
                        f"在线编译失败: {str(online_error)}\n\n"
                        f"解决方案：\n"
                        f"1. 安装 TinyTeX: bash install_tinytex.sh\n"
                        f"2. 或安装完整 TeX Live: sudo apt-get install texlive-full\n"
                        f"3. 确保网络连接正常以使用在线编译服务"
                    )
            else:
                # If it's a different error (syntax error, etc.), re-raise
                raise

        return CompileResponse(
            success=True,
            pdf_size=len(pdf_bytes),
            log=log_output
        )

    except LaTeXCompilationError as e:
        logger.error(f"LaTeX compilation error: {e}")
        return CompileResponse(
            success=False,
            error=str(e)
        )
    except Exception as e:
        logger.error(f"Unexpected error in LaTeX compilation: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"编译失败: {str(e)}"
        )


@router.post("/compile/download")
async def compile_and_download_latex(
    latex_content: str = Form(...),
    filename: str = Form("document")
):
    """
    编译 LaTeX 并直接下载 PDF
    优先使用本地 pdflatex，如果不可用则自动使用在线编译服务

    Args:
        latex_content: LaTeX 源代码
        filename: 输出文件名（不含扩展名）

    Returns:
        PDF 文件下载
    """
    try:
        latex_service = get_latex_service()

        # Try local compilation first
        try:
            pdf_bytes, log_output = latex_service.compile_latex_to_pdf(
                latex_content=latex_content,
                filename=filename
            )
            logger.info(f"LaTeX compiled and ready for download (local): {len(pdf_bytes)} bytes")

        except LaTeXCompilationError as local_error:
            # If local compilation fails due to missing pdflatex, try online
            if "未安装 pdflatex" in str(local_error):
                logger.warning("Local pdflatex not available, trying online compilation...")

                pdf_bytes, log_output = await latex_service.compile_latex_online(
                    latex_content=latex_content,
                    filename=filename
                )
                logger.info(f"LaTeX compiled and ready for download (online): {len(pdf_bytes)} bytes")
            else:
                # If it's a different error (syntax error, etc.), re-raise
                raise

        # Return PDF file
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}.pdf"'
            }
        )

    except LaTeXCompilationError as e:
        logger.error(f"LaTeX compilation error: {e}")
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Unexpected error in LaTeX compilation: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"编译失败: {str(e)}"
        )


@router.post("/validate", response_model=ValidateResponse)
async def validate_latex(request: ValidateRequest):
    """
    验证 LaTeX 语法（快速检查）

    Args:
        request: ValidateRequest with latex_content

    Returns:
        ValidateResponse with validation result
    """
    try:
        latex_service = get_latex_service()

        is_valid, error_message = latex_service.validate_latex_syntax(
            latex_content=request.latex_content
        )

        logger.info(f"LaTeX validation: {'valid' if is_valid else 'invalid'}")

        return ValidateResponse(
            valid=is_valid,
            errors=error_message
        )

    except Exception as e:
        logger.error(f"Error in LaTeX validation: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"验证失败: {str(e)}"
        )


@router.post("/pdf-to-tex", response_model=PDFToLatexResponse)
async def convert_pdf_to_latex(
    file: UploadFile = File(...)
):
    """
    将 PDF 文件转换为 LaTeX 源码

    注意：这是基础文本提取，不保证完美转换

    Args:
        file: 上传的 PDF 文件

    Returns:
        PDFToLatexResponse with LaTeX content
    """
    try:
        # Check file type
        if not file.filename.lower().endswith('.pdf'):
            raise HTTPException(
                status_code=400,
                detail="只支持 PDF 文件"
            )

        # Save uploaded file to temp location
        temp_dir = Path(tempfile.gettempdir())
        temp_file = temp_dir / f"upload_{file.filename}"

        with temp_file.open("wb") as buffer:
            content = await file.read()
            buffer.write(content)

        logger.info(f"PDF uploaded for conversion: {file.filename}")

        # Convert PDF to LaTeX
        latex_service = get_latex_service()
        latex_content = latex_service.pdf_to_latex(str(temp_file))

        # Clean up temp file
        temp_file.unlink(missing_ok=True)

        logger.info(f"PDF converted to LaTeX: {len(latex_content)} characters")

        return PDFToLatexResponse(
            success=True,
            latex_content=latex_content
        )

    except LaTeXCompilationError as e:
        logger.error(f"PDF to LaTeX conversion error: {e}")
        return PDFToLatexResponse(
            success=False,
            error=str(e)
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in PDF to LaTeX conversion: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"转换失败: {str(e)}"
        )


@router.get("/check-installation")
async def check_latex_installation():
    """
    检查系统是否安装了 pdflatex

    Returns:
        安装状态信息
    """
    try:
        latex_service = get_latex_service()
        is_installed = latex_service.check_latex_installed()

        return {
            "installed": is_installed,
            "message": "pdflatex 已安装" if is_installed else "pdflatex 未安装，请安装 TeX Live 或 MiKTeX"
        }

    except Exception as e:
        logger.error(f"Error checking LaTeX installation: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"检查失败: {str(e)}"
        )
