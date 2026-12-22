"""模型层：单方法契约与 mock 适配器。"""

from mini_harness.provider.contract import (
    AssistantTurn,
    Block,
    Provider,
    ProviderFailure,
    ReasoningBlock,
    ReasoningSink,
    TextBlock,
    ToolCall,
    ToolCallBlock,
    ToolSpec,
    Usage,
)
from mini_harness.provider.mock import FixtureLoadFailure, FixtureProvider, load_fixture_provider
from mini_harness.provider.openai_compat import OpenAICompatProvider


def rebind_model(provider: Provider, model: str) -> Provider:
    """把一个活着的 provider 换到另一个模型名：其余事实一律随父，不重读环境变量。

    会话内切换走 `build_provider`（provider 名、端点与密钥都可能是新的）；成员派生只换模型，
    所以克隆**活着的**那份——父会话运行期换过模型/端点时，成员继承的也是那份活的事实。
    mock 没有端点（装配期已拒「mock + model」），原样返回。
    """
    if isinstance(provider, FixtureProvider):
        return provider
    assert isinstance(provider, OpenAICompatProvider), type(provider).__name__
    return provider.with_model(model)


__all__ = [
    "AssistantTurn",
    "Block",
    "FixtureLoadFailure",
    "FixtureProvider",
    "OpenAICompatProvider",
    "Provider",
    "ProviderFailure",
    "ReasoningBlock",
    "ReasoningSink",
    "TextBlock",
    "ToolCall",
    "ToolCallBlock",
    "ToolSpec",
    "Usage",
    "load_fixture_provider",
    "rebind_model",
]
