from pathlib import Path

import yaml


def test_publish_workflow_stays_under_github_free_monthly_limit():
    workflow = yaml.load(
        Path(".github/workflows/publish.yml").read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )

    schedules = workflow["on"]["schedule"]
    cron_expressions = [item["cron"] for item in schedules]
    timezones = [item["timezone"] for item in schedules]
    timeout_minutes = int(workflow["jobs"]["publish"]["timeout-minutes"])

    assert cron_expressions == ["17 10-22/2 * * *"]
    assert timezones == ["Europe/Rome"]
    assert timeout_minutes == 8
    assert len(range(10, 23, 2)) * 31 * timeout_minutes <= 2000
    assert "workflow_dispatch" in workflow["on"]


def test_publish_workflow_persists_sqlite_state_between_runs():
    workflow_text = Path(".github/workflows/publish.yml").read_text(encoding="utf-8")

    assert "DATABASE_PATH: data/telegram_news_bot.sqlite3" in workflow_text
    assert "actions/cache/restore@v4" in workflow_text
    assert "actions/cache/save@v4" in workflow_text
    assert "telegram-news-db-" in workflow_text


def test_publish_workflow_uses_github_secrets_for_credentials():
    workflow_text = Path(".github/workflows/publish.yml").read_text(encoding="utf-8")

    assert "TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}" in workflow_text
    assert "TELEGRAM_CHANNEL_ID: ${{ secrets.TELEGRAM_CHANNEL_ID }}" in workflow_text
    assert "TELEGRAM_ADMIN_CHAT_ID: ${{ secrets.TELEGRAM_ADMIN_CHAT_ID }}" in workflow_text
    assert "OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}" in workflow_text
