"""
LaTeX Compilation Service
处理 LaTeX 编译和 PDF 相关功能
"""
import os
import subprocess
import tempfile
import shutil
import logging
import httpx
from pathlib import Path
from typing import Optional, Tuple

logger = logging.getLogger(__name__)


class LaTeXCompilationError(Exception):
    """LaTeX 编译错误"""
    pass


class LaTeXService:
    """LaTeX 编译服务"""

    def __init__(self):
        self.temp_dir = Path(tempfile.gettempdir()) / "paper-agent-latex"
        self.temp_dir.mkdir(exist_ok=True)

    def check_latex_installed(self) -> bool:
        """检查系统是否安装了 pdflatex"""
        try:
            result = subprocess.run(
                ['pdflatex', '--version'],
                capture_output=True,
                timeout=5
            )
            return result.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False

    async def compile_latex_online(
        self,
        latex_content: str,
        filename: str = "document"
    ) -> Tuple[bytes, str]:
        """
        使用在线服务编译 LaTeX
        使用 ytotech.com 的 LaTeX 编译 API

        Args:
            latex_content: LaTeX 源代码
            filename: 输出文件名（不含扩展名）

        Returns:
            (pdf_bytes, log_output): PDF 二进制数据和编译日志

        Raises:
            LaTeXCompilationError: 编译失败
        """
        try:
            async with httpx.AsyncClient(timeout=90.0, follow_redirects=True) as client:
                # Use ytotech.com LaTeX compiler API
                logger.info("Using ytotech.com LaTeX compiler...")

                # Prepare multipart form data with the LaTeX file
                files = {
                    'file': (f'{filename}.tex', latex_content.encode('utf-8'), 'application/x-tex')
                }

                # ytotech API endpoint
                response = await client.post(
                    "https://latex.ytotech.com/builds/sync",
                    files=files,
                    timeout=60.0
                )

                # ytotech returns 201 Created on success
                if response.status_code in [200, 201]:
                    # Check if response is PDF (starts with %PDF)
                    if response.content[:4] == b'%PDF':
                        pdf_bytes = response.content
                        log_output = f"✓ 在线编译成功\nPDF 大小: {len(pdf_bytes)} 字节\n使用服务: ytotech.com"
                        logger.info(f"LaTeX 在线编译成功 (ytotech): {len(pdf_bytes)} 字节")
                        return pdf_bytes, log_output
                    else:
                        # Response might be JSON with error
                        try:
                            error_data = response.json()
                            error_msg = error_data.get('message', response.text[:500])
                        except:
                            error_msg = response.text[:500]
                        raise LaTeXCompilationError(
                            f"在线编译失败: 返回的不是PDF文件\n{error_msg}"
                        )
                else:
                    # Try to get error message from response
                    try:
                        error_data = response.json()
                        error_msg = error_data.get('message', response.text[:500])
                    except:
                        error_msg = response.text[:500]

                    raise LaTeXCompilationError(
                        f"在线编译失败: HTTP {response.status_code}\n{error_msg}"
                    )

        except LaTeXCompilationError:
            raise
        except httpx.TimeoutException:
            raise LaTeXCompilationError("在线编译超时（60秒）")
        except Exception as e:
            raise LaTeXCompilationError(f"在线编译失败: {str(e)}")

    def compile_latex_to_pdf(
        self,
        latex_content: str,
        filename: str = "document"
    ) -> Tuple[bytes, str]:
        """
        编译 LaTeX 代码为 PDF（仅本地编译）

        注意：此方法仅支持本地 pdflatex 编译
        如需在线编译，请从异步上下文调用 compile_latex_online()

        Args:
            latex_content: LaTeX 源代码
            filename: 输出文件名（不含扩展名）

        Returns:
            (pdf_bytes, log_output): PDF 二进制数据和编译日志

        Raises:
            LaTeXCompilationError: 编译失败
        """
        if not self.check_latex_installed():
            raise LaTeXCompilationError(
                "本地未安装 pdflatex。\n\n"
                "解决方案：\n"
                "1. 安装 TinyTeX: bash install_tinytex.sh\n"
                "2. 或安装完整 TeX Live: sudo apt-get install texlive-full\n"
                "3. 系统将自动尝试使用在线编译服务"
            )

        # 创建临时工作目录
        work_dir = self.temp_dir / f"compile_{os.getpid()}"
        work_dir.mkdir(exist_ok=True)

        try:
            # 写入 LaTeX 文件
            tex_file = work_dir / f"{filename}.tex"
            tex_file.write_text(latex_content, encoding='utf-8')

            # 编译 LaTeX（运行两次以确保引用正确）
            log_output = ""
            for i in range(2):
                result = subprocess.run(
                    [
                        'pdflatex',
                        '-interaction=nonstopmode',
                        '-halt-on-error',
                        f'{filename}.tex'
                    ],
                    cwd=work_dir,
                    capture_output=True,
                    timeout=30,
                    text=True
                )
                log_output += f"\n=== 第 {i+1} 次编译 ===\n"
                log_output += result.stdout + result.stderr

                if result.returncode != 0:
                    logger.error(f"LaTeX 编译失败 (第{i+1}次): {result.stderr}")
                    raise LaTeXCompilationError(
                        f"LaTeX 编译失败。请检查语法。\n日志：\n{log_output}"
                    )

            # 读取生成的 PDF
            pdf_file = work_dir / f"{filename}.pdf"
            if not pdf_file.exists():
                raise LaTeXCompilationError(
                    f"PDF 文件未生成。\n日志：\n{log_output}"
                )

            pdf_bytes = pdf_file.read_bytes()
            logger.info(f"LaTeX 编译成功，PDF 大小: {len(pdf_bytes)} 字节")

            return pdf_bytes, log_output

        except subprocess.TimeoutExpired:
            raise LaTeXCompilationError("LaTeX 编译超时（30秒）")

        finally:
            # 清理临时文件
            shutil.rmtree(work_dir, ignore_errors=True)

    def pdf_to_latex(self, pdf_path: str) -> str:
        """
        尝试从 PDF 提取 LaTeX 源码（如果嵌入）或转换为 LaTeX

        注意：PDF -> LaTeX 转换非常困难，此功能提供基础文本提取

        Args:
            pdf_path: PDF 文件路径

        Returns:
            LaTeX 代码（基础转换）
        """
        try:
            import fitz  # PyMuPDF
        except ImportError:
            raise LaTeXCompilationError(
                "需要安装 PyMuPDF: pip install pymupdf"
            )

        try:
            doc = fitz.open(pdf_path)
            text_content = []

            for page_num, page in enumerate(doc):
                text = page.get_text()
                text_content.append(f"% Page {page_num + 1}\n{text}\n")

            doc.close()

            # 生成基础 LaTeX 模板
            latex_template = r"""\documentclass[12pt,a4paper]{article}
\usepackage[utf8]{inputenc}
\usepackage{amsmath}
\usepackage{graphicx}
\usepackage{hyperref}

\title{Extracted from PDF}
\author{}
\date{}

\begin{document}

\maketitle

%s

\end{document}
"""
            content = "\n\n".join(text_content)
            # 转义特殊字符
            content = content.replace('\\', '\\textbackslash{}')
            content = content.replace('_', '\\_')
            content = content.replace('$', '\\$')
            content = content.replace('%', '\\%')
            content = content.replace('&', '\\&')
            content = content.replace('#', '\\#')

            return latex_template % content

        except Exception as e:
            logger.error(f"PDF 转 LaTeX 失败: {e}")
            raise LaTeXCompilationError(f"PDF 转换失败: {str(e)}")

    def validate_latex_syntax(self, latex_content: str) -> Tuple[bool, Optional[str]]:
        """
        验证 LaTeX 语法（快速检查）

        Args:
            latex_content: LaTeX 源码

        Returns:
            (is_valid, error_message)
        """
        # 基本语法检查
        errors = []

        # 检查文档类
        if '\\documentclass' not in latex_content:
            errors.append("缺少 \\documentclass 声明")

        # 检查 begin/end document
        if '\\begin{document}' not in latex_content:
            errors.append("缺少 \\begin{document}")

        if '\\end{document}' not in latex_content:
            errors.append("缺少 \\end{document}")

        # 检查括号配对
        open_braces = latex_content.count('{')
        close_braces = latex_content.count('}')
        if open_braces != close_braces:
            errors.append(f"大括号不匹配: {open_braces} 个 '{{', {close_braces} 个 '}}'")

        # 检查常见的 begin/end 环境配对
        import re
        begin_envs = re.findall(r'\\begin\{(\w+)\}', latex_content)
        end_envs = re.findall(r'\\end\{(\w+)\}', latex_content)

        for env in begin_envs:
            if begin_envs.count(env) != end_envs.count(env):
                errors.append(f"环境 '{env}' 的 begin/end 不匹配")

        if errors:
            return False, "\n".join(errors)

        return True, None


# 全局实例
_latex_service: Optional[LaTeXService] = None


def get_latex_service() -> LaTeXService:
    """获取 LaTeX 服务实例"""
    global _latex_service
    if _latex_service is None:
        _latex_service = LaTeXService()
    return _latex_service
