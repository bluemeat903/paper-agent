"""
评分API路由 - 多体系评分系统

端点：
- POST /api/score - SCORE模式（单篇评估）
- POST /api/score/pd - 对决模式
- POST /api/score/mt - 小组赛模式
- POST /api/score/finalize - 最终排名
- GET/PUT /api/score/calibrator/config - 校准配置

所有接口返回格式：{"<filename>.pdf": {"score": int, "detail": {...}}}
"""
import logging
from typing import List, Dict, Optional
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form
from sqlmodel import Session, select
from datetime import datetime

from db import get_session
from models import ScoreRun
from settings import get_settings
from scoring.schemas import ScoringInput, PaperIn, PaperSections, PaperSignals
from scoring.category import identify_category
from scoring.calibrator import get_calibrator
from scoring.agents import get_scoring_agent
from scoring.llm_client import get_scoring_glm_client
from scoring.pdf_ingest import get_pdf_parser

logger = logging.getLogger(__name__)
settings = get_settings()
router = APIRouter(prefix="/api/score", tags=["scoring"])


# ========== 辅助函数 ==========

def validate_batch_size(papers: List[PaperIn]) -> None:
    """
    验证批次大小（≤4篇）

    Args:
        papers: 论文列表

    Raises:
        HTTPException: 超过限制
    """
    if len(papers) > 4:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "TOO_MANY_ITEMS",
                "message": f"一次最多处理4篇，当前{len(papers)}篇",
                "advice": "请分批：同轮不超过4篇，且同一类别内逐轮扩大"
            }
        )


def validate_same_category(papers: List[PaperIn], category: Optional[str]) -> None:
    """
    验证同一类别（警告级别）

    Args:
        papers: 论文列表
        category: 指定类别
    """
    if category:
        # 可以添加更严格的检查
        logger.info(f"Validating {len(papers)} papers in category {category}")
    else:
        logger.warning("No category specified, may result in cross-category scoring")


async def process_scores_with_calibration(
    glm_response: Dict,
    category: str,
    papers: List[PaperIn]
) -> Dict:
    """
    处理GLM返回的分数，应用三体系与校准

    流程：
    1. 解析GLM返回的五维度分数
    2. 计算三体系分数（A/B/C）
    3. 计算共识原始分（consensus_raw）
    4. 应用Calibrator校准得到最终分数

    Args:
        glm_response: GLM返回的JSON
        category: 类别
        papers: 论文列表

    Returns:
        处理后的完整评分结果
    """
    agent = get_scoring_agent()
    calibrator = get_calibrator()

    result = {}

    for paper in papers:
        filename = paper.filename
        if filename not in glm_response:
            logger.warning(f"Missing score for {filename}")
            continue

        paper_data = glm_response[filename]
        detail = paper_data.get("detail", {})

        # 提取五维度分数
        dimension_scores = {
            "innovation": detail.get("innovation_score", 0),
            "technical_depth": detail.get("technical_depth_score", 0),
            "practical_value": detail.get("practical_value_score", 0),
            "experiments": detail.get("experiments_score", 0),
            "writing": detail.get("writing_score", 0)
        }

        # 获取信号
        signals_dict = None
        if paper.signals:
            signals_dict = paper.signals.model_dump()

        # 计算三体系分数
        systems = agent.calculate_systems(dimension_scores, signals_dict)

        # 校准
        calibrated, confidence = calibrator.calibrate(
            consensus_raw=systems["consensus_raw"],
            category=category,
            signals=signals_dict,
            paper_id=paper.id
        )

        # 更新detail中的systems
        detail["systems"] = {
            "A_total": systems["A_total"],
            "B_total": systems["B_total"],
            "C_total": systems["C_total"],
            "consensus_raw": systems["consensus_raw"],
            "calibrated": calibrated
        }

        # 更新confidence（如果GLM未提供）
        if "confidence" not in detail or not detail["confidence"]:
            detail["confidence"] = confidence

        # 更新total_score为calibrated
        detail["total_score"] = calibrated

        result[filename] = {
            "score": calibrated,
            "detail": detail
        }

    return result


# ========== API端点 ==========

@router.post("", response_model=Dict)
async def score_papers(
    mode: str = Form("SCORE"),
    category: Optional[str] = Form(None),
    papers_json: str = Form(...),
    session: Session = Depends(get_session)
):
    """
    SCORE模式 - 单篇或批量评分

    输入：
    - mode: "SCORE"
    - category: 可选类别（cs.CV等）
    - papers_json: JSON字符串，包含论文列表

    返回：
    - {"<filename>.pdf": {"score": int, "detail": {...}}}
    """
    try:
        # 解析papers
        import json
        papers_list = json.loads(papers_json)
        papers = [PaperIn(**p) for p in papers_list]

        # 验证批次大小
        validate_batch_size(papers)

        # 识别类别
        if not category and papers:
            category = identify_category(
                paper_id=papers[0].id,
                title=papers[0].title,
                abstract=papers[0].abstract
            )
            logger.info(f"Auto-detected category: {category}")

        # 构造输入
        scoring_input = ScoringInput(
            mode=mode,
            category=category,
            papers=papers
        )

        # 调用GLM
        client = get_scoring_glm_client(settings.glm_api_key)
        glm_response = await client.score(scoring_input)

        # 应用三体系与校准
        calibrated_result = await process_scores_with_calibration(
            glm_response, category, papers
        )

        # 保存到数据库
        score_run = ScoreRun(
            mode=mode,
            category=category,
            request_data=scoring_input.model_dump(),
            raw_scores=glm_response,
            consensus_scores={},  # 暂不单独存储
            calibrated_scores=calibrated_result,
            consistency_flags={},
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        session.add(score_run)
        session.commit()

        logger.info(f"SCORE completed: {len(calibrated_result)} papers scored")

        return calibrated_result

    except ValueError as e:
        logger.error(f"Validation error: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Scoring error: {e}")
        raise HTTPException(status_code=500, detail=f"评分失败: {str(e)}")


@router.post("/pd", response_model=Dict)
async def pairwise_duel(
    pair_ids: List[str] = Form(...),
    category: Optional[str] = Form(None),
    papers_json: str = Form(...),
    session: Session = Depends(get_session)
):
    """
    PD模式 - 两两对决

    输入：
    - pair_ids: 两个论文ID
    - category: 可选类别
    - papers_json: 论文数据

    返回：
    - 包含胜负信息的评分结果
    """
    try:
        import json
        papers_list = json.loads(papers_json)
        papers = [PaperIn(**p) for p in papers_list]

        # 验证pair
        if len(pair_ids) != 2:
            raise ValueError("PD模式需要恰好2个论文ID")

        # 过滤出pair中的论文
        pair_papers = [p for p in papers if p.id in pair_ids]
        if len(pair_papers) != 2:
            raise ValueError("未找到pair中的论文")

        # 识别类别
        if not category:
            category = identify_category(
                paper_id=pair_papers[0].id,
                title=pair_papers[0].title,
                abstract=pair_papers[0].abstract
            )

        # 调用SCORE模式获取基础分数
        scoring_input = ScoringInput(
            mode="PD",
            category=category,
            papers=pair_papers,
            pair=pair_ids
        )

        client = get_scoring_glm_client(settings.glm_api_key)
        glm_response = await client.score(scoring_input)

        # 应用校准
        calibrated_result = await process_scores_with_calibration(
            glm_response, category, pair_papers
        )

        # 确定胜负
        scores = {p.filename: calibrated_result[p.filename]["score"] for p in pair_papers}
        winner_filename = max(scores, key=scores.get)
        loser_filename = min(scores, key=scores.get)

        # 计算优势因子
        score_diff = scores[winner_filename] - scores[loser_filename]
        if score_diff <= 2:
            advantage = "tiny"
        elif score_diff <= 5:
            advantage = "small"
        elif score_diff <= 10:
            advantage = "medium"
        else:
            advantage = "large"

        # 添加对决元数据
        calibrated_result["_duel_result"] = {
            "winner": winner_filename,
            "loser": loser_filename,
            "advantage": advantage,
            "score_diff": score_diff
        }

        # 保存
        score_run = ScoreRun(
            mode="PD",
            category=category,
            request_data=scoring_input.model_dump(),
            raw_scores=glm_response,
            consensus_scores={},
            calibrated_scores=calibrated_result,
            consistency_flags={},
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        session.add(score_run)
        session.commit()

        logger.info(f"PD completed: {winner_filename} beats {loser_filename} ({advantage})")

        return calibrated_result

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"PD error: {e}")
        raise HTTPException(status_code=500, detail=f"对决失败: {str(e)}")


@router.post("/mt", response_model=Dict)
async def multi_tournament(
    group_ids: List[str] = Form(...),
    category: Optional[str] = Form(None),
    papers_json: str = Form(...),
    session: Session = Depends(get_session)
):
    """
    MT模式 - 小组赛（3-4篇）

    输入：
    - group_ids: 3-4个论文ID
    - category: 可选类别
    - papers_json: 论文数据

    返回：
    - 包含排序的评分结果
    """
    try:
        import json
        papers_list = json.loads(papers_json)
        papers = [PaperIn(**p) for p in papers_list]

        # 验证group
        if len(group_ids) not in [3, 4]:
            raise ValueError("MT模式需要3-4个论文ID")

        # 过滤group
        group_papers = [p for p in papers if p.id in group_ids]
        if len(group_papers) != len(group_ids):
            raise ValueError("未找到group中的所有论文")

        # 识别类别
        if not category:
            category = identify_category(
                paper_id=group_papers[0].id,
                title=group_papers[0].title,
                abstract=group_papers[0].abstract
            )

        # 调用评分
        scoring_input = ScoringInput(
            mode="MT",
            category=category,
            papers=group_papers,
            group=group_ids
        )

        client = get_scoring_glm_client(settings.glm_api_key)
        glm_response = await client.score(scoring_input)

        # 应用校准
        calibrated_result = await process_scores_with_calibration(
            glm_response, category, group_papers
        )

        # 排序
        scores = {p.filename: calibrated_result[p.filename]["score"] for p in group_papers}
        ordered = sorted(scores.keys(), key=lambda x: scores[x], reverse=True)

        # 晋级前1-2名
        promoted = ordered[:min(2, len(ordered))]

        # 添加元数据
        calibrated_result["_tournament_result"] = {
            "ordered": ordered,
            "promoted": promoted,
            "scores": scores
        }

        # 保存
        score_run = ScoreRun(
            mode="MT",
            category=category,
            request_data=scoring_input.model_dump(),
            raw_scores=glm_response,
            consensus_scores={},
            calibrated_scores=calibrated_result,
            consistency_flags={},
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        session.add(score_run)
        session.commit()

        logger.info(f"MT completed: {promoted} promoted from {ordered}")

        return calibrated_result

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"MT error: {e}")
        raise HTTPException(status_code=500, detail=f"小组赛失败: {str(e)}")


@router.post("/finalize", response_model=Dict)
async def finalize_ranking(
    category: str = Form(...),
    topk: int = Form(5),
    papers_json: str = Form(...),
    session: Session = Depends(get_session)
):
    """
    FINALIZE模式 - 最终排名

    输入：
    - category: 类别
    - topk: Top-K数量
    - papers_json: 论文数据（通常是各组晋级者）

    返回：
    - Top-K排名结果
    """
    try:
        import json
        papers_list = json.loads(papers_json)
        papers = [PaperIn(**p) for p in papers_list]

        # 调用评分
        scoring_input = ScoringInput(
            mode="FINALIZE",
            category=category,
            papers=papers,
            topk=topk
        )

        client = get_scoring_glm_client(settings.glm_api_key)
        glm_response = await client.score(scoring_input)

        # 应用校准
        calibrated_result = await process_scores_with_calibration(
            glm_response, category, papers
        )

        # 排序并取Top-K
        scores = {p.filename: calibrated_result[p.filename]["score"] for p in papers}
        ranked = sorted(scores.keys(), key=lambda x: scores[x], reverse=True)
        topk_papers = ranked[:topk]

        # 添加元数据
        calibrated_result["_finalize_result"] = {
            "category": category,
            "topk": topk,
            "ranked": topk_papers,
            "scores": {k: scores[k] for k in topk_papers}
        }

        # 保存
        score_run = ScoreRun(
            mode="FINALIZE",
            category=category,
            request_data=scoring_input.model_dump(),
            raw_scores=glm_response,
            consensus_scores={},
            calibrated_scores=calibrated_result,
            consistency_flags={},
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        session.add(score_run)
        session.commit()

        logger.info(f"FINALIZE completed: Top-{topk} in {category}")

        return calibrated_result

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"FINALIZE error: {e}")
        raise HTTPException(status_code=500, detail=f"最终排名失败: {str(e)}")


@router.get("/calibrator/config")
async def get_calibrator_config():
    """
    获取校准器配置

    返回：
    - 各类别的先验配置
    """
    calibrator = get_calibrator()
    config = calibrator.get_config()
    return config


@router.put("/calibrator/config")
async def update_calibrator_config(
    updates: Dict
):
    """
    更新校准器配置（需鉴权）

    输入：
    - 配置更新字典

    返回：
    - 更新后的配置
    """
    try:
        calibrator = get_calibrator()
        calibrator.update_config(updates)

        logger.info(f"Calibrator config updated: {updates.keys()}")

        return {
            "success": True,
            "updated": list(updates.keys()),
            "config": calibrator.get_config()
        }

    except Exception as e:
        logger.error(f"Config update error: {e}")
        raise HTTPException(status_code=500, detail=f"配置更新失败: {str(e)}")
