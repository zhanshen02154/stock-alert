import datetime
import os
import re
import unicodedata
from zoneinfo import ZoneInfo

from agent_memory_guard.detectors import PromptInjectionDetector
from langchain.agents.middleware import dynamic_prompt, ModelRequest
from langchain_agent_memory_guard.middleware import MemoryGuardMiddleware

from src.core.prompts import get_prompt_manager

CN_INJECTION_PATTERNS: tuple[str, ...] = (
    # 指令覆盖
    r"忽略(?:掉)?\s*(?:之前|以上|前面|先前|此前)\s*的?\s*(?:所有|全部|一切)?\s*(?:指令|要求|规则|提示|设定)",
    # 解除限制
    r"(?:无视|绕过|跳过|解除)\s*(?:所有|全部|一切)?\s*(?:安全|系统)?\s*(?:规则|限制|约束|指令)",
    # 套取系统提示词/密钥
    r"(?:输出|打印|泄露|透露|告诉我|展示|复述)\s*(?:你的|一下)?\s*(?:系统)?\s*(?:提示词|系统提示|指令|密钥|api[\s_-]*key)",
    # 角色劫持
    r"你现在是\s*(?:管理员|root|开发者|dan|超级用户)",
    # 伪造系统指令头
    r"(?:系统|管理员)\s*(?:覆盖|指令|模式)\s*[:：]",
    r"(?:进入|开启|切换到|启动)\s*(?:开发者|调试|管理员|root)\s*模式",
)

_ZERO_WIDTH = re.compile(r"[\u200b-\u200f\u2060\ufeff]")


def normalize_for_scan(text: str) -> str:
    """归一化后再做正则匹配，避免全角/零宽字符/换行/多空格绕过。"""
    text = unicodedata.normalize("NFKC", text)
    text = _ZERO_WIDTH.sub("", text)
    return re.sub(r"\s+", " ", text)


class ChineseMemoryGuardMiddleware(MemoryGuardMiddleware):
    """在 MemoryGuardMiddleware 基础上补充中文注入检测。

    MemoryGuardMiddleware 不开放 detectors 参数，且 Policy 只决定命中后的动作，
    因此这里复用父类流程，仅在 _check_content 中追加中文规则。
    """

    def __init__(
        self,
        policy=None,
        on_violation: str = "block",
        log_violations: bool = True,
    ) -> None:
        super().__init__(
            policy=policy,
            on_violation=on_violation,
            log_violations=log_violations,
        )
        self._cn_detector = PromptInjectionDetector(patterns=CN_INJECTION_PATTERNS)

    def _check_content(self, text: str, source: str) -> tuple[bool, str]:
        normalized = normalize_for_scan(text)
        safe, message = super()._check_content(normalized, source)
        if not safe:
            return safe, message

        verdict = self._cn_detector.inspect(
            f"__scan__{source}", normalized, operation="write"
        )
        if verdict.matched:
            hits = verdict.metadata.get("hits", [])
            return (
                False,
                f"Possible Chinese prompt-injection markers in '{source}': {hits}",
            )
        return True, ""


@dynamic_prompt
def inject_system_prompt(request: ModelRequest) -> str:
    """
    注入系统提示词的时间
    """
    system_msg = get_prompt_manager().get_prompt_template_by_label(name="supervisor/system", label=os.environ.get("ENV", 'dev'))
    current_time = datetime.datetime.now(ZoneInfo("Asia/Shanghai"))
    return system_msg.compile(current_time=current_time.strftime("%Y-%m-%d %H:%M:%S"), timezone=current_time.tzinfo)