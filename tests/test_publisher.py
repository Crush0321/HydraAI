"""Tests for WeChat publisher."""

from hydraai.publishers.wechat import WeChatPublisher


def test_publisher_init():
    """WeChatPublisher should initialize with config."""
    pub = WeChatPublisher()
    assert pub.app_id is not None or pub.app_id == ""  # loads from config
