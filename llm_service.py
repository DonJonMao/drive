"""
LLM服务实现
提供大语言模型服务，封装各种推理引擎客户端
支持vLLM、LMStudio等多种引擎
使用settings.py中的配置能力，避免硬编码
"""
import json
import logging
import asyncio
import os
import sys
import hashlib
from typing import Dict, Any, List, Optional, Union, Callable, AsyncGenerator, Type, ClassVar

def get_vllm_config():
        return {
            "model": os.environ.get("VLLM_MODEL") or os.environ.get("LLM_MODEL", "qwen3-32b-judge"),
            "api_url": os.environ.get("VLLM_API_URL") or os.environ.get("LLM_ENDPOINT", "http://127.0.0.1:8045/v1"),
            "temperature": float(os.environ.get("VLLM_TEMPERATURE", "0.3")),
            "max_tokens": int(os.environ.get("VLLM_MAX_TOKENS", "4096")),  # 修改为4096，适应16384上下文限制
            "top_p": float(os.environ.get("VLLM_TOP_P", "0.95")),
            "timeout": int(os.environ.get("VLLM_TIMEOUT", "300"))
        }
        

# 修复导入路径问题
try:
    from vllm_client import VLLMClient
except ImportError:
    from vllm_client import VLLMClient

logger = logging.getLogger("agno.models.llm_service")

class LLMService:
    """
    LLM服务
    封装vLLM客户端，提供高级接口
    """
    # 类变量，存储引擎类型到配置函数的映射
    _config_getters: ClassVar[Dict[str, Callable[[], Dict[str, Any]]]] = {
        "vllm": get_vllm_config,
    }
    
    def __init__(
        self,
        api_url: Optional[str] = None,
        default_model: Optional[str] = None,
        timeout: Optional[float] = None,
        max_retries: int = 5,
        cache_dir: Optional[str] = None,
        system_prompt: Optional[str] = None,
        engine_type: str = "vllm"  # 新增参数，指定引擎类型
    ):
        """
        初始化LLM服务
        
        Args:
            api_url: LLM服务API地址，如果未指定则从配置获取
            default_model: 默认使用的模型名称，如果未指定则从配置获取
            timeout: API请求超时时间(秒)，如果未指定则从配置获取
            max_retries: 最大重试次数
            cache_dir: 缓存目录，用于缓存响应
            system_prompt: 系统提示，用于初始化客户端
            engine_type: 引擎类型，支持"vllm"、"lmstudio"、"ollama"
        """
        # 根据引擎类型获取配置
        self.engine_type = engine_type
        config = self._get_engine_config(engine_type)
        
        # 使用配置或参数设置属性
        self.api_url = api_url or config.get("api_url") or config.get("url") or os.environ.get("LLM_ENDPOINT", "http://127.0.0.1:6006/v1")
        self.default_model = default_model or config.get("model") or os.environ.get("LLM_MODEL", "Qwen2.5-7B")
        self.timeout = timeout or config.get("timeout", 60.0)
        self.cache_dir = cache_dir
        
        # 默认使用vLLM
        self.client = VLLMClient(
            api_url=self.api_url,
            default_model=self.default_model,
            timeout=self.timeout,
            max_retries=max_retries
        )
        self.model_type = "vllm"
        
        # 初始化缓存
        self._cache = {}
        
        if self.cache_dir:
            os.makedirs(self.cache_dir, exist_ok=True)
        
        logger.info(f"LLM服务已初始化，引擎类型: {self.engine_type}，API: {self.api_url}，默认模型: {self.default_model}")
    
    def _get_engine_config(self, engine_type: str) -> Dict[str, Any]:
        """获取引擎配置
        
        Args:
            engine_type: 引擎类型
            
        Returns:
            引擎配置字典
        """
        if engine_type in self._config_getters:
            try:
                return self._config_getters[engine_type]()
            except Exception as e:
                logger.warning(f"获取{engine_type}配置失败: {str(e)}，将使用默认配置")
        return {}
    
    def _generate_cache_key(self, 
                          messages: List[Dict[str, str]], 
                          model: Optional[str] = None,
                          temperature: Optional[float] = None,
                          max_tokens: Optional[int] = None,
                          **kwargs) -> str:
        """
        生成缓存键
        
        Args:
            messages: 消息列表
            model: 模型名称
            temperature: 温度参数
            max_tokens: 最大生成token数
            **kwargs: 其他参数
            
        Returns:
            缓存键
        """
        # 创建一个唯一的缓存键，包含所有相关参数
        key_dict = {
            "messages": messages,
            "model": model or self.default_model,
            "temperature": temperature,
            "max_tokens": max_tokens
        }
        
        # 添加其他参数
        for k, v in kwargs.items():
            if isinstance(v, (str, int, float, bool)) or v is None:
                key_dict[k] = v
        
        # 序列化并生成哈希值
        key_str = json.dumps(key_dict, sort_keys=True)
        return hashlib.md5(key_str.encode('utf-8')).hexdigest()
    
    @staticmethod
    def create(engine_type: str = "vllm", **kwargs) -> "LLMService":
        """
        创建LLM服务实例
        
        Args:
            engine_type: 引擎类型，支持"vllm"、"lmstudio"、"ollama"
            **kwargs: 其他参数，将传递给LLMService构造函数
            
        Returns:
            LLMService实例
        """
        return LLMService(engine_type=engine_type, **kwargs)

    @staticmethod
    def create_vllm(**kwargs) -> "LLMService":
        """创建vLLM服务实例"""
        return LLMService.create(engine_type="vllm", **kwargs)

        
    async def generate(self, 
                messages: List[Dict[str, str]], 
                model: Optional[str] = None,
                temperature: Optional[float] = None,
                max_tokens: Optional[int] = None,
                stop: Optional[List[str]] = None,
                stream: bool = False,
                cache_key: Optional[str] = None,
                **kwargs) -> Union[str, AsyncGenerator[str, None]]:
        """
        生成文本响应
        
        Args:
            messages: 消息列表
            model: 模型名称，如果为None则使用默认模型
            temperature: 温度参数，如果为None则使用配置中的值
            max_tokens: 最大生成token数，如果为None则使用配置中的值
            stop: 停止生成的标记列表
            stream: 是否使用流式响应
            cache_key: 缓存键，如果为None则自动生成
            **kwargs: 其他参数
            
        Returns:
            生成的文本或文本流
        """
        # 如果启用流式响应，则直接调用流式接口
        if stream:
            return self._generate_stream(
                messages=messages,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                stop=stop,
                **kwargs
            )
        
        # 获取引擎配置
        config = self._get_engine_config(self.engine_type)
        
        # 使用缓存
        if not stream and self.cache_dir and not cache_key:
            cache_key = self._generate_cache_key(
                messages=messages,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs
            )
            
            cached_result = self._check_cache(cache_key)
            if cached_result:
                logger.info(f"使用缓存的响应，缓存键: {cache_key}")
                return cached_result
        
        # 使用默认模型（如果未指定）
        if not model:
            model = self.default_model
            
        # 使用配置中的参数（如果未指定）
        if temperature is None:
            temperature = config.get("temperature", 0.7)
        if max_tokens is None:
            max_tokens = config.get("max_tokens", 4096)  # 修改默认值为4096
        
        # 调用vLLM API
        if "qwen3" in str(model).lower() and "chat_template_kwargs" not in kwargs:
            kwargs["chat_template_kwargs"] = {"enable_thinking": False}

        response = await self.client.chat_completion(
            messages=messages,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            **kwargs
        )
        
        print("调用大模型结束")

        # 提取响应文本
        if isinstance(response, dict):
            response_text = response.get("choices", [{}])[0].get("message", {}).get("content", "")
        else:
            response_text = str(response)

        response_text = self._strip_thinking_block(response_text)

        print("响应文本:", response_text)    
        # 缓存结果（同时更新内存缓存和文件缓存）
        if cache_key:
            self._cache[cache_key] = response_text
            if self.cache_dir:
                self._cache_result(cache_key, response_text)
            
        return response_text

    @staticmethod
    def _strip_thinking_block(text: str) -> str:
        """Remove Qwen-style thinking blocks if an upstream server emits them."""
        if not isinstance(text, str):
            return text
        stripped = text.strip()
        if stripped.startswith("<think>") and "</think>" in stripped:
            return stripped.split("</think>", 1)[1].strip()
        return text
    
    async def _generate_stream(self, 
                             messages: List[Dict[str, str]], 
                             model: Optional[str] = None,
                             temperature: Optional[float] = None,
                             max_tokens: Optional[int] = None,
                             stop: Optional[List[str]] = None,
                             **kwargs) -> AsyncGenerator[str, None]:
        """
        流式生成文本响应
        
        Args:
            messages: 消息列表
            model: 模型名称，如果为None则使用默认模型
            temperature: 温度参数，如果为None则使用默认值
            max_tokens: 最大生成token数，如果为None则使用默认值
            stop: 停止词列表
            **kwargs: 其他参数
            
        Returns:
            生成文本的异步生成器
        """
        # 使用默认模型（如果未指定）
        try:
            # 直接使用VLLMClient的流式生成器
            stream_generator = await self.client.generate(
                messages=messages, 
                model=model, 
                temperature=temperature, 
                max_tokens=max_tokens, 
                stream=True, 
                stop=stop, 
                **kwargs
            )
            
            # 如果返回的是异步生成器，直接使用
            if isinstance(stream_generator, AsyncGenerator):
                async for chunk in stream_generator:
                    if chunk:
                        yield chunk
            # 兼容旧版本的响应格式
            elif isinstance(stream_generator, dict):
                # 处理流式响应
                if "choices" in stream_generator and len(stream_generator["choices"]) > 0:
                    # 如果是标准OpenAI格式的流式响应
                    for choice in stream_generator["choices"]:
                        if "delta" in choice and "content" in choice["delta"]:
                            content = choice["delta"]["content"]
                            if content:
                                yield content
                # 如果响应中包含原始响应对象，则处理SSE流
                elif "_response" in stream_generator:
                    async for chunk in self._process_sse_stream(stream_generator["_response"]):
                        if chunk:
                            yield chunk
        except Exception as e:
            logger.error(f"流式生成错误: {str(e)}")
            yield f"[流处理错误: {str(e)}]"
    
    async def _process_sse_stream(self, response) -> AsyncGenerator[str, None]:
        """处理SSE格式的流式响应
        
        Args:
            response: 原始响应对象
            
        Returns:
            文本片段的异步生成器
        """
        try:
            # 使用text/event-stream内容类型处理响应
            buffer = ""
            async for chunk in response.aiter_text():
                buffer += chunk
                
                # 按行处理缓冲区
                lines = buffer.split('\n')
                buffer = lines.pop()  # 保留最后一个可能不完整的行
                
                for line in lines:
                    line = line.strip()
                    if not line:
                        continue
                        
                    # 处理SSE格式数据
                    if line.startswith('data: '):
                        data = line[6:]  # 移除'data: '前缀
                        
                        # 处理流结束标志
                        if data == '[DONE]':
                            continue
                        
                        try:
                            # 解析JSON数据
                            json_data = json.loads(data)
                            
                            # 提取内容
                            if "choices" in json_data and len(json_data["choices"]) > 0:
                                choice = json_data["choices"][0]
                                if "delta" in choice and "content" in choice["delta"]:
                                    content = choice["delta"]["content"]
                                    if content:
                                        yield content
                        except json.JSONDecodeError as e:
                            logger.error(f"解析JSON响应失败: {str(e)}, data: {data}")
            
            # 处理最后可能剩余的数据
            if buffer.strip():
                if buffer.startswith('data: '):
                    data = buffer[6:].strip()
                    if data and data != '[DONE]':
                        try:
                            json_data = json.loads(data)
                            if "choices" in json_data and len(json_data["choices"]) > 0:
                                choice = json_data["choices"][0]
                                if "delta" in choice and "content" in choice["delta"]:
                                    content = choice["delta"]["content"]
                                    if content:
                                        yield content
                        except json.JSONDecodeError:
                            pass
                            
        except Exception as e:
            logger.error(f"处理SSE流时出错: {str(e)}")
            yield f"[流处理错误: {str(e)}]"
    
    async def generate_json(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 32768,
        json_schema: Optional[Dict[str, Any]] = None,
        cache_key: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        生成JSON格式的响应
        
        Args:
            messages: 对话消息列表
            model: 模型名称
            temperature: 温度
            max_tokens: 最大令牌数
            json_schema: JSON模式定义
            cache_key: 缓存键
            **kwargs: 其他参数
        
        Returns:
            生成的JSON对象
        """
        # 生成缓存键（如果未提供）
        if not cache_key and self.cache_dir:
            cache_key = self._generate_cache_key(
                messages=messages,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                json_schema=json_schema,
                **kwargs
            )
        
        # 检查缓存
        if cache_key:
            # 检查内存缓存
            if cache_key in self._cache:
                try:
                    return json.loads(self._cache[cache_key])
                except json.JSONDecodeError:
                    logger.warning(f"内存缓存的结果不是有效的JSON，将重新生成，缓存键: {cache_key}")
            
            # 检查文件缓存
            if self.cache_dir:
                cached_result = self._check_cache(cache_key)
                if cached_result:
                    try:
                        return json.loads(cached_result)
                    except json.JSONDecodeError:
                        logger.warning(f"缓存的结果不是有效的JSON，将重新生成，缓存键: {cache_key}")
        
        # JSON生成不能使用流式处理，因为需要完整的JSON响应
        response = await self.client.chat_completion(
            messages=messages,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=False,  # 强制不使用流式处理
            response_format={"type": "json_object", "schema": json_schema},
            **kwargs
        )
        
        text = response["choices"][0]["message"]["content"]
        try:
            data = json.loads(text)
            # 缓存结果
            if cache_key:
                self._cache[cache_key] = text
                if self.cache_dir:
                    self._cache_result(cache_key, text)
            return data
        except json.JSONDecodeError as e:
            logger.error(f"解析JSON失败: {str(e)}")
            raise Exception("LLM未返回有效的JSON")
    
    async def classify(
        self,
        text: str,
        categories: List[str],
        model: Optional[str] = None,
        temperature: float = 0.7,
        cache_key: Optional[str] = None
    ) -> Dict[str, float]:
        """
        文本分类，返回每个类别的概率
        
        Args:
            text: 要分类的文本
            categories: 类别列表
            model: 模型名称
            temperature: 温度
            cache_key: 缓存键
        
        Returns:
            每个类别的概率字典
        """
        prompt = f"""对以下文本进行分类，选择最匹配的类别:

文本: "{text}"

类别:
{chr(10).join([f"- {cat}" for cat in categories])}

请以JSON格式返回每个类别的匹配概率(0.0到1.0)。例如:
{{
  "类别1": 0.8,
  "类别2": 0.2,
  ...
}}

只返回JSON，不要包含任何其他文本。所有概率之和应为1.0。
"""
        
        messages = [{"role": "user", "content": prompt}]
        result = await self.generate_json(
            messages=messages,
            model=model,
            temperature=temperature,
            cache_key=cache_key
        )
        
        normalized = {}
        total = 0.0
        
        for cat in categories:
            prob = float(result.get(cat, 0.0))
            if prob < 0.0:
                prob = 0.0
            normalized[cat] = prob
            total += prob
        
        if total > 0:
            for cat in normalized:
                normalized[cat] /= total
        else:
            for cat in normalized:
                normalized[cat] = 1.0 / len(categories)
        
        return normalized
    
    async def generate_embeddings(
        self,
        texts: Union[str, List[str]],
        model: Optional[str] = None,
        cache_key: Optional[str] = None
    ) -> Union[List[float], List[List[float]]]:
        """
        生成文本嵌入向量
        
        Args:
            texts: 单个文本或文本列表
            model: 模型名称
            cache_key: 缓存键
        
        Returns:
            单个向量或向量列表
        """
        is_single = isinstance(texts, str)
        if is_single:
            texts = [texts]
        
        if cache_key and self.cache_dir:
            cached_result = self._check_cache(cache_key)
            if cached_result:
                try:
                    embeddings = json.loads(cached_result)
                    return embeddings[0] if is_single else embeddings
                except json.JSONDecodeError:
                    logger.warning(f"缓存的结果不是有效的JSON，将重新生成，缓存键: {cache_key}")
        
        response = await self.client.get_embeddings(texts)
        
        try:
            data = response.get("data", [])
            embeddings = [item.get("embedding") for item in data]
            
            if cache_key and self.cache_dir:
                self._cache_result(cache_key, json.dumps(embeddings))
            
            return embeddings[0] if is_single else embeddings
        except (KeyError, IndexError) as e:
            logger.error(f"解析嵌入响应失败: {str(e)}")
            raise Exception("解析嵌入响应失败")
    
    def _check_cache(self, key: str) -> Optional[str]:
        """
        检查文件缓存
        
        Args:
            key: 缓存键
        
        Returns:
            缓存的结果或None
        """
        if not self.cache_dir:
            return None
        
        cache_file = os.path.join(self.cache_dir, f"{key}.json")
        if os.path.exists(cache_file):
            try:
                with open(cache_file, "r", encoding="utf-8") as f:
                    return f.read()
            except Exception as e:
                logger.warning(f"读取缓存失败: {str(e)}")
        
        return None
    
    def _cache_result(self, key: str, result: str) -> None:
        """
        缓存结果到文件
        
        Args:
            key: 缓存键
            result: 要缓存的结果
        """
        if not self.cache_dir:
            return
        
        try:
            cache_file = os.path.join(self.cache_dir, f"{key}.json")
            with open(cache_file, "w", encoding="utf-8") as f:
                f.write(result)
        except Exception as e:
            logger.warning(f"写入缓存失败: {str(e)}")
    
    async def health_check(self) -> bool:
        """
        健康检查
        
        Returns:
            服务是否健康
        """
        return await self.client.health_check()
