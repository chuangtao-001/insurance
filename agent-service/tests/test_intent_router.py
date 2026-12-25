"""意图路由的单元测试（基于规则的寒暄识别部分，纯函数不连大模型）"""

from app.agents.intent_router import (
    match_social_intent,
    normalize_message,
    response_by_social_intent,
)


class TestNormalizeMessage:

    def test_removes_punctuation_and_whitespace(self):
        """去掉标点和空白"""
        assert normalize_message("你好，在吗？") == "你好在吗"

    def test_lowercases(self):
        """转小写"""
        assert normalize_message("Hello") == "hello"


class TestMatchSocialIntent:

    def test_greeting(self):
        """寒暄-问候"""
        assert match_social_intent("你好") == "greeting"
        assert match_social_intent("您好呀") == "greeting"
        assert match_social_intent("在吗") == "greeting"

    def test_thanks(self):
        """寒暄-感谢"""
        assert match_social_intent("谢谢") == "thanks"
        assert match_social_intent("感谢你") == "thanks"

    def test_goodbye(self):
        """寒暄-告别"""
        assert match_social_intent("再见") == "goodbye"
        assert match_social_intent("拜拜") == "goodbye"

    def test_non_social_returns_none(self):
        """非寒暄（业务问题）返回 None，交给大模型路由"""
        assert match_social_intent("达尔文12号等待期多久") is None
        assert match_social_intent("帮我推荐一份重疾险") is None

    def test_exact_match_only(self):
        """只做全匹配，不误伤包含关键词的业务句"""
        # "在吗" 出现在业务句里不应被误判（normalize 后需完全匹配）
        assert match_social_intent("这款产品在吗有货吗") is None


class TestResponseBySocialIntent:

    def test_returns_fixed_response(self):
        """每种寒暄都有固定回复"""
        assert isinstance(response_by_social_intent("greeting"), str)
        assert isinstance(response_by_social_intent("thanks"), str)
        assert isinstance(response_by_social_intent("goodbye"), str)
