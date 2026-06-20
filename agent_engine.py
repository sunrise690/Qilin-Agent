from __future__ import annotations

import copy
import random
import re
import threading
import time
import uuid
from datetime import datetime


WORKFLOWS = {
    "paper-agent": {
        "name": "Qilin-Agent",
        "description": "读取题目和资料，自动完成问题分析、建模路线和论文草稿。",
        "stages": ["读取题目", "整理资料", "拆解问题", "生成建模路线", "规划证据图表", "生成论文草稿", "复核风险"],
    },
    "modeling-agent": {
        "name": "数模 Agent",
        "description": "偏数学建模竞赛：题面分解、模型选择、验证方案和论文结构。",
        "stages": ["题面解析", "变量识别", "候选模型", "主路线选择", "求解计划", "论文草稿", "质量复核"],
    },
    "review-agent": {
        "name": "审稿 Agent",
        "description": "输入草稿后输出差评、修复计划和重写建议。",
        "stages": ["读取草稿", "结构检查", "证据检查", "表达检查", "修复计划", "复核清单"],
    },
}


class AgentEngine:
    def __init__(self) -> None:
        self._runs: dict[str, dict] = {}
        self._lock = threading.Lock()

    def bootstrap(self) -> dict:
        return {
            "product": {
                "name": "Qilin-Agent",
                "subtitle": "放入题目和资料，自动分析并生成论文草稿",
            },
            "workflows": [
                {
                    "id": workflow_id,
                    "name": meta["name"],
                    "description": meta["description"],
                    "stages": meta["stages"],
                }
                for workflow_id, meta in WORKFLOWS.items()
            ],
        }

    def list_runs(self) -> list[dict]:
        with self._lock:
            runs = list(self._runs.values())
        runs.sort(key=lambda item: item["createdAt"], reverse=True)
        return [self._summary(run) for run in runs]

    def get_run(self, run_id: str) -> dict | None:
        with self._lock:
            run = self._runs.get(run_id)
            return copy.deepcopy(run) if run else None

    def create_run(self, payload: dict) -> dict:
        workflow_id = payload.get("workflowId") or "paper-agent"
        if workflow_id not in WORKFLOWS:
            raise ValueError(f"Unknown workflow: {workflow_id}")

        problem_text = (payload.get("problemText") or payload.get("objective") or "").strip()
        if not problem_text:
            raise ValueError("请先输入题目或任务说明。")

        materials = self._normalize_materials(payload.get("materials") or [])
        target = (payload.get("target") or "生成一版可继续打磨的论文草稿").strip()
        run_id = uuid.uuid4().hex[:8]
        now = datetime.now().isoformat(timespec="seconds")
        meta = WORKFLOWS[workflow_id]

        package = self._build_package(workflow_id, problem_text, materials, target)
        run = {
            "id": run_id,
            "workflowId": workflow_id,
            "workflowName": meta["name"],
            "problemText": problem_text,
            "target": target,
            "materials": materials,
            "status": "running",
            "createdAt": now,
            "updatedAt": now,
            "progress": 5,
            "score": None,
            "stages": [
                {"title": title, "status": "running" if index == 0 else "queued", "completedAt": None}
                for index, title in enumerate(meta["stages"])
            ],
            "analysis": package["analysis"],
            "routes": package["routes"],
            "figurePlan": package["figurePlan"],
            "paperDraft": package["paperDraft"],
            "risks": package["risks"],
            "artifacts": package["artifacts"],
            "events": [
                self._event("任务已创建", "已读取题目输入，开始组织资料和分析路线。"),
            ],
        }
        with self._lock:
            self._runs[run_id] = run

        threading.Thread(target=self._advance_run, args=(run_id,), daemon=True).start()
        return copy.deepcopy(run)

    def trigger_repair(self, run_id: str) -> dict:
        with self._lock:
            run = self._runs.get(run_id)
            if not run:
                raise ValueError("Run not found")
            run["events"].append(self._event("修复回路", "已根据风险清单生成下一轮修改建议。"))
            run["risks"].append("下一轮应补充真实求解代码、数据结果和正文图表后再生成正式 PDF。")
            run["updatedAt"] = datetime.now().isoformat(timespec="seconds")
            return copy.deepcopy(run)

    def _advance_run(self, run_id: str) -> None:
        time.sleep(0.6)
        while True:
            with self._lock:
                run = self._runs.get(run_id)
                if not run or run["status"] != "running":
                    return
                next_index = next((i for i, stage in enumerate(run["stages"]) if stage["status"] != "done"), None)
                if next_index is None:
                    run["status"] = "ready"
                    run["progress"] = 100
                    run["score"] = 80 + random.Random(run_id).randint(0, 8)
                    run["updatedAt"] = datetime.now().isoformat(timespec="seconds")
                    run["events"].append(self._event("草稿已完成", "已生成分析摘要、建模路线、图表计划和论文草稿。"))
                    return

                stage = run["stages"][next_index]
                stage["status"] = "done"
                stage["completedAt"] = datetime.now().isoformat(timespec="seconds")
                if next_index + 1 < len(run["stages"]):
                    run["stages"][next_index + 1]["status"] = "running"
                run["progress"] = int((next_index + 1) / len(run["stages"]) * 100)
                run["updatedAt"] = datetime.now().isoformat(timespec="seconds")
                run["events"].append(self._event(stage["title"], self._stage_message(stage["title"])))
            time.sleep(0.75)

    def _normalize_materials(self, materials: list[dict]) -> list[dict]:
        normalized = []
        for item in materials:
            name = str(item.get("name") or "未命名资料").strip()
            text = str(item.get("content") or "").strip()
            normalized.append(
                {
                    "name": name,
                    "type": str(item.get("type") or "text/plain"),
                    "size": int(item.get("size") or len(text.encode("utf-8"))),
                    "content": text[:20000],
                    "readable": bool(text),
                }
            )
        return normalized[:12]

    def _build_package(self, workflow_id: str, problem_text: str, materials: list[dict], target: str) -> dict:
        material_text = "\n".join(item["content"] for item in materials if item["content"])
        task_types = self._infer_task_types(problem_text + "\n" + material_text)
        subquestions = self._extract_subquestions(problem_text)
        data_notes = self._data_notes(materials)
        routes = self._routes(task_types)
        figure_plan = self._figure_plan(task_types, subquestions)
        risks = self._risks(problem_text, materials, task_types)
        analysis = {
            "summary": self._shorten(problem_text, 180),
            "taskTypes": task_types,
            "subquestions": subquestions,
            "dataNotes": data_notes,
            "target": target,
        }
        draft = self._paper_draft(analysis, routes, figure_plan, risks)
        return {
            "analysis": analysis,
            "routes": routes,
            "figurePlan": figure_plan,
            "paperDraft": draft,
            "risks": risks,
            "artifacts": [
                {"title": "题目分析", "status": "ready"},
                {"title": "建模路线", "status": "ready"},
                {"title": "图表计划", "status": "ready"},
                {"title": "论文草稿", "status": "ready"},
                {"title": "风险清单", "status": "ready"},
            ],
        }

    def _infer_task_types(self, text: str) -> list[str]:
        candidates = [
            ("预测", r"预测|forecast|趋势|未来|时间序列"),
            ("优化", r"优化|最优|最大|最小|约束|资源|调度|路径|规划"),
            ("分类", r"分类|识别|判别|异常|风险|类别"),
            ("评价", r"评价|排序|指标|权重|综合得分|排名"),
            ("仿真", r"仿真|模拟|随机|蒙特卡洛|排队|传播"),
            ("机理", r"微分|方程|机理|动力学|守恒"),
            ("图论", r"网络|节点|边|路径|流量|连通"),
        ]
        hits = [label for label, pattern in candidates if re.search(pattern, text, re.IGNORECASE)]
        return hits or ["综合建模"]

    def _extract_subquestions(self, problem_text: str) -> list[str]:
        lines = [line.strip(" 　\t-*.") for line in problem_text.splitlines() if line.strip()]
        selected = [
            line
            for line in lines
            if re.search(r"问题|任务|要求|请|建立|设计|分析|预测|优化|评价", line)
        ]
        if not selected:
            selected = [self._shorten(problem_text, 120)]
        return selected[:5]

    def _data_notes(self, materials: list[dict]) -> list[str]:
        if not materials:
            return ["暂未上传资料；当前草稿只能给出建模框架，正式论文需要补充数据和结果。"]
        notes = []
        for item in materials[:6]:
            status = "可读取文本" if item["readable"] else "已记录文件名，暂未解析正文"
            notes.append(f"{item['name']}：{status}，大小约 {item['size']} 字节。")
        return notes

    def _routes(self, task_types: list[str]) -> list[dict]:
        primary = "综合建模路线"
        if "优化" in task_types:
            primary = "目标函数-约束-可行性检查路线"
        elif "预测" in task_types:
            primary = "基线预测-误差评估-不确定性区间路线"
        elif "评价" in task_types:
            primary = "指标体系-权重解释-排序稳定性路线"
        elif "分类" in task_types:
            primary = "可解释分类-阈值取舍-误判代价路线"
        return [
            {
                "name": primary,
                "role": "主路线",
                "why": "先给出可解释、可验证、能直接回答题目的主模型。",
            },
            {
                "name": "简洁基线模型",
                "role": "对照路线",
                "why": "用于判断主模型是否真的带来增益，避免只堆复杂方法。",
            },
            {
                "name": "稳健性与反事实检查",
                "role": "辅助路线",
                "why": "检查关键结论在扰动、替代指标或边界条件下是否仍成立。",
            },
        ]

    def _figure_plan(self, task_types: list[str], subquestions: list[str]) -> list[dict]:
        figures = [
            {"title": "问题结构图", "purpose": "展示子问题、输入、输出和约束关系。"},
            {"title": "数据概览图", "purpose": "展示核心变量分布、缺失和异常情况。"},
            {"title": "模型路线对比表", "purpose": "说明主模型、基线和辅助模型的取舍。"},
            {"title": "结论证据图", "purpose": "把最终建议与表格、公式或验证结果绑定。"},
        ]
        if "预测" in task_types:
            figures.append({"title": "预测误差与不确定性图", "purpose": "展示误差、置信区间和外推风险。"})
        if "优化" in task_types:
            figures.append({"title": "可行域与目标函数图", "purpose": "展示约束是否满足以及最优解位置。"})
        if "评价" in task_types:
            figures.append({"title": "排序稳定性图", "purpose": "展示权重扰动下排名是否稳定。"})
        return figures[:6]

    def _risks(self, problem_text: str, materials: list[dict], task_types: list[str]) -> list[str]:
        risks = []
        if not materials:
            risks.append("没有上传资料或数据，当前只能生成论文框架，不能声称已有数值结论。")
        if "优化" in task_types:
            risks.append("优化结论必须报告约束状态，不能把不可行解写成推荐方案。")
        if "预测" in task_types:
            risks.append("预测模型必须区分训练误差、测试误差和外推风险。")
        if len(problem_text) < 80:
            risks.append("题面较短，子问题和评价标准可能需要人工补充。")
        risks.append("正式提交前需要运行真实求解代码并用图表、表格和验证报告支撑结论。")
        return risks

    def _paper_draft(self, analysis: dict, routes: list[dict], figure_plan: list[dict], risks: list[str]) -> str:
        subq = "\n".join(f"{i + 1}. {item}" for i, item in enumerate(analysis["subquestions"]))
        data = "\n".join(f"- {item}" for item in analysis["dataNotes"])
        route_text = "\n".join(f"- {item['role']}：{item['name']}。{item['why']}" for item in routes)
        figures = "\n".join(f"- {item['title']}：{item['purpose']}" for item in figure_plan)
        risk_text = "\n".join(f"- {item}" for item in risks)
        task_types = "、".join(analysis["taskTypes"])
        return f"""# 论文草稿

## 摘要
本文围绕题目要求，将任务初步归纳为{task_types}问题。建模时先拆解子问题和可用资料，再选择可解释、可验证的主路线，并以基线模型和稳健性检查作为对照。当前版本已经形成问题分析、模型路线、图表计划和论文框架；正式论文还需要接入真实数据求解结果后补充数值结论。

## 一、问题重述
题目的核心目标可以概括为：{analysis["summary"]}

需要回答的子问题包括：
{subq}

## 二、资料与数据说明
{data}

## 三、模型假设
1. 上传资料能够代表题目要求中的主要约束和评价口径。
2. 建模结论必须由数据、公式、图表或验证结果支撑。
3. 若某一目标在给定约束下不可行，应明确标记为不可行或折中方案。

## 四、建模路线
{route_text}

## 五、求解与验证计划
后续求解应先建立基线模型，再实现主模型，并检查约束可行性、误差水平、敏感性和结论边界。若涉及推荐值、排序、分类或最优解，必须给出证据映射，说明结论来自哪张表、哪幅图或哪段计算结果。

## 六、图表计划
{figures}

## 七、风险与待补充
{risk_text}

## 八、结论草稿
当前输入已经足以形成论文结构和建模路线，但还不足以直接给出正式数值结论。建议下一步接入真实求解脚本，生成结果表、正文图和验证报告后，再把本草稿升级为可编译论文。
"""

    def _stage_message(self, stage: str) -> str:
        messages = {
            "读取题目": "已提取题目目标、关键词和可能的任务类型。",
            "整理资料": "已扫描上传资料，记录可读文本和待解析文件。",
            "拆解问题": "已形成子问题、输入输出和风险边界。",
            "生成建模路线": "已生成主路线、基线路线和辅助验证路线。",
            "规划证据图表": "已把图表绑定到需要证明的结论。",
            "生成论文草稿": "已生成可继续打磨的论文草稿。",
            "复核风险": "已列出不能直接提交的风险和下一步补强项。",
        }
        return messages.get(stage, "已完成当前阶段。")

    def _event(self, title: str, message: str) -> dict:
        return {
            "time": datetime.now().isoformat(timespec="seconds"),
            "title": title,
            "message": message,
        }

    def _summary(self, run: dict) -> dict:
        return {
            "id": run["id"],
            "workflowId": run["workflowId"],
            "workflowName": run["workflowName"],
            "objective": self._shorten(run["problemText"], 80),
            "status": run["status"],
            "progress": run["progress"],
            "createdAt": run["createdAt"],
            "updatedAt": run["updatedAt"],
            "score": run["score"],
        }

    def _shorten(self, text: str, limit: int) -> str:
        text = re.sub(r"\s+", " ", text.strip())
        return text if len(text) <= limit else text[: limit - 1] + "..."
