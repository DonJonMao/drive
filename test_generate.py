import asyncio
import sys
import os
from llm_service import LLMService
from generate import generate

async def main():
    try:
        # 导入test模块中的get_log_content函数
        sys.path.append(os.path.dirname(os.path.abspath(__file__)))
        from test import get_log_content
        
        # 获取日志内容
        log_content = get_log_content()
        
        # 初始化LLMService
        llm_service = LLMService(
            api_url=os.environ.get("VLLM_API_URL", "http://127.0.0.1:8045/v1"),
            default_model=os.environ.get("VLLM_MODEL", "qwen3-32b-judge"),
            timeout=300  # 设置超时时间
        )
        
        # 调用generate函数处理日志内容
        response = await generate(log_content, llm_service)
        
        print("\n大模型分析结果:")
        print(response)
        
    except Exception as e:
        print(f"执行过程中出现错误: {e}")

if __name__ == "__main__":
    asyncio.run(main())
