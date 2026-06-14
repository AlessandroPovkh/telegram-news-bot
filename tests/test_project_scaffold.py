from importlib.metadata import version


def test_package_has_version():
    import telegram_news_bot

    assert telegram_news_bot.__version__ == version("telegram-news-bot")
