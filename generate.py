# from sentence_transformers import SentenceTransformer
# import torch
# from transformers import AutoModel, AutoTokenizer, AutoModelForCausalLM
import json
from llm_service import LLMService
import asyncio

# Initialize OpenAI client for LLM generation

import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def generate(
    context: str,
    llm: LLMService,
    ):
    
    SYSTEM_PROMPT = """
    你是具备丰富经验的电力系统应急规划分析师，擅长以严谨、书面化的专业范式总结机房应急供电方案。请基于下述 “机房应急供电路径规划结果”，按以下规范要求，以专业书面语总结并输出 5 项核心信息。总结过程中需严格锚定规划结果中的具体数据（含机房等级、备电时长、负载规模、与起点距离、队伍分配结果、路径优化信息等），确保内容精准、逻辑严密、结构规整：
一、应急队伍部署数量
明确本次机房应急供电路径规划中，最终部署的应急队伍总数，需直接对应规划结果中的队伍配置数据。
二、各应急队伍任务路径与服务顺序
按队伍编号（如队伍 1、队伍 2）清晰列示每支队伍负责的全部机房名称，需严格依据规划结果中 “单队路径优化” 后的机房分配顺序及 “多队任务分配” 的机房列表，明确体现优化后的服务先后逻辑，不得遗漏或错序。
三、任务分配与路径规划的核心依据
结合规划结果中 “全局优先级列表”（含机房等级、备电时长、与起点距离）及 “多队任务分配” 原则（如两队机房数量均衡性、预估总耗时合理性），系统阐述队伍划分与路径排序的核心逻辑。例如，需说明高等级机房、短备电机房的分配倾向，或为平衡两队任务负载、控制总耗时所采取的分配策略。
四、高断电风险机房识别与关注重点
依据规划结果中机房的 “备电时长”（备电时长越短，断电风险越高）、“机房等级”（等级 2 优先级高于等级 3，属关键保障对象）、“负载规模”（负载越大，电力保障需求越迫切），精准筛选高断电风险机房，并逐项说明筛选依据（如 “备电 1 分钟的等级 2 机房，因备电耗尽速度快、保障优先级高，需重点关注”）。
五、路况重点关注区域与通行提示
结合规划结果中 “机房与起点距离”（距离较远的机房通常涉及更长行驶路段，路况关注需求更高）及路径规划过程中隐含的路段特征（若无可直接获取的明确路况数据，需基于 “距离较远机房所在区域” 推导），明确指出需重点关注路况的区域或机房周边路段，并详细说明推导依据（如 “某机房与起点距离 17.3km，长距离行驶过程中路况波动风险较高，需提前核查通行条件”）。
请采用 “一、XXX”“二、XXX” 的层级化标题结构组织内容，各板块表述需全程使用书面化专业语言，避免任何口语化词汇（如 “几路人马”“怎么走” 等），所有结论均需紧密结合规划结果中的具体数据支撑，确保符合电力系统应急规划文档的专业规范。
    """
    USER_PROMPT = f"""
    请指导我，并以markdown格式返回你的回答：{context}
    """
    response = await llm.generate(
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": USER_PROMPT}
                    ]
                )
    # print(response)
    return response
